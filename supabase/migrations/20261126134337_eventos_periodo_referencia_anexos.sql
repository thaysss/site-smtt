-- Execute TODO este SQL no SQL Editor do Supabase antes de publicar o backend.
BEGIN;
ALTER TABLE public.solicitacoes_eventos
  ADD COLUMN IF NOT EXISTS data_fim_evento varchar(50),
  ADD COLUMN IF NOT EXISTS ponto_referencia varchar(255),
  ADD COLUMN IF NOT EXISTS anexos_evento json;
ALTER TABLE public.autos_infracao
  ADD COLUMN IF NOT EXISTS ponto_referencia varchar(255);

-- Não mascara colunas preexistentes com definições incompatíveis.
DO $$
DECLARE campo record;
BEGIN
  FOR campo IN SELECT * FROM (VALUES
    ('solicitacoes_eventos', 'data_fim_evento', 'character varying', 50),
    ('solicitacoes_eventos', 'ponto_referencia', 'character varying', 255),
    ('solicitacoes_eventos', 'anexos_evento', 'json', NULL::integer),
    ('autos_infracao', 'ponto_referencia', 'character varying', 255)
  ) AS esperado(tabela, coluna, tipo, tamanho)
  LOOP
    IF NOT EXISTS (
      SELECT 1 FROM information_schema.columns
      WHERE table_schema = 'public' AND table_name = campo.tabela
        AND column_name = campo.coluna AND data_type = campo.tipo
        AND character_maximum_length IS NOT DISTINCT FROM campo.tamanho
        AND is_nullable = 'YES'
    ) THEN
      RAISE EXCEPTION 'Definição incompatível: %.%', campo.tabela, campo.coluna;
    END IF;
  END LOOP;
END $$;
-- Mantém registros antigos (fim desconhecido), requerimento original, RLS,
-- policies e grants/revokes existentes. Nenhuma nova tabela, FK ou acesso público.
-- Sem índices novos: campos descritivos, sem consultas por esses campos.
COMMIT;

-- Verificação pós-migração: deve retornar quatro linhas.
SELECT table_name, column_name, data_type, character_maximum_length, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public' AND (
  (table_name = 'solicitacoes_eventos' AND column_name IN ('data_fim_evento', 'ponto_referencia', 'anexos_evento'))
  OR (table_name = 'autos_infracao' AND column_name = 'ponto_referencia')
)
ORDER BY table_name, column_name;
