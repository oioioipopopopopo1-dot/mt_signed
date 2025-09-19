from flask import Blueprint, render_template, request, jsonify, current_app, send_file, session
import zipfile
import shutil
import io
import os
import json
import codecs
import mysql.connector

campaign_bp = Blueprint('campaign', __name__)
association_bp = Blueprint('association', __name__)

def get_campaigns_file():
    """Retorna o caminho do arquivo campaigns.json."""
    return os.path.join(current_app.root_path, 'data', 'campaigns.json')

def get_gallery_file():
    return os.path.join(current_app.root_path, 'data', 'gallery.json')

@campaign_bp.route('/campaign_config', methods=['GET', 'POST'])
def campaign_config():
    upload_folder = os.path.join(current_app.static_folder, 'uploads')
    if not os.path.exists(upload_folder):
        os.makedirs(upload_folder)


    # Só lista arquivos válidos
    media_files = [file for file in os.listdir(upload_folder) if file.endswith(('png', 'jpg', 'jpeg', 'gif', 'mp4'))]
    return render_template('campanhaconfig.html', media_files=media_files)

@campaign_bp.route('/save_campaign', methods=['POST'])
def save_campaign():
    data = request.get_json()
    campaign_name = data.get('name')
    mode = data.get('mode', 'self')
    mensagem = data.get('mensagem', '')
    ads = data.get('ads', [])
    machine_tokens = data.get('machine_tokens', [])
    bg_color = data.get('bg_color', '28,28,28')
    store_id = session.get('store_id')  # <-- Adicione esta linha

    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(
            host='192.168.99.99',
            user='multivisao',
            password='Tr@ns1717',
            database='multivisao_prod'
        )
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO campaigns (name, mode, mensagem, bg_color, store_id) VALUES (%s, %s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE name=VALUES(name), mode=VALUES(mode), mensagem=VALUES(mensagem), bg_color=VALUES(bg_color), store_id=VALUES(store_id)",
            (campaign_name, mode, mensagem, bg_color, store_id)
        )
        cursor.fetchall()
        cursor.execute("SELECT id FROM campaigns WHERE name=%s", (campaign_name,))
        campaign_id = cursor.fetchone()[0]
        cursor.execute("DELETE FROM campaign_media WHERE campaign_id=%s", (campaign_id,))
        ordem = 0
        for ad in ads:
            for media_ordem, filename in enumerate(ad['media']):
                cursor.execute(
                    "SELECT id FROM media WHERE filename=%s", (filename,)
                )
                media_row = cursor.fetchone()
                if media_row:
                    media_id = media_row[0]
                    cursor.execute(
                        "INSERT INTO campaign_media (campaign_id, media_id, ordem) VALUES (%s, %s, %s)",
                        (campaign_id, media_id, ordem * 10 + media_ordem)
                    )
            ordem += 1
        for machine_token in machine_tokens:
            cursor.execute("SELECT id FROM campaign_updates WHERE machine_token=%s AND campaign_id=%s", (machine_token, campaign_id))
            row = cursor.fetchone()
            if row:
                cursor.execute("UPDATE campaign_updates SET updated=1 WHERE id=%s", (row[0],))
            else:
                cursor.execute("INSERT INTO campaign_updates (machine_token, campaign_id, updated) VALUES (%s, %s, 1)", (machine_token, campaign_id))
        conn.commit()
        return {"message": "Campanha salva com sucesso!"}, 200
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@campaign_bp.route('/list_campaigns', methods=['GET'])
def list_campaigns():
    tipo = session.get('tipo')
    store_id = session.get('store_id')
    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor(dictionary=True)
    # Buscar campanhas com todos os campos relevantes
    if tipo == 1:
        cursor.execute("SELECT id, name, mode, mensagem, bg_color, store_id FROM campaigns")
    else:
        cursor.execute("SELECT id, name, mode, mensagem, bg_color, store_id FROM campaigns WHERE store_id=%s", (store_id,))
    campaigns = cursor.fetchall()

    # Para cada campanha, buscar as mídias associadas em ordem e montar ads
    for campaign in campaigns:
        campaign_id = campaign['id']
        # Buscar todas as mídias associadas, ordenadas
        cursor.execute("""
            SELECT m.filename
            FROM campaign_media cm
            JOIN media m ON cm.media_id = m.id
            WHERE cm.campaign_id = %s
            ORDER BY cm.ordem
        """, (campaign_id,))
        media_files = [row['filename'] for row in cursor.fetchall()]
        # Montar ads: cada anúncio tem até 3 mídias
        ads = []
        for i in range(0, len(media_files), 3):
            ad_media = media_files[i:i+3]
            # Preencher com '' se não houver 3 mídias
            while len(ad_media) < 3:
                ad_media.append('')
            ads.append({'media': ad_media})
        # Se não houver nenhum anúncio, garantir pelo menos um vazio
        if not ads:
            ads = [{'media': ['', '', '']}]
        campaign['ads'] = ads
    cursor.close()
    conn.close()
    return jsonify(campaigns)

