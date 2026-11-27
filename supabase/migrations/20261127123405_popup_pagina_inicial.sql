-- Execute integralmente no SQL Editor do Supabase antes de publicar o backend.
-- CREATE TABLE sem IF NOT EXISTS: interrompe caso já exista uma tabela divergente.
BEGIN;
CREATE TABLE public.popup_inicio (
  id integer PRIMARY KEY DEFAULT 1,
  titulo varchar(255) NOT NULL DEFAULT 'Aviso importante',
  imagem_url varchar(255),
  link_url varchar(2048) NOT NULL DEFAULT '',
  ativo boolean NOT NULL DEFAULT false,
  CONSTRAINT popup_inicio_unico CHECK (id = 1),
  CONSTRAINT popup_inicio_imagem_ativa CHECK (NOT ativo OR NULLIF(imagem_url, '') IS NOT NULL)
);

ALTER TABLE public.popup_inicio ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.popup_inicio FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.popup_inicio TO service_role;
-- O backend usa sua conexão PostgreSQL existente (proprietário/BYPASSRLS).
-- Sem policies para o navegador: leitura pública e escrita autorizada passam pelo Flask.
-- A PK já cria o índice necessário. Sem FKs: configuração única e independente.
INSERT INTO public.popup_inicio (id) VALUES (1);
COMMIT;

-- Verificação pós-migração: uma linha, popup desativado e RLS habilitada.
SELECT p.id, p.titulo, p.ativo, c.relrowsecurity AS rls_ativa,
  has_table_privilege('anon', 'public.popup_inicio', 'SELECT') AS anon_pode_ler,
  has_table_privilege('authenticated', 'public.popup_inicio', 'UPDATE') AS authenticated_pode_editar
FROM public.popup_inicio p
JOIN pg_class c ON c.oid = 'public.popup_inicio'::regclass;

-- Rollback funcional seguro: execute separadamente para retirar o aviso sem perder a arte/configuração.
-- BEGIN;
-- UPDATE public.popup_inicio SET ativo = false WHERE id = 1;
-- COMMIT;
-- SELECT id, ativo FROM public.popup_inicio;
-- Para reverter o código, mantenha esta tabela: removê-la apagaria a configuração.
