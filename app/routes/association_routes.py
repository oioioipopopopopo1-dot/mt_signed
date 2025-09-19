from flask import Blueprint, render_template, jsonify, request, current_app, session, abort
import os
import json
from unidecode import unidecode  # Adicione esta importação no início do arquivo
import secrets  # Adicionado para gerar tokens
import mysql.connector
import random

association_bp = Blueprint('association', __name__)

def generate_machine_token():
    # Gera quatro grupos de três dígitos
    return '-'.join(f"{random.randint(100, 999)}" for _ in range(4))

def get_machines_file():
    return os.path.join(current_app.root_path, 'data', 'machines.json')

@association_bp.route('/cad_maquina', methods=['GET'])
def cad_maquina():
    """Renderiza a página de cadastro de máquinas e lista nomes/tokens."""
    if session.get('tipo') == 0:  # CLIENT
        abort(403)

    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, name, ip, token, store_id FROM machines")
    machines = cursor.fetchall()
    cursor.execute("SELECT store_id, username FROM users")
    users = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template('cad_maquina.html', machines=machines, users=users)

@association_bp.route('/save_association', methods=['POST'])
def save_association():
    """Salva associações de tokens a uma campanha e remove os desmarcados."""
    data = request.get_json()
    campaign_name = data.get('campaign_name')
    machine_tokens = data.get('machine_tokens', [])
    unselected_tokens = data.get('unselected_tokens', [])

    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor()

    # Obter o id da campanha
    cursor.execute("SELECT id FROM campaigns WHERE name=%s", (campaign_name,))
    row = cursor.fetchone()
    if not row:
        cursor.close()
        conn.close()
        return {"message": "Campanha não encontrada."}, 404
    campaign_id = row[0]

    # Remover associações desmarcadas
    if unselected_tokens:
        format_strings = ','.join(['%s'] * len(unselected_tokens))
        cursor.execute(f"""
            DELETE cm FROM campaign_machines cm
            JOIN machines m ON cm.machine_id = m.id
            WHERE cm.campaign_id = %s AND m.token IN ({format_strings})
        """, (campaign_id, *unselected_tokens))

    # Adicionar novas associações
    for token in machine_tokens:
        cursor.execute("SELECT id FROM machines WHERE token=%s", (token,))
        machine_row = cursor.fetchone()
        if machine_row:
            machine_id = machine_row[0]
            # Verifica se já existe associação
            cursor.execute("SELECT 1 FROM campaign_machines WHERE campaign_id=%s AND machine_id=%s", (campaign_id, machine_id))
            if not cursor.fetchone():
                cursor.execute("INSERT INTO campaign_machines (campaign_id, machine_id) VALUES (%s, %s)", (campaign_id, machine_id))

    conn.commit()
    cursor.close()
    conn.close()
    return {"message": "Associações atualizadas com sucesso!"}, 200

@association_bp.route('/get_machines', methods=['GET'])
def get_machines():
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
        cursor.execute("SELECT id, name, ip, token FROM machines")
    else:
        cursor.execute("SELECT id, name, ip, token FROM machines WHERE store_id=%s", (store_id,))
    machines = cursor.fetchall()
    cursor.close()
    conn.close()
    # Retorne como lista de dicts para o template
    return jsonify(machines), 200

