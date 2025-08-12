-- Tabela clientes (mantida com pequenas melhorias)
CREATE TABLE IF NOT EXISTS clientes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nome TEXT NOT NULL,
  cpf TEXT UNIQUE NOT NULL,
  telefone TEXT NOT NULL,
  endereco TEXT,
  criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabela produtos (mantida)
CREATE TABLE IF NOT EXISTS produtos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nome TEXT NOT NULL,
  preco REAL NOT NULL,
  estoque INTEGER DEFAULT 0,
  criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabela vendas (atualizada com status)
CREATE TABLE IF NOT EXISTS vendas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  cliente_id INTEGER NOT NULL,
  produto_id INTEGER NOT NULL,
  quantidade INTEGER NOT NULL,
  valor_total REAL NOT NULL,
  data_venda TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  status TEXT DEFAULT 'pendente', -- 'pendente', 'cobrado', 'pago'
  FOREIGN KEY (cliente_id) REFERENCES clientes(id),
  FOREIGN KEY (produto_id) REFERENCES produtos(id)
);

-- Nova tabela usuarios (para colaboradores)
CREATE TABLE IF NOT EXISTS usuarios (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'colaborador', -- 'admin', 'colaborador'
  nome_completo TEXT,
  criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Nova tabela cobrancas (para histórico de cobranças)
CREATE TABLE IF NOT EXISTS cobrancas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  cliente_id INTEGER NOT NULL,
  data_cobranca TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  valor_cobrado REAL NOT NULL,
  status TEXT NOT NULL DEFAULT 'pendente', -- 'pendente', 'pago'
  pago_em TIMESTAMP,
  observacoes TEXT,
  usuario_id INTEGER, -- quem fez a cobrança
  FOREIGN KEY (cliente_id) REFERENCES clientes(id),
  FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
);

-- Nova tabela itens_cobranca (para associar vendas a cobranças)
CREATE TABLE IF NOT EXISTS itens_cobranca (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  cobranca_id INTEGER NOT NULL,
  venda_id INTEGER NOT NULL,
  valor_item REAL NOT NULL,
  FOREIGN KEY (cobranca_id) REFERENCES cobrancas(id),
  FOREIGN KEY (venda_id) REFERENCES vendas(id)
);

-- Inserir usuário admin padrão (senha: admin123)
INSERT OR IGNORE INTO usuarios (username, password_hash, role, nome_completo) 
VALUES ('admin', 'pbkdf2:sha256:600000$salt$hash', 'admin', 'Administrador do Sistema');