@campaign_bp.route('/delete_campaign/<string:campaign_name>', methods=['DELETE'])
def delete_campaign(campaign_name):
    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
        )
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM campaigns WHERE name=%s", (campaign_name,))
        row = cursor.fetchone()
        if not row:
            return jsonify({"message": f"Campanha '{campaign_name}' não encontrada."}), 404
        campaign_id = row[0]
        cursor.execute("DELETE FROM campaign_updates WHERE campaign_id=%s", (campaign_id,))
        cursor.execute("DELETE FROM campaign_media WHERE campaign_id=%s", (campaign_id,))
        cursor.execute("DELETE FROM campaign_machines WHERE campaign_id=%s", (campaign_id,))
        cursor.execute("DELETE FROM campaigns WHERE id=%s", (campaign_id,))
        conn.commit()
        return jsonify({"message": f"Campanha '{campaign_name}' excluída com sucesso!"}), 200
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@campaign_bp.route('/edit_campaign/<string:campaign_name>', methods=['PUT'])
def edit_campaign(campaign_name):
    import json
    data = request.get_json()
    ads = data.get('ads', [])
    mensagem = data.get('mensagem', '')
    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
        )
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, mensagem FROM campaigns WHERE name=%s", (campaign_name,))
        row = cursor.fetchone()
        if not row:
            return jsonify({"message": f"Campanha '{campaign_name}' não encontrada."}), 404
        campaign_id = row['id']
        mensagem_atual = row['mensagem'] or ''
        mensagem_alterada = mensagem != mensagem_atual
        if mensagem_alterada:
            cursor.execute("UPDATE campaigns SET mensagem=%s WHERE id=%s", (mensagem, campaign_id))
        cursor.execute("DELETE FROM campaign_media WHERE campaign_id=%s", (campaign_id,))
        ordem = 0
        for ad in ads:
            for media_ordem, filename in enumerate(ad['media']):
                cursor.execute(
                    "SELECT id FROM media WHERE filename=%s", (filename,)
                )
                media_row = cursor.fetchone()
                if media_row:
                    media_id = media_row['id']
                    cursor.execute(
                        "INSERT INTO campaign_media (campaign_id, media_id, ordem) VALUES (%s, %s, %s)",
                        (campaign_id, media_id, ordem)
                    )
            ordem += 1
        cursor.execute("""
            SELECT m.token
            FROM campaign_machines cm
            JOIN machines m ON cm.machine_id = m.id
            WHERE cm.campaign_id = %s
        """, (campaign_id,))
        tokens = [row['token'] for row in cursor.fetchall()]
        cursor.execute("""
            SELECT m.filename
            FROM campaign_media cm
            JOIN media m ON cm.media_id = m.id
            WHERE cm.campaign_id = %s
            ORDER BY cm.ordem
        """, (campaign_id,))
        files = [row['filename'] for row in cursor.fetchall()]
        files_json = json.dumps(files, ensure_ascii=False)
        for token in tokens:
            cursor.execute("""
                UPDATE campaign_updates
                SET updated=1, files=%s
                WHERE machine_token=%s AND campaign_id=%s
            """, (files_json, token, campaign_id))
        conn.commit()
        return jsonify({"message": f"Mídias e mensagem da campanha '{campaign_name}' atualizadas com sucesso!"}, 200)
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@campaign_bp.route('/saved_campaigns', methods=['GET'])
def saved_campaigns():
    tipo = session.get('tipo')
    store_id = session.get('store_id')
    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(
            host='192.168.99.99',
            user='multivisao',
            password='Tr@ns1717',
            database='multivisao_prod'
        )
        cursor = conn.cursor(dictionary=True)
        # --- MODIFIQUE AQUI ---
        if tipo == 1:
            cursor.execute("SELECT id, name FROM campaigns")
        else:
            cursor.execute("SELECT id, name FROM campaigns WHERE store_id=%s", (store_id,))
        campaigns = cursor.fetchall()
        # --- MODIFIQUE AQUI ---
        if tipo == 1:
            cursor.execute("""
                SELECT cm.campaign_id, c.name as campaign_name, m.name as machine_name, m.ip as machine_ip
                FROM campaign_machines cm
                JOIN campaigns c ON cm.campaign_id = c.id
                JOIN machines m ON cm.machine_id = m.id
            """)
        else:
            cursor.execute("""
                SELECT cm.campaign_id, c.name as campaign_name, m.name as machine_name, m.ip as machine_ip
                FROM campaign_machines cm
                JOIN campaigns c ON cm.campaign_id = c.id
                JOIN machines m ON cm.machine_id = m.id
                WHERE c.store_id=%s AND m.store_id=%s
            """, (store_id, store_id))
        associations = cursor.fetchall()
        # --- MODIFIQUE AQUI ---
        if tipo == 1:
            cursor.execute("SELECT id, name, ip FROM machines")
        else:
            cursor.execute("SELECT id, name, ip FROM machines WHERE store_id=%s", (store_id,))
        machines = cursor.fetchall()
        machines_dict = {str(m['id']): {"name": m['name'], "ip": m['ip']} for m in machines}
        return render_template(
            'saved_campaigns.html',
            campaigns=campaigns,
            associations=associations,
            machines=machines_dict
        )
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@campaign_bp.route('/download_campaigns/<string:machine_token>', methods=['GET'])
def download_campaign_by_token(machine_token):
    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
        )
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT c.id, c.name
            FROM campaign_machines cm
            JOIN machines m ON cm.machine_id = m.id
            JOIN campaigns c ON cm.campaign_id = c.id
            WHERE m.token = %s
        """, (machine_token,))
        campaigns = cursor.fetchall()
        if not campaigns:
            return jsonify({"error": "Nenhuma campanha associada ao token fornecido."}), 404
        upload_folder = os.path.join(current_app.static_folder, 'uploads')
        zip_folder = os.path.join(current_app.static_folder, 'zips')
        if not os.path.exists(zip_folder):
            os.makedirs(zip_folder)
        zip_paths = []
        for campaign in campaigns:
            campaign_id = campaign['id']
            campaign_name = campaign['name']
            zip_path = os.path.join(zip_folder, f"{campaign_name}_{machine_token}.zip")
            cursor.execute("""
                SELECT m.filename
                FROM campaign_media cm
                JOIN media m ON cm.media_id = m.id
                WHERE cm.campaign_id = %s
            """, (campaign_id,))
            media_files = cursor.fetchall()
            with zipfile.ZipFile(zip_path, 'w') as zipf:
                for media in media_files:
                    media_path = os.path.join(upload_folder, media['filename'])
                    if os.path.exists(media_path):
                        zipf.write(media_path, arcname=media['filename'])
            cursor.execute("""
                UPDATE campaign_updates
                SET updated=0
                WHERE machine_token=%s AND campaign_id=%s
            """, (machine_token, campaign_id))
            cursor.execute("""
                SELECT id, updated FROM campaign_updates WHERE machine_token=%s AND campaign_id=%s
            """, (machine_token, campaign_id))
            existing = cursor.fetchall()
            print(f"Antes do UPDATE: {existing}")

            if not existing:
                cursor.execute("""
                    INSERT INTO campaign_updates (machine_token, campaign_id, updated)
                    VALUES (%s, %s, 0)
                """, (machine_token, campaign_id))
            else:
                cursor.execute("""
                    UPDATE campaign_updates
                    SET updated=0
                    WHERE machine_token=%s AND campaign_id=%s
                """, (machine_token, campaign_id))
            # Atualiza também o arquivo getcampaigns.json, se usado para status
            try:
                update_campaign_status(campaign_name, machine_token, updated_value=0)
            except Exception as e:
                print(f"Erro ao atualizar getcampaigns.json: {e}")
            zip_paths.append(zip_path)
        conn.commit()
        if len(zip_paths) == 1:
            return send_file(zip_paths[0], as_attachment=True)
        else:
            multi_zip_path = os.path.join(zip_folder, f"campanhas_{machine_token}.zip")
            with zipfile.ZipFile(multi_zip_path, 'w') as multi_zip:
                for zp in zip_paths:
                    multi_zip.write(zp, arcname=os.path.basename(zp))
            return send_file(multi_zip_path, as_attachment=True)
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@campaign_bp.route('/get_campaigns_status/<string:machine_token>', methods=['GET'])
def get_campaigns_status_by_token(machine_token):
    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
        )
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT c.id as campaign_id, c.name as campaign_name, c.mensagem, c.bg_color
            FROM campaign_machines cm
            JOIN machines m ON cm.machine_id = m.id
            JOIN campaigns c ON cm.campaign_id = c.id
            WHERE m.token = %s
        """, (machine_token,))
        campaigns = cursor.fetchall()
        result = {}
        for campaign in campaigns:
            cursor.execute("""
                SELECT updated, files
                FROM campaign_updates
                WHERE machine_token = %s AND campaign_id = %s
            """, (machine_token, campaign['campaign_id']))
            update = cursor.fetchone()
            files = []
            updated = 1
            if update:
                files = json.loads(update['files']) if update['files'] else []
                updated = update['updated']
            result[campaign['campaign_name']] = {
                "files": files,
                "updated": updated,
                "mensagem": campaign['mensagem'],
                "bg_color": campaign['bg_color']
            }
        return jsonify(result)
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@association_bp.route('/get_campaigns_status_by_token', methods=['POST'])
def get_campaigns_status():
    """Retorna as campanhas associadas ao token da máquina que acessou a rota."""
    # Caminhos dos arquivos necessários
    campaigns_file = os.path.join(current_app.root_path, 'data', 'campaigns.json')
    associations_file = os.path.join(current_app.root_path, 'data', 'associations.json')

    # Obter o token enviado pelo cliente
    data = request.get_json()
    machine_token = data.get('machine_token')

    if not machine_token:
        return jsonify({"error": "Token da máquina não fornecido."}), 400

    # Verificar se o token é válido
    if not os.path.exists(associations_file):
        return jsonify({"error": "Arquivo 'associations.json' não encontrado."}), 404

    with open(associations_file, 'r') as file:
        associations = json.load(file)

    # Filtrar as campanhas associadas ao token
    associated_campaigns = [
        assoc['campaign_name'] for assoc in associations if assoc['machine_token'] == machine_token
    ]

    if not associated_campaigns:
        return jsonify({"error": "Nenhuma campanha associada ao token fornecido."}), 404

    # Verificar se o arquivo campaigns.json existe
    if not os.path.exists(campaigns_file):
        return jsonify({"error": "Arquivo 'campaigns.json' não encontrado."}), 404

    with open(campaigns_file, 'r') as file:
        campaigns_data = json.load(file)

    # Filtrar os detalhes das campanhas associadas
    campaigns = [campaign for campaign in campaigns_data if campaign['name'] in associated_campaigns]

    return jsonify({"campaigns": campaigns}), 200

