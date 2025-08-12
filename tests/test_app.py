import os
import tempfile
from app import create_app
import pytest

def make_app(tmp_path):
    db_path = tmp_path / "test_fiado.db"
    app = create_app({
        "TESTING": True,
        "DATABASE": str(db_path)
    })
    with app.app_context():
        app.init_db()
    return app

def test_basic_flow(tmp_path):
    app = make_app(tmp_path)
    client = app.test_client()

    # criar cliente
    r = client.post("/clientes/novo", data={
        "nome": "Ana Ribeiro",
        "cpf": "12345678901",
        "telefone": "11999998888"
    }, follow_redirects=True)
    assert r.status_code == 200
    assert b"Ana Ribeiro" in r.data

    # criar produto
    r = client.post("/produtos/novo", data={
        "nome": "Pao",
        "preco": "2.5",
        "estoque": "100"
    }, follow_redirects=True)
    assert r.status_code == 200

    # buscar ids no DB
    with app.app_context():
        db = app.get_db()
        client_row = db.execute("SELECT id FROM clientes WHERE cpf=?", ("12345678901",)).fetchone()
        prod_row = db.execute("SELECT id FROM produtos WHERE nome=?", ("Pao",)).fetchone()
        assert client_row is not None and prod_row is not None
        client_id = client_row["id"]
        prod_id = prod_row["id"]

    # criar venda
    r = client.post("/vendas/novo", data={
        "cliente_id": str(client_id),
        "produto_id": str(prod_id),
        "quantidade": "3"
    }, follow_redirects=True)
    assert r.status_code == 200

    # verificar detalhes e total
    r = client.get(f"/clientes/{client_id}")
    assert r.status_code == 200
    assert b"R$ 7.50" in r.data or b"7.5" in r.data

    # cobrança (redirecionamento para wa.me)
    r = client.get(f"/cobrar/{client_id}", follow_redirects=False)
    assert r.status_code == 302
    assert "wa.me" in r.headers["Location"]
