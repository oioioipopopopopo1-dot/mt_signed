from flask import Blueprint, render_template, request, redirect, url_for, flash, session
import mysql.connector

auth_bp = Blueprint('auth', __name__)

# Protege todas as rotas, exceto login e register
@auth_bp.before_app_request
def require_login():
    open_routes = [
        'auth.login',
        'static',  # permite acesso a arquivos estáticos
        'campaign.get_campaigns_status_by_token',  # libera /campaigns/get_campaigns_status/<token>
        'campaign.download_campaign_by_token',     # libera /campaigns/download_campaigns/<token>
    ]
    if request.endpoint not in open_routes and not session.get('username'):
        return redirect(url_for('auth.login'))

@auth_bp.route('/', methods=['GET'])
def index():
    """Redireciona para a página de login."""
    return redirect(url_for('auth.login'))

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = mysql.connector.connect(
            host='192.168.99.99',
            user='multivisao',
            password='Tr@ns1717',
            database='multivisao_prod'
        )
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE username=%s AND password_hash=%s", (username, password))
        user = cursor.fetchone()
        cursor.fetchall()
        cursor.close()
        conn.close()

        if user:
            session['username'] = user['username']
            session['tipo'] = user['tipo']
            session['store_id'] = user['store_id']  # <-- Adicione esta linha
            return redirect(url_for('campaign.campaign_config'))
        else:
            flash('login não coincide', 'error')
    return render_template('login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    # Só permite acesso se for admin
    if session.get('tipo') != 1:
        flash('Acesso negado.')
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        tipo = int(request.form['tipo'])
        store_id = int(request.form['store_id'])  # <-- novo campo

        conn = mysql.connector.connect(
            host='192.168.99.99',
            user='multivisao',
            password='Tr@ns1717',
            database='multivisao_prod'
        )
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE username=%s", (username,))
        if cursor.fetchone():
            flash('Usuário já existe.', 'error')
            cursor.close()
            conn.close()
            return render_template('register.html')
        cursor.execute(
            "INSERT INTO users (username, password_hash, tipo, store_id) VALUES (%s, %s, %s, %s)",
            (username, password, tipo, store_id)
        )
        conn.commit()
        cursor.close()
        conn.close()
        flash('Usuário registrado', 'success')
        return render_template('register.html')
    return render_template('register.html')