# Protótipo - Controle de Fiado (Flask + SQLite)

## Como usar (resumo)

1. Instale Python 3.9+.
2. Crie e ative um virtualenv:
   - Linux/Mac:
     ```
     python -m venv venv
     source venv/bin/activate
     ```
   - Windows (PowerShell):
     ```
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
3. Instale dependências:
   ```
   pip install -r requirements.txt
   ```
4. Inicialize o banco:
   ```
   python models_init.py
   ```
   Isso cria o arquivo SQLite em `instance/fiado.db`.
5. Rode a aplicação:
   ```
   python app.py
   ```
   Abra http://localhost:5000 no navegador.

## Observações
- O banco usado é SQLite, não é necessário instalar SGBD.
- A cobrança via WhatsApp gera um link `wa.me` com mensagem contendo apenas o valor total e o PIX:
  PIX usado no protótipo: hiagomartins55@hotmail.com
- Caso queira rodar os testes:
  ```
  pytest -q
  ```
