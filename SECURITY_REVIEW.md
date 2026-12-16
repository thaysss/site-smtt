# Revisão de segurança

Implementado: segredos aleatórios em desenvolvimento; rejeição de chaves curtas ou placeholders em produção; limites de pooling PostgreSQL; rejeição de JSON inválido ou não objeto; limites de senhas; rollback no handler global; rastreamento em respostas antecipadas; validação do request ID; remoção de confiança em X-Forwarded-For; .env.example do frontend.

## Riscos e trabalho restante

- Limitador de requisições: resolvido o armazenamento compartilhado. Em produção os contadores ficam no PostgreSQL (`limites_requisicoes`, janela deslizante aproximada, chave HMAC sem IP em texto, limpeza de janelas expiradas) e valem para todos os workers e servidores; se o banco falhar, cai para a memória do processo. No Lightsail o backend confia em um salto de proxy (Caddy, `TRUSTED_PROXY_HOPS=1`). Pendente: as requisições que passam pelo rewrite da Vercel chegam ao Caddy com o IP da borda da Vercel, então usuários atendidos pela mesma borda ainda compartilham o limite. Confiar no X-Forwarded-For da Vercel exige uma prova de origem (por exemplo, cabeçalho secreto) antes de ser habilitado.
- Revisar autorização por proprietário nos downloads /api/uploads e /static/uploads; separar documentos pessoais e mídia pública. URLs difíceis de adivinhar não substituem autorização.
- Revisar revogação e permissões atuais de administradores e isolamento dos tipos de JWT em todas as rotas.
- Tokens em localStorage ficam acessíveis a JavaScript. Avaliar cookies HttpOnly com CSRF e CSP.
- Extrair validações e casos de uso dos arquivos public.py/admin.py. Nenhum módulo de billing foi identificado.
- Completar validação por campo e tipo; proteção de JSON não valida todas as regras de negócio. Revisar conteúdo de uploads e análise antimalware.
- Revisar logs para impedir exposição de dados pessoais e segredos em caminhos e exceções.
- Usar pooler Supabase e TLS na DATABASE_URL; dimensionar conexões por workers e réplicas. Limites locais não configuram o pooler remoto.
- Conferir RLS/grants, backups, restauração e monitoração reais. Infraestrutura e banco em produção não foram acessados.

O limitador compartilhado exige o SQL `supabase/migrations/20261216120000_limites_requisicoes.sql`; as demais mudanças desta revisão não alteram esquema ou dados. Esta revisão inicial não certifica prontidão para produção.