@association_bp.route('/get_associations', methods=['GET'])
def get_associations():
    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT c.name as campaign_name, m.name as machine_name, m.ip as machine_ip
        FROM campaign_machines cm
        JOIN campaigns c ON cm.campaign_id = c.id
        JOIN machines m ON cm.machine_id = m.id
    """)
    associations = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify({"associations": associations})

@association_bp.route('/remove_association', methods=['POST'])
def remove_association():
    data = request.get_json()
    campaign_name = data.get('campaign_name')
    machine_token = data.get('machine_token')
    print("Remover associação:", campaign_name, machine_token)  # Debug

    if not campaign_name or not machine_token:
        return jsonify({"message": "Dados insuficientes."}), 400

    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor()

    # Obter o id da campanha
    cursor.execute("SELECT id FROM campaigns WHERE name=%s", (campaign_name,))
    row = cursor.fetchone()
    if not row:
        cursor.close()
        conn.close()
        return jsonify({"message": "Campanha não encontrada."}), 404
    campaign_id = row[0]

    # Obter o id da máquina pelo token
    cursor.execute("SELECT id FROM machines WHERE token=%s", (machine_token.strip(),))
    row = cursor.fetchone()
    if not row:
        cursor.close()
        conn.close()
        return jsonify({"message": f"Máquina com token '{machine_token}' não encontrada."}), 404
    machine_id = row[0]

    # Remover associação
    cursor.execute("DELETE FROM campaign_machines WHERE campaign_id=%s AND machine_id=%s", (campaign_id, machine_id))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"message": "Associação da máquina removida da campanha com sucesso!"}), 200

@association_bp.route('/save_machine', methods=['POST'])
def save_machine():
    """Salva um IP e um nome no banco de dados e já associa todas as campanhas na campaign_updates."""
    data = request.get_json()
    machine_name = data.get('machine_name')
    machine_ip = data.get('machine_ip')
    store_id = session.get('store_id')  # <-- Adiciona o id da loja do usuário logado

    if not machine_name or not machine_ip or not store_id:
        return {"message": "Nome, IP da máquina ou id da loja não fornecido."}, 400

    token = generate_machine_token()  # Token gerado automaticamente

    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor(dictionary=True)

    # Verificar se o IP já está registrado
    cursor.execute("SELECT id, name FROM machines WHERE ip=%s", (machine_ip,))
    existing = cursor.fetchone()
    if existing:
        cursor.close()
        conn.close()
        return {"message": f"O IP {machine_ip} já está registrado como '{existing['name']}'."}, 400

    # Inserir a nova máquina com token e store_id
    cursor.execute(
        "INSERT INTO machines (name, ip, token, store_id) VALUES (%s, %s, %s, %s)",
        (machine_name, machine_ip, token, store_id)
    )

    # Buscar todas as campanhas da loja do usuário
    cursor.execute("SELECT id FROM campaigns WHERE store_id=%s", (store_id,))
    campaigns = cursor.fetchall()

    # Inserir na campaign_updates para cada campanha da loja
    for campaign in campaigns:
        campaign_id = campaign['id']
        cursor.execute(
            "INSERT INTO campaign_updates (machine_token, campaign_id, updated) VALUES (%s, %s, 1)",
            (token, campaign_id)
        )

    conn.commit()
    cursor.close()
    conn.close()

    return {"message": f"Máquina '{machine_name}' com IP {machine_ip} salva com sucesso! Token: {token}"}, 200

@association_bp.route('/update_machine_ip', methods=['POST'])
def update_machine_ip():
    """Atualiza o IP de uma máquina existente."""
    data = request.get_json()
    machine_token = data.get('machine_token')
    new_ip = data.get('new_ip')

    if not machine_token or not new_ip:
        return {"message": "Token ou novo IP não fornecido."}, 400

    machines_file = get_machines_file()

    # Carregar máquinas existentes
    if os.path.exists(machines_file):
        with open(machines_file, 'r') as file:
            machines = json.load(file)
    else:
        return {"message": "Nenhuma máquina encontrada."}, 404

    # Atualizar o IP da máquina
    if machine_token in machines:
        machines[machine_token]['ip'] = new_ip
        with open(machines_file, 'w', encoding='utf-8') as file:
            json.dump(machines, file, ensure_ascii=False, indent=4)
        return {"message": f"IP da máquina atualizado para {new_ip}."}, 200
    else:
        return {"message": "Token da máquina não encontrado."}, 404

@association_bp.route('/media_files/<string:campaign_name>', methods=['GET'])
def get_campaign_media_files(campaign_name):
    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, mode FROM campaigns WHERE name=%s", (campaign_name,))
    row = cursor.fetchone()
    if not row:
        cursor.close()
        conn.close()
        return jsonify({"media_files": [], "all_mode_media": [], "tags": {}}), 200
    campaign_id = row['id']
    mode = row['mode'] or 'inibicao'
    # Mídias associadas à campanha
    cursor.execute("""
        SELECT m.filename, m.tag
        FROM campaign_media cm
        JOIN media m ON cm.media_id = m.id
        WHERE cm.campaign_id = %s
        ORDER BY cm.ordem
    """, (campaign_id,))
    media_files = cursor.fetchall()
    # Todas as mídias do modo
    cursor.execute("SELECT filename, tag FROM media WHERE mode=%s", (mode,))
    all_mode_media = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify({
        "media_files": [m['filename'] for m in media_files],
        "all_mode_media": [m['filename'] for m in all_mode_media],
        "tags": {m['filename']: m['tag'] for m in all_mode_media}
    })

@association_bp.route('/update_machine_store', methods=['POST'])
def update_machine_store():
    data = request.get_json()
    machine_token = data.get('machine_token')
    new_store_id = data.get('store_id')
    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor()
    cursor.execute("UPDATE machines SET store_id=%s WHERE token=%s", (new_store_id, machine_token))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"success": True})