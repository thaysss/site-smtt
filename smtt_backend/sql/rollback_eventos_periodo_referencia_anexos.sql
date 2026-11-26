-- Execute somente após reverter o código. Recusa apagar dados preenchidos.
BEGIN;
LOCK TABLE public.solicitacoes_eventos, public.autos_infracao IN ACCESS EXCLUSIVE MODE;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM public.solicitacoes_eventos
      WHERE data_fim_evento IS NOT NULL OR NULLIF(ponto_referencia, '') IS NOT NULL
        OR (anexos_evento IS NOT NULL AND anexos_evento::text NOT IN ('[]', 'null')))
     OR EXISTS (SELECT 1 FROM public.autos_infracao WHERE NULLIF(ponto_referencia, '') IS NOT NULL)
  THEN
    RAISE EXCEPTION 'Rollback cancelado: existem dados novos. Exporte e preserve esses dados antes de reverter.';
  END IF;
END $$;
ALTER TABLE public.solicitacoes_eventos
  DROP COLUMN data_fim_evento, DROP COLUMN ponto_referencia, DROP COLUMN anexos_evento;
ALTER TABLE public.autos_infracao DROP COLUMN ponto_referencia;
COMMIT;