@association_bp.route('/get_campaigns_status_by_token', methods=['POST'])
def get_campaigns_status_by_token():
    """Retorna as campanhas associadas ao token da máquina que acessou a rota."""
    # Caminhos dos arquivos necessários
    campaigns_file = os.path.join(current_app.root_path, 'data', 'campaigns.json')
    associations_file = os.path.join(current_app.root_path, 'data', 'associations.json')

    # Obter o token enviado pelo cliente
    data = request.get_json()
    machine_token = data.get('machine_token')

    if not machine_token:
        return jsonify({"error": "Token da máquina não fornecido."}), 400

    # Verificar se o token é válido
    if not os.path.exists(associations_file):
        return jsonify({"error": "Arquivo 'associations.json' não encontrado."}), 404

    with open(associations_file, 'r') as file:
        associations = json.load(file)

    # Filtrar as campanhas associadas ao token
    associated_campaigns = [
        assoc['campaign_name'] for assoc in associations if assoc['machine_token'] == machine_token
    ]

    if not associated_campaigns:
        return jsonify({"error": "Nenhuma campanha associada ao token fornecido."}), 404

    # Verificar se o arquivo campaigns.json existe
    if not os.path.exists(campaigns_file):
        return jsonify({"error": "Arquivo 'campaigns.json' não encontrado."}), 404

    with open(campaigns_file, 'r') as file:
        campaigns_data = json.load(file)

    # Filtrar os detalhes das campanhas associadas
    campaigns = [campaign for campaign in campaigns_data if campaign['name'] in associated_campaigns]

    return jsonify({"campaigns": campaigns}), 200

