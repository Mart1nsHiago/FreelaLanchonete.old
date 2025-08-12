import os
import sqlite3
import re
import urllib.parse
import pandas as pd
from flask import Flask, g, render_template, request, redirect, url_for, abort, flash, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps

SCHEMA_FILE = "schema.sql"
PIX_EMAIL = "hiagomartins55@hotmail.com"  # PIX configurado para cobrança
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'xlsx', 'xls'}

def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY="dev-secret-key-change-in-production",
        DATABASE=os.path.join(app.instance_path, "fiado.db"),
        UPLOAD_FOLDER=UPLOAD_FOLDER
    )

    if test_config:
        app.config.update(test_config)

    try:
        os.makedirs(app.instance_path, exist_ok=True)
        os.makedirs(os.path.join(app.instance_path, UPLOAD_FOLDER), exist_ok=True)
    except OSError:
        pass

    def get_db():
        if "db" not in g:
            g.db = sqlite3.connect(
                app.config["DATABASE"],
                detect_types=sqlite3.PARSE_DECLTYPES
            )
            g.db.row_factory = sqlite3.Row
        return g.db

    def close_db(e=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def init_db():
        db = get_db()
        here = os.path.dirname(__file__)
        with open(os.path.join(here, SCHEMA_FILE), "rb") as f:
            db.executescript(f.read().decode("utf8"))

    app.get_db = get_db
    app.close_db = close_db
    app.init_db = init_db

    @app.teardown_appcontext
    def _close_db(error=None):
        close_db(error)

    def login_required(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login'))
            return f(*args, **kwargs)
        return decorated_function

    def admin_required(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login'))
            db = get_db()
            user = db.execute('SELECT role FROM usuarios WHERE id = ?', (session['user_id'],)).fetchone()
            if not user or user['role'] != 'admin':
                flash('Acesso negado. Apenas administradores podem acessar esta página.', 'error')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated_function

    def allowed_file(filename):
        return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

    def validate_cpf(cpf):
        """Validação básica de CPF (apenas formato)"""
        cpf = re.sub(r'\D', '', cpf)
        return len(cpf) == 11 and cpf.isdigit()

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '')
            
            if not username or not password:
                flash('Username e senha são obrigatórios.', 'error')
                return render_template('login.html')
            
            db = get_db()
            user = db.execute('SELECT * FROM usuarios WHERE username = ?', (username,)).fetchone()
            
            if user and check_password_hash(user['password_hash'], password):
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['role'] = user['role']
                flash(f'Bem-vindo, {user["nome_completo"] or user["username"]}!', 'success')
                return redirect(url_for('index'))
            else:
                flash('Username ou senha incorretos.', 'error')
        
        return render_template('login.html')

    @app.route('/logout')
    def logout():
        session.clear()
        flash('Logout realizado com sucesso.', 'success')
        return redirect(url_for('login'))

    @app.route('/')
    @login_required
    def index():
        db = get_db()
        clientes = db.execute('SELECT * FROM clientes ORDER BY nome').fetchall()
        return render_template('index.html', clientes=clientes)

    @app.route('/clientes/novo', methods=['GET','POST'])
    @login_required
    def novo_cliente():
        if request.method == 'POST':
            nome = request.form.get('nome','').strip()
            cpf = request.form.get('cpf','').strip()
            telefone = request.form.get('telefone','').strip()
            endereco = request.form.get('endereco','').strip()
            
            if not (nome and cpf and telefone):
                flash('Nome, CPF e telefone são obrigatórios.', 'error')
                return render_template('novo_cliente.html')
            
            if not validate_cpf(cpf):
                flash('CPF inválido. Deve conter 11 dígitos.', 'error')
                return render_template('novo_cliente.html')
            
            db = get_db()
            try:
                db.execute('INSERT INTO clientes (nome, cpf, telefone, endereco) VALUES (?, ?, ?, ?)',
                           (nome, cpf, telefone, endereco))
                db.commit()
                flash(f'Cliente {nome} cadastrado com sucesso!', 'success')
                return redirect(url_for('index'))
            except sqlite3.IntegrityError:
                flash('CPF já cadastrado. Verifique se o cliente já existe no sistema.', 'error')
        
        return render_template('novo_cliente.html')

    @app.route('/produtos')
    @login_required
    def listar_produtos():
        db = get_db()
        produtos = db.execute('SELECT * FROM produtos ORDER BY nome').fetchall()
        return render_template('produtos.html', produtos=produtos)

    @app.route('/produtos/novo', methods=['GET','POST'])
    @login_required
    def novo_produto():
        if request.method == 'POST':
            nome = request.form.get('nome','').strip()
            preco = request.form.get('preco','0').strip()
            estoque = int(request.form.get('estoque','0'))
            
            if not nome:
                flash("Nome do produto é obrigatório.", "error")
                return render_template("novo_produto.html")
            
            try:
                preco_val = float(preco)
                if preco_val < 0:
                    raise ValueError("Preço não pode ser negativo")
            except ValueError:
                flash("Preço inválido.", "error")
                return render_template("novo_produto.html")
            
            db = get_db()
            
            # --- INÍCIO DA LÓGICA DE VERIFICAÇÃO E ATUALIZAÇÃO DE PRODUTO EXISTENTE ---
            produto_existente = db.execute(
                "SELECT id, estoque FROM produtos WHERE nome = ?",
                (nome,)
            ).fetchone()

            if produto_existente:
                # Se o produto existe, atualiza o estoque
                novo_estoque = produto_existente["estoque"] + estoque
                db.execute(
                    "UPDATE produtos SET estoque = ? WHERE id = ?",
                    (novo_estoque, produto_existente["id"])
                )
                db.commit()
                flash(f"Estoque do produto {nome} atualizado para {novo_estoque}!", "success")
            else:
                # Se não existe, insere um novo produto
                db.execute(
                    "INSERT INTO produtos (nome, preco, estoque) VALUES (?, ?, ?)",
                    (nome, preco_val, estoque)
                )
                db.commit()
                flash(f"Produto {nome} cadastrado com sucesso!", "success")
            # --- FIM DA LÓGICA DE VERIFICAÇÃO E ATUALIZAÇÃO DE PRODUTO EXISTENTE ---
            
            return redirect(url_for("listar_produtos"))

        return render_template("novo_produto.html")

    @app.route('/produtos/editar/<int:id>', methods=['GET', 'POST'])
    @login_required
    def editar_produto(id):
        db = get_db()
        produto = db.execute('SELECT * FROM produtos WHERE id = ?', (id,)).fetchone()

        if produto is None:
            abort(404)

        if request.method == 'POST':
            nome = request.form.get('nome', '').strip()
            preco = request.form.get('preco', '0').strip()
            estoque = int(request.form.get('estoque', '0'))

            if not nome:
                flash('Nome do produto é obrigatório.', 'error')
                return render_template('editar_produto.html', produto=produto)

            try:
                preco_val = float(preco)
                if preco_val < 0:
                    raise ValueError("Preço não pode ser negativo")
            except ValueError:
                flash('Preço inválido.', 'error')
                return render_template('editar_produto.html', produto=produto)

            # Verificar se o novo nome já existe para outro produto
            produto_com_mesmo_nome = db.execute(
                'SELECT id FROM produtos WHERE nome = ? AND id != ?',
                (nome, id)
            ).fetchone()

            if produto_com_mesmo_nome:
                flash('Já existe um produto com este nome.', 'error')
                return render_template('editar_produto.html', produto=produto)

            db.execute(
                'UPDATE produtos SET nome = ?, preco = ?, estoque = ? WHERE id = ?',
                (nome, preco_val, estoque, id)
            )
            db.commit()
            flash(f'Produto {nome} atualizado com sucesso!', 'success')
            return redirect(url_for('listar_produtos'))

        return render_template('editar_produto.html', produto=produto)

    @app.route('/produtos/excluir/<int:id>', methods=['POST'])
    @login_required
    def excluir_produto(id):
        db = get_db()
        produto = db.execute('SELECT * FROM produtos WHERE id = ?', (id,)).fetchone()

        if produto is None:
            abort(404)

        db.execute('DELETE FROM produtos WHERE id = ?', (id,))
        db.commit()
        flash(f'Produto {produto["nome"]} excluído com sucesso!', 'success')
        return redirect(url_for('listar_produtos'))

    @app.route('/produtos/upload', methods=['GET', 'POST'])
    @login_required
    def upload_produtos():
        if request.method == 'POST':
            if 'file' not in request.files:
                flash('Nenhum arquivo selecionado.', 'error')
                return redirect(request.url)
            
            file = request.files['file']
            if file.filename == '':
                flash('Nenhum arquivo selecionado.', 'error')
                return redirect(request.url)
            
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                filepath = os.path.join(app.instance_path, app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                
                try:
                    # Ler planilha Excel
                    df = pd.read_excel(filepath)
                    
                    # Validar colunas necessárias
                    required_columns = ['nome', 'preco', 'estoque']
                    if not all(col in df.columns for col in required_columns):
                        flash(f'A planilha deve conter as colunas: {", ".join(required_columns)}', 'error')
                        return render_template('upload_produtos.html')
                    
                    db = get_db()
                    produtos_inseridos = 0
                    produtos_erro = 0
                    
                    for _, row in df.iterrows():
                        try:
                            nome = str(row['nome']).strip()
                            preco = float(row['preco'])
                            estoque = int(row['estoque'])
                            
                            if nome and preco >= 0 and estoque >= 0:
                                # Verificar se o produto já existe
                                produto_existente = db.execute(
                                    'SELECT id, estoque FROM produtos WHERE nome = ?',
                                    (nome,)
                                ).fetchone()

                                if produto_existente:
                                    # Se existe, atualiza o estoque
                                    novo_estoque = produto_existente['estoque'] + estoque
                                    db.execute(
                                        'UPDATE produtos SET estoque = ? WHERE id = ?',
                                        (novo_estoque, produto_existente['id'])
                                    )
                                else:
                                    # Se não existe, insere um novo produto
                                    db.execute('INSERT INTO produtos (nome, preco, estoque) VALUES (?, ?, ?)',
                                              (nome, preco, estoque))
                                produtos_inseridos += 1
                            else:
                                produtos_erro += 1
                        except (ValueError, TypeError):
                            produtos_erro += 1
                    
                    db.commit()
                    flash(f'Upload concluído! {produtos_inseridos} produtos inseridos, {produtos_erro} com erro.', 'success')
                    
                    # Remover arquivo temporário
                    os.remove(filepath)
                    
                    return redirect(url_for('listar_produtos'))
                    
                except Exception as e:
                    flash(f'Erro ao processar planilha: {str(e)}', 'error')
                    if os.path.exists(filepath):
                        os.remove(filepath)
            else:
                flash('Tipo de arquivo não permitido. Use apenas .xlsx ou .xls', 'error')
        
        return render_template('upload_produtos.html')

    @app.route('/vendas/novo', methods=['GET','POST'])
    @login_required
    def nova_venda():
        db = get_db()
        if request.method == 'POST':
            cliente_id = int(request.form.get('cliente_id'))
            produto_id = int(request.form.get('produto_id'))
            quantidade = int(request.form.get('quantidade','1'))
            
            prod = db.execute('SELECT preco, estoque, nome FROM produtos WHERE id=?', (produto_id,)).fetchone()
            if not prod:
                flash('Produto não encontrado.', 'error')
                return redirect(request.url)
            
            if prod['estoque'] < quantidade:
                flash(f'Estoque insuficiente. Disponível: {prod["estoque"]}', 'error')
                return redirect(request.url)
            
            valor_total = float(prod['preco']) * quantidade

            # Verificar se já existe uma venda pendente para este cliente e produto
            venda_existente = db.execute(
                'SELECT id, quantidade, valor_total FROM vendas WHERE cliente_id = ? AND produto_id = ? AND status = "pendente"',
                (cliente_id, produto_id)
            ).fetchone()

            if venda_existente:
                # Se a venda existe, atualiza a quantidade e o valor total
                nova_quantidade = venda_existente['quantidade'] + quantidade
                novo_valor_total = venda_existente['valor_total'] + valor_total
                db.execute(
                    'UPDATE vendas SET quantidade = ?, valor_total = ? WHERE id = ?',
                    (nova_quantidade, novo_valor_total, venda_existente['id'])
                )
                flash(f'Quantidade do produto {prod["nome"]} atualizada para {nova_quantidade}!', 'success')
            else:
                # Se não existe, insere uma nova venda
                db.execute(
                    'INSERT INTO vendas (cliente_id, produto_id, quantidade, valor_total) VALUES (?, ?, ?, ?)',
                    (cliente_id, produto_id, quantidade, valor_total)
                )
                flash('Venda registrada com sucesso!', 'success')
            
            # Atualizar estoque
            db.execute('UPDATE produtos SET estoque = estoque - ? WHERE id = ?', (quantidade, produto_id))
            
            db.commit()
            flash('Venda registrada com sucesso!', 'success')
            return redirect(url_for('detalhes_cliente', id=cliente_id))
        
        clientes = db.execute('SELECT id, nome FROM clientes ORDER BY nome').fetchall()
        produtos = db.execute('SELECT id, nome, preco, estoque FROM produtos WHERE estoque > 0 ORDER BY nome').fetchall()
        return render_template('novo_venda.html', clientes=clientes, produtos=produtos)

    @app.route('/clientes/<int:id>')
    @login_required
    def detalhes_cliente(id):
        db = get_db()
        cliente = db.execute('SELECT * FROM clientes WHERE id=?', (id,)).fetchone()
        if not cliente:
            abort(404)
        
        # Vendas pendentes (não cobradas)
        vendas_pendentes = db.execute(
            """SELECT v.id, p.nome AS produto, v.quantidade, v.valor_total, v.data_venda
            FROM vendas v JOIN produtos p ON v.produto_id = p.id
            WHERE v.cliente_id = ? AND v.status = 'pendente' ORDER BY v.data_venda""", (id,)).fetchall()
        
        # Histórico de cobranças
        cobrancas = db.execute(
            """SELECT c.*, u.nome_completo as usuario_nome
            FROM cobrancas c LEFT JOIN usuarios u ON c.usuario_id = u.id
            WHERE c.cliente_id = ? ORDER BY c.data_cobranca DESC""", (id,)).fetchall()
        
        total_pendente = sum(float(v['valor_total']) for v in vendas_pendentes) if vendas_pendentes else 0.0
        
        return render_template('detalhes_cliente.html', 
                             cliente=cliente, 
                             vendas_pendentes=vendas_pendentes, 
                             cobrancas=cobrancas,
                             total_pendente=total_pendente)

    @app.route('/cobrar/<int:id>')
    @login_required
    def cobrar_cliente(id):
        db = get_db()
        cliente = db.execute('SELECT * FROM clientes WHERE id=?', (id,)).fetchone()
        if not cliente:
            abort(404)
        
        # Buscar vendas pendentes
        vendas_pendentes = db.execute('SELECT * FROM vendas WHERE cliente_id=? AND status="pendente"', (id,)).fetchall()
        
        if not vendas_pendentes:
            flash('Não há vendas pendentes para este cliente.', 'warning')
            return redirect(url_for('detalhes_cliente', id=id))
        
        total = sum(float(v['valor_total']) for v in vendas_pendentes)
        
        # Criar cobrança
        cursor = db.execute('INSERT INTO cobrancas (cliente_id, valor_cobrado, usuario_id) VALUES (?, ?, ?)',
                           (id, total, session['user_id']))
        cobranca_id = cursor.lastrowid
        
        # Associar vendas à cobrança
        for venda in vendas_pendentes:
            db.execute('INSERT INTO itens_cobranca (cobranca_id, venda_id, valor_item) VALUES (?, ?, ?)',
                      (cobranca_id, venda['id'], venda['valor_total']))
            db.execute('UPDATE vendas SET status="cobrado" WHERE id=?', (venda['id'],))
        
        db.commit()
        
        # Gerar mensagem WhatsApp
        mensagem = f"Olá {cliente['nome']}, você tem um total de R$ {total:.2f} em compras fiado. PIX: {PIX_EMAIL}"
        encoded = urllib.parse.quote_plus(mensagem)
        phone = normalize_phone(cliente['telefone'])
        link = f"https://wa.me/{phone}?text={encoded}"
        
        flash(f'Cobrança de R$ {total:.2f} criada com sucesso!', 'success')
        return redirect(link)

    @app.route('/checkout/<int:cobranca_id>')
    @login_required
    def checkout_cobranca(cobranca_id):
        db = get_db()
        cobranca = db.execute('SELECT * FROM cobrancas WHERE id=?', (cobranca_id,)).fetchone()
        
        if not cobranca:
            abort(404)
        
        if cobranca['status'] == 'pago':
            flash('Esta cobrança já foi paga.', 'warning')
            return redirect(url_for('detalhes_cliente', id=cobranca['cliente_id']))
        
        # Marcar cobrança como paga
        db.execute('UPDATE cobrancas SET status="pago", pago_em=CURRENT_TIMESTAMP WHERE id=?', (cobranca_id,))
        
        # Marcar vendas como pagas
        vendas_ids = db.execute('SELECT venda_id FROM itens_cobranca WHERE cobranca_id=?', (cobranca_id,)).fetchall()
        for venda_id in vendas_ids:
            db.execute('UPDATE vendas SET status="pago" WHERE id=?', (venda_id['venda_id'],))
        
        db.commit()
        
        flash(f'Cobrança de R$ {cobranca["valor_cobrado"]:.2f} marcada como paga!', 'success')
        return redirect(url_for('detalhes_cliente', id=cobranca['cliente_id']))

    def normalize_phone(phone):
        digits = re.sub(r"\D", "", phone or "")
        if not digits.startswith('55'):
            digits = '55' + digits
        return digits

    return app

if __name__ == '__main__':
    # Allow running app.py directly
    app = create_app()
    app.run(debug=True, host='0.0.0.0')


