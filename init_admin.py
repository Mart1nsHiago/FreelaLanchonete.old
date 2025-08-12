#!/usr/bin/env python3
"""
Script para inicializar o usuário admin no banco de dados.
"""
import sqlite3
from werkzeug.security import generate_password_hash

def init_admin_user(db_path="instance/fiado.db"):
    """Inicializa o usuário admin no banco de dados."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Gerar hash da senha 'admin123'
    password_hash = generate_password_hash('admin123')
    
    try:
        cursor.execute("""
            INSERT OR IGNORE INTO usuarios (username, password_hash, role, nome_completo) 
            VALUES (?, ?, ?, ?)
        """, ('admin', password_hash, 'admin', 'Administrador do Sistema'))
        
        conn.commit()
        print("Usuário admin inicializado com sucesso!")
        print("Username: admin")
        print("Password: admin123")
        
    except Exception as e:
        print(f"Erro ao inicializar usuário admin: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    init_admin_user()

