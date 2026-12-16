-- Limitador de requisições compartilhado entre workers e servidores.
-- Execute integralmente no SQL Editor do Supabase ANTES de publicar o backend.
-- Sem esta tabela o backend continua no ar, mas volta ao limite em memória
-- por processo e registra um aviso no log a cada requisição limitada.
-- CREATE TABLE sem IF NOT EXISTS: interrompe caso já exista uma tabela divergente.
BEGIN;
CREATE TABLE public.limites_requisicoes (
  -- HMAC-SHA256 (hex) de IP + método + rota, com a SECRET_KEY do backend.
  -- O IP do cidadão não é gravado em texto.
  chave varchar(64) NOT NULL,
  -- Início da janela, em segundos desde 1970 (UTC).
  janela_inicio bigint NOT NULL,
  contagem integer NOT NULL DEFAULT 0,
  -- Momento (segundos desde 1970) a partir do qual a linha pode ser apagada.
  expira_em bigint NOT NULL,
  CONSTRAINT limites_requisicoes_pkey PRIMARY KEY (chave, janela_inicio),
  CONSTRAINT limites_requisicoes_chave_hex CHECK (chave ~ '^[0-9a-f]{64}$'),
  CONSTRAINT limites_requisicoes_contagem_positiva CHECK (contagem >= 0),
  CONSTRAINT limites_requisicoes_expira_depois CHECK (expira_em > janela_inicio)
);
-- Usado pela limpeza periódica (DELETE ... WHERE expira_em < agora).
CREATE INDEX ix_limites_requisicoes_expira_em ON public.limites_requisicoes (expira_em);

-- Dados efêmeros e de alta rotação: autovacuum mais frequente nesta tabela.
ALTER TABLE public.limites_requisicoes SET (autovacuum_vacuum_scale_factor = 0.05, autovacuum_analyze_scale_factor = 0.05);

ALTER TABLE public.limites_requisicoes ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.limites_requisicoes FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.limites_requisicoes TO service_role;
-- O backend usa sua conexão PostgreSQL existente (proprietário/BYPASSRLS).
-- Sem policies: o navegador nunca acessa esta tabela. Sem FKs: tabela independente.
COMMIT;

-- Verificação pós-migração: RLS ativa, sem acesso para anon/authenticated, tabela vazia.
SELECT c.relname,
  c.relrowsecurity AS rls_ativa,
  has_table_privilege('anon', 'public.limites_requisicoes', 'SELECT') AS anon_pode_ler,
  has_table_privilege('authenticated', 'public.limites_requisicoes', 'INSERT') AS authenticated_pode_gravar,
  (SELECT count(*) FROM public.limites_requisicoes) AS linhas
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relname = 'limites_requisicoes';
-- Esperado: rls_ativa = true, anon_pode_ler = false, authenticated_pode_gravar = false, linhas = 0.

-- Acompanhamento (opcional), depois do deploy: chaves ativas e maiores contagens.
-- SELECT count(*) AS janelas, max(contagem) AS maior_contagem
-- FROM public.limites_requisicoes
-- WHERE expira_em >= extract(epoch FROM now())::bigint;

-- Rollback seguro: primeiro reverta o backend para a versão anterior
-- (ou defina RATE_LIMIT_STORAGE=memory). Execute separadamente.
-- A tabela só guarda contadores temporários; removê-la não perde dados do portal.
-- BEGIN;
-- DROP TABLE public.limites_requisicoes;
-- COMMIT;
