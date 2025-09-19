from flask import Blueprint, render_template, request, jsonify, current_app, redirect, url_for, flash, session
import os
import json
import mysql.connector

gallery_bp = Blueprint('gallery', __name__)

ALLOWED_EXTENSIONS = {'mp4', 'jpeg', 'jpg', 'png', 'gif'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# --- Adicione no topo do arquivo ---
def get_campaigns_file():
    return os.path.join(current_app.root_path, 'data', 'campaigns.json')

def load_tags_from_campaigns():
    campaigns_file = get_campaigns_file()
    if os.path.exists(campaigns_file):
        with open(campaigns_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('tags', {})
    return {}

def save_tags_to_campaigns(tags):
    campaigns_file = get_campaigns_file()
    if os.path.exists(campaigns_file):
        with open(campaigns_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    else:
        data = {"campaigns": [], "tags": {}}
    data['tags'] = tags
    with open(campaigns_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def get_tags_file():
    # Caminho correto para a pasta DATA
    return os.path.join(current_app.root_path, 'data', 'media_tags.json')

def load_media_tags():
    tags_file = get_tags_file()
    if os.path.exists(tags_file):
        with open(tags_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_media_tags(tags):
    tags_file = get_tags_file()
    with open(tags_file, 'w', encoding='utf-8') as f:
        json.dump(tags, f, ensure_ascii=False, indent=4)

def load_gallery_json():
    path = os.path.join(current_app.root_path, 'data', 'gallery.json')
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"inibicao": [], "self": [], "antena": []}

@gallery_bp.route('/media_tags', methods=['POST'])
def update_media_tag():
    data = request.get_json()
    filename = data.get('filename')
    tag = data.get('tag')
    mode = data.get('mode')  # Envie o modo junto do frontend!
    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE media SET tag=%s WHERE filename=%s AND mode=%s",
        (tag, filename, mode)
    )
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"success": True})

@gallery_bp.route('/gallery', methods=['GET', 'POST'])
def gallery():
    upload_folder = os.path.join(current_app.static_folder, 'uploads')
    if not os.path.exists(upload_folder):
        os.makedirs(upload_folder)
    if request.method == 'POST':
        files = request.files.getlist('media_files')
        store_id = session.get('store_id')  # <-- Adiciona o id da loja do usuário logado
        for file in files:
            if file.filename == '' or not allowed_file(file.filename):
                return jsonify({'error': 'Tipo de arquivo não permitido.'}), 400
            # Salve o arquivo normalmente
            file.save(os.path.join(upload_folder, file.filename))
        mode = request.form.get('mode')
        if mode not in ['inibicao', 'self', 'antena']:
            flash("Selecione um modo válido.", "error")
            return redirect(url_for('gallery.gallery_page'))

        tags = load_tags_from_campaigns()
        conn = mysql.connector.connect(
            host='192.168.99.99',
            user='multivisao',
            password='Tr@ns1717',
            database='multivisao_prod'
        )
        cursor = conn.cursor()
        for file in files:
            if file.filename == '':
                continue
            tag = tags.get(file.filename, file.filename)
            cursor.execute(
                "SELECT id FROM media WHERE filename=%s AND mode=%s AND store_id=%s", (file.filename, mode, store_id)
            )
            if not cursor.fetchone():
                cursor.execute(
                    "INSERT INTO media (filename, tag, mode, store_id) VALUES (%s, %s, %s, %s)",
                    (file.filename, tag, mode, store_id)
                )
        conn.commit()
        cursor.close()
        conn.close()
        flash("Arquivos enviados com sucesso!", "success")
        return redirect(url_for('gallery.gallery_page'))

    # Listar arquivos existentes na galeria
    media_files = [file for file in os.listdir(upload_folder) if file.endswith(('png', 'jpg', 'jpeg', 'gif', 'mp4'))]
    tags = load_tags_from_campaigns()
    gallery_data = load_gallery_json()
    return render_template('gallery.html', media_files=media_files, tags=tags, gallery_data=gallery_data)

@gallery_bp.route('/gallery_page', methods=['GET'])
def gallery_page():
    mode = request.args.get('mode', 'inibicao')
    tipo = session.get('tipo')
    store_id = session.get('store_id')
    upload_folder = os.path.join(current_app.static_folder, 'uploads')
    if not os.path.exists(upload_folder):
        os.makedirs(upload_folder)
    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor(dictionary=True)
    if tipo == 1:
        cursor.execute("SELECT filename, tag, mode FROM media WHERE mode=%s", (mode,))
    else:
        cursor.execute("SELECT filename, tag, mode FROM media WHERE mode=%s AND store_id=%s", (mode, store_id))
    filtered_media = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template(
        'gallery.html',
        gallery_data={mode: filtered_media},
        selected_mode=mode
    )

@gallery_bp.route('/media_files', methods=['GET'])
def get_media_files():
    mode = request.args.get('mode', 'inibicao')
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
    return jsonify({"media_files": media_files})

@gallery_bp.route('/remove_media', methods=['POST'])
def remove_media():
    data = request.get_json()
    filename = data.get('filename')
    mode = data.get('mode')
    store_id = session.get('store_id')  # <-- Adiciona o id da loja do usuário logado

    if not filename or not mode or not store_id:
        return jsonify({'success': False, 'error': 'Dados insuficientes.'}), 400

    conn = mysql.connector.connect(
        host='192.168.99.99',
        user='multivisao',
        password='Tr@ns1717',
        database='multivisao_prod'
    )
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id FROM media WHERE filename=%s AND mode=%s AND store_id=%s", (filename, mode, store_id)
    )
    row = cursor.fetchone()
    if row:
        media_id = row[0]
        cursor.execute("DELETE FROM campaign_media WHERE media_id=%s", (media_id,))
    cursor.execute("DELETE FROM media WHERE filename=%s AND mode=%s AND store_id=%s", (filename, mode, store_id))
    conn.commit()
    cursor.close()
    conn.close()

    # Remove o arquivo do disco (opcional)
    upload_folder = os.path.join(os.getcwd(), 'app', 'static', 'uploads')
    file_path = os.path.join(upload_folder, filename)
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception:
            pass

    return jsonify({'success': True})