def update_campaign_status(campaign_name, machine_token=None, updated_value=1):
    """
    Atualiza o campo 'updated' no arquivo getcampaigns.json.
    - Se machine_token for fornecido, atualiza apenas para aquele token.
    - Caso contrário, atualiza para todos os tokens associados à campanha.
    """
    getcampaigns_file = os.path.join(current_app.static_folder, 'getcampaigns.json')
    associations_file = os.path.join(current_app.root_path, 'data', 'associations.json')

    # Verificar se os arquivos necessários existem
    if not os.path.exists(getcampaigns_file):
        with open(getcampaigns_file, 'w') as file:
            json.dump({}, file)  # Criar um arquivo vazio se não existir

    if not os.path.exists(associations_file):
        return {"error": "Arquivo 'associations.json' não encontrado."}

    # Carregar os dados de getcampaigns.json
    with open(getcampaigns_file, 'r') as file:
        try:
            getcampaigns_data = json.load(file)
        except json.JSONDecodeError:
            getcampaigns_data = {}

    # Carregar as associações
    with open(associations_file, 'r') as file:
        associations = json.load(file)

    # Atualizar o campo 'updated'
    if machine_token:
        # Atualizar apenas o token específico
        if machine_token in getcampaigns_data:
            getcampaigns_data[machine_token]["updated"] = updated_value
        else:
            # Adicionar o token se não existir
            getcampaigns_data[machine_token] = {
                "updated": updated_value,
                "campaign_name": campaign_name,
                "files": []
            }
    else:
        # Atualizar todos os tokens associados à campanha
        for assoc in associations:
            if assoc['campaign_name'] == campaign_name:
                token = assoc['machine_token']
                if token in getcampaigns_data:
                    getcampaigns_data[token]["updated"] = updated_value
                else:
                    # Adicionar o token se não existir
                    getcampaigns_data[token] = {
                        "updated": updated_value,
                        "campaign_name": campaign_name,
                        "files": []
                    }

    # Salvar as alterações no arquivo getcampaigns.json
    with open(getcampaigns_file, 'w') as file:
        json.dump(getcampaigns_data, file, indent=4)

