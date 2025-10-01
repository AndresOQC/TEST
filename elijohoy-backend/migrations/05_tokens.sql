-- Tabla unificada de tokens
CREATE TABLE IF NOT EXISTS tokens (
    id SERIAL PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    token_hash VARCHAR(64) UNIQUE NOT NULL,
    tipo VARCHAR(20) NOT NULL,

    -- Session metadata (for session/refresh tokens)
    dispositivo VARCHAR(100),
    navegador VARCHAR(100),
    sistema_operativo VARCHAR(50),
    ip_address VARCHAR(45),
    user_agent TEXT,

    -- Timestamps
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    expira_en TIMESTAMP NOT NULL,
    usado_en TIMESTAMP,
    ultimo_acceso TIMESTAMP,

    -- Estado
    activo BOOLEAN DEFAULT TRUE NOT NULL,
    revocado_en TIMESTAMP,
    revocado_por VARCHAR(50)
);

-- Índices para tokens
CREATE INDEX IF NOT EXISTS idx_tokens_hash ON tokens(token_hash);
CREATE INDEX IF NOT EXISTS idx_tokens_tipo ON tokens(tipo);
CREATE INDEX IF NOT EXISTS idx_tokens_usuario_id ON tokens(usuario_id);