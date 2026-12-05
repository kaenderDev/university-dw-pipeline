-- =============================================================================
-- 03_usuario_etl.sql
-- Usuário das rotinas de ETL (Apache Hop) no database universidade_dw.
--
-- Rodar como admin, conectado ao universidade_dw, depois do 02_esquema_estrela.sql.
-- Pode rodar de novo sem erro: o usuário só é criado se ainda não existir.
--
-- O etl_user só pode o que a carga precisa: conectar, ler, inserir, atualizar e
-- usar as sequences das chaves. Não pode apagar dados (DELETE/TRUNCATE) nem
-- criar ou alterar tabelas.
--
-- A senha abaixo é um placeholder. Troque antes de rodar ou, depois de rodar,
-- defina a senha real no psql com:  \password etl_user
-- =============================================================================

SET client_encoding = 'UTF8';

BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'etl_user') THEN
        CREATE ROLE etl_user LOGIN PASSWORD 'TROQUE_ESTA_SENHA';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE universidade_dw TO etl_user;
GRANT USAGE ON SCHEMA dw TO etl_user;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA dw TO etl_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA dw TO etl_user;

-- Tabelas e sequences que o admin criar depois no schema dw já nascem com as
-- mesmas permissões.
ALTER DEFAULT PRIVILEGES IN SCHEMA dw GRANT SELECT, INSERT, UPDATE ON TABLES TO etl_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA dw GRANT USAGE, SELECT ON SEQUENCES TO etl_user;

-- Leitura para a API (aba Analytics do dashboard), que conecta como professor.
GRANT CONNECT ON DATABASE universidade_dw TO professor;
GRANT USAGE ON SCHEMA dw TO professor;
GRANT SELECT ON ALL TABLES IN SCHEMA dw TO professor;
ALTER DEFAULT PRIVILEGES IN SCHEMA dw GRANT SELECT ON TABLES TO professor;

COMMIT;