@campaign_bp.route('/media_files_by_mode/<string:mode>', methods=['GET'])
def media_files_by_mode(mode):
    tipo = session.get('tipo')
    store_id = session.get('store_id')
    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor(dictionary=True)
    if tipo == 1:
        cursor.execute("SELECT filename, tag FROM media WHERE mode=%s", (mode,))
    else:
        cursor.execute("SELECT filename, tag FROM media WHERE mode=%s AND store_id=%s", (mode, store_id))
    media_files = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify({"media_files": [m['filename'] for m in media_files], "tags": {m['filename']: m['tag'] for m in media_files}})


def file_exists_in_uploads(filename):
    upload_folder = os.path.join(current_app.static_folder, 'uploads')
    return os.path.exists(os.path.join(upload_folder, filename))

@campaign_bp.route('/media_files/<string:campaign_name>', methods=['GET'])
def get_campaign_media_files(campaign_name):
    tipo = session.get('tipo')
    store_id = session.get('store_id')
    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor(dictionary=True)
    # Buscar campanha
    if tipo == 1:
        cursor.execute("SELECT id, mode FROM campaigns WHERE name=%s", (campaign_name,))
    else:
        cursor.execute("SELECT id, mode FROM campaigns WHERE name=%s AND store_id=%s", (campaign_name, store_id))
    row = cursor.fetchone()
    if not row:
        cursor.close()
        conn.close()
        return jsonify({"media_files": [], "all_mode_media": [], "tags": {}}), 200
    campaign_id = row['id']
    mode = row['mode'] or 'inibicao'
    # Buscar mídias associadas à campanha
    if tipo == 1:
        cursor.execute("""
            SELECT m.filename, m.tag
            FROM campaign_media cm
            JOIN media m ON cm.media_id = m.id
            WHERE cm.campaign_id = %s
            ORDER BY cm.ordem
        """, (campaign_id,))
        media_files = cursor.fetchall()  # <-- Consome o resultado!
        cursor.execute("SELECT filename, tag FROM media WHERE mode=%s", (mode,))
        all_mode_media = cursor.fetchall()  # <-- Consome o resultado!
    else:
        cursor.execute("""
            SELECT m.filename, m.tag
            FROM campaign_media cm
            JOIN media m ON cm.media_id = m.id
            WHERE cm.campaign_id = %s AND m.store_id = %s
            ORDER BY cm.ordem
        """, (campaign_id, store_id))
        media_files = cursor.fetchall()  # <-- Consome o resultado!
        cursor.execute("SELECT filename, tag FROM media WHERE mode=%s AND store_id=%s", (mode, store_id))
        all_mode_media = cursor.fetchall()  # <-- Consome o resultado!
    cursor.close()
    conn.close()
    # Após buscar media_files e all_mode_media:
    # all_mode_media ainda é lista de dicts aqui
    tags_dict = {m['filename']: m['tag'] for m in all_mode_media if file_exists_in_uploads(m['filename'])}
    media_files = [m['filename'] for m in media_files if file_exists_in_uploads(m['filename'])]
    all_mode_media = [m['filename'] for m in all_mode_media if file_exists_in_uploads(m['filename'])]
    return jsonify({
        "media_files": media_files,
        "all_mode_media": all_mode_media,
        "tags": tags_dict
    })

@campaign_bp.route('/update_campaign', methods=['POST'])
def update_campaign():
    data = request.get_json()
    campaign_id = data.get('campaign_id')
    campaign_name = data.get('campaign_name')
    mensagem = data.get('mensagem')
    bg_color = data.get('bg_color', '28,28,28')
    ads = data.get('ads', [])

    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor(buffered=True)

    # Se não veio o id, tente buscar pelo nome
    if not campaign_id and campaign_name:
        cursor.execute("SELECT id FROM campaigns WHERE name=%s", (campaign_name,))
        row = cursor.fetchone()
        if row:
            campaign_id = row[0]
        else:
            cursor.close()
            conn.close()
            return jsonify({"error": "Campanha não encontrada."}), 404

    if not campaign_id:
        cursor.close()
        conn.close()
        return jsonify({"error": "ID da campanha não informado."}), 400

    # Atualiza mensagem e cor
    cursor.execute(
        "UPDATE campaigns SET mensagem=%s, bg_color=%s WHERE id=%s",
        (mensagem, bg_color, campaign_id)
    )

    # Remove todas as mídias antigas da campanha
    cursor.execute("DELETE FROM campaign_media WHERE campaign_id=%s", (campaign_id,))

    # Insere as novas mídias
    for ad_ordem, ad in enumerate(ads):
        for media_ordem, filename in enumerate(ad['media']):
            ordem = ad_ordem * 10 + media_ordem
            cursor.execute("SELECT id FROM media WHERE filename=%s", (filename,))
            media_row = cursor.fetchone()
            if not media_row:
                continue
            media_id = media_row[0]
            # Tenta atualizar
            cursor.execute(
                "UPDATE campaign_media SET media_id=%s WHERE campaign_id=%s AND ordem=%s",
                (media_id, campaign_id, ordem)
            )
            # Se não atualizou nada, insere
            if cursor.rowcount == 0:
                cursor.execute(
                    "INSERT INTO campaign_media (campaign_id, media_id, ordem) VALUES (%s, %s, %s)",
                    (campaign_id, media_id, ordem)
                )

    # Atualiza o campo updated=1 para todas as máquinas associadas
    cursor.execute(
        "UPDATE campaign_updates SET updated=1 WHERE campaign_id=%s",
        (campaign_id,)
    )

    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"message": "Campanha atualizada com sucesso!"}, 200)

@campaign_bp.route('/uploads/list', methods=['GET'])
def list_upload_files():
    upload_folder = os.path.join(current_app.static_folder, 'uploads')
    files = [file for file in os.listdir(upload_folder) if file.endswith(('png', 'jpg', 'jpeg', 'gif', 'mp4'))]
    return jsonify({"files": files})