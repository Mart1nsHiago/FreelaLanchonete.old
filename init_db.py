#!/usr/bin/env python3
"""
Script para inicializar o banco de dados do sistema de fiado.
"""
from app_test import create_app
from werkzeug.security import generate_password_hash

def init_database():
    """Inicializa o banco de dados e cria usuário admin."""
    app = create_app()
    
    with app.app_context():
        # Inicializar schema
        app.init_db()
        print("Banco de dados inicializado com sucesso!")
        
        # Criar usuário admin
        db = app.get_db()
        password_hash = generate_password_hash('admin123')
        
        try:
            db.execute("""
                INSERT OR IGNORE INTO usuarios (username, password_hash, role, nome_completo) 
                VALUES (?, ?, ?, ?)
            """, ('admin', password_hash, 'admin', 'Administrador do Sistema'))
            
            db.commit()
            print("Usuário admin criado com sucesso!")
            print("Username: admin")
            print("Password: admin123")
            
        except Exception as e:
            print(f"Erro ao criar usuário admin: {e}")

if __name__ == "__main__":
    init_database()

