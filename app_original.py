import os
import sqlite3
import re
import urllib.parse
from flask import Flask, g, render_template, request, redirect, url_for, abort

SCHEMA_FILE = "schema.sql"
PIX_EMAIL = "hiagomartins55@hotmail.com"  # PIX configurado para cobrança

def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY="dev",
        DATABASE=os.path.join(app.instance_path, "fiado.db"),
    )

    if test_config:
        app.config.update(test_config)

    try:
        os.makedirs(app.instance_path, exist_ok=True)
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

    @app.route('/')
    def index():
        db = get_db()
        clientes = db.execute('SELECT * FROM clientes ORDER BY nome').fetchall()
        return render_template('index.html', clientes=clientes)

    @app.route('/clientes/novo', methods=['GET','POST'])
    def novo_cliente():
        if request.method == 'POST':
            nome = request.form.get('nome','').strip()
            cpf = request.form.get('cpf','').strip()
            telefone = request.form.get('telefone','').strip()
            endereco = request.form.get('endereco','').strip()
            if not (nome and cpf and telefone):
                return 'Nome, CPF e telefone são obrigatórios', 400
            db = get_db()
            try:
                db.execute('INSERT INTO clientes (nome, cpf, telefone, endereco) VALUES (?, ?, ?, ?)',
                           (nome, cpf, telefone, endereco))
                db.commit()
            except sqlite3.IntegrityError:
                return 'CPF já cadastrado', 400
            return redirect(url_for('index'))
        return render_template('novo_cliente.html')

    @app.route('/produtos/novo', methods=['GET','POST'])
    def novo_produto():
        if request.method == 'POST':
            nome = request.form.get('nome','').strip()
            preco = request.form.get('preco','0').strip()
            estoque = int(request.form.get('estoque','0'))
            try:
                preco_val = float(preco)
            except ValueError:
                return 'Preço inválido', 400
            db = get_db()
            db.execute('INSERT INTO produtos (nome, preco, estoque) VALUES (?, ?, ?)',
                       (nome, preco_val, estoque))
            db.commit()
            return redirect(url_for('index'))
        return render_template('novo_produto.html')

    @app.route('/vendas/novo', methods=['GET','POST'])
    def nova_venda():
        db = get_db()
        if request.method == 'POST':
            cliente_id = int(request.form.get('cliente_id'))
            produto_id = int(request.form.get('produto_id'))
            quantidade = int(request.form.get('quantidade','1'))
            prod = db.execute('SELECT preco FROM produtos WHERE id=?', (produto_id,)).fetchone()
            if not prod:
                return 'Produto não encontrado', 404
            valor_total = float(prod['preco']) * quantidade
            db.execute('INSERT INTO vendas (cliente_id, produto_id, quantidade, valor_total) VALUES (?, ?, ?, ?)',
                       (cliente_id, produto_id, quantidade, valor_total))
            db.commit()
            return redirect(url_for('detalhes_cliente', id=cliente_id))
        clientes = db.execute('SELECT id, nome FROM clientes ORDER BY nome').fetchall()
        produtos = db.execute('SELECT id, nome, preco FROM produtos ORDER BY nome').fetchall()
        return render_template('novo_venda.html', clientes=clientes, produtos=produtos)

    @app.route('/clientes/<int:id>')
    def detalhes_cliente(id):
        db = get_db()
        cliente = db.execute('SELECT * FROM clientes WHERE id=?', (id,)).fetchone()
        if not cliente:
            abort(404)
        vendas = db.execute(
            """SELECT v.id, p.nome AS produto, v.quantidade, v.valor_total, v.data_venda
            FROM vendas v JOIN produtos p ON v.produto_id = p.id
            WHERE v.cliente_id = ? ORDER BY v.data_venda""", (id,)).fetchall()
        total = sum(float(v['valor_total']) for v in vendas) if vendas else 0.0
        return render_template('detalhes_cliente.html', cliente=cliente, vendas=vendas, total=total)

    def normalize_phone(phone):
        digits = re.sub(r"\D", "", phone or "")
        if not digits.startswith('55'):
            digits = '55' + digits
        return digits

    @app.route('/cobrar/<int:id>')
    def cobrar_cliente(id):
        db = get_db()
        cliente = db.execute('SELECT * FROM clientes WHERE id=?', (id,)).fetchone()
        if not cliente:
            abort(404)
        vendas = db.execute('SELECT valor_total FROM vendas WHERE cliente_id=?', (id,)).fetchall()
        total = sum(float(v['valor_total']) for v in vendas) if vendas else 0.0
        mensagem = f"Olá {cliente['nome']}, você tem um total de R$ {total:.2f} em compras fiado. PIX: {PIX_EMAIL}"
        encoded = urllib.parse.quote_plus(mensagem)
        phone = normalize_phone(cliente['telefone'])
        link = f"https://wa.me/{phone}?text={encoded}"
        return redirect(link)

    return app

if __name__ == '__main__':
    # Allow running app.py directly
    app = create_app()
    app.run(debug=True)
