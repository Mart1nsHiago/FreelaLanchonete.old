from app import create_app
import os
app = create_app()
with app.app_context():
    app.init_db()
    print('Banco inicializado em:', app.config['DATABASE'])
