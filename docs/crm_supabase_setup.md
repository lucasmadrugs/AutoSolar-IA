# CRM no Supabase

1. No **SQL Editor** do banco do AutoSolar IA, confirme que já existem `projects`, `integradores` e a função `current_integrador_id()` da [migration 001](../backend/migrations/sql/001_multi_tenant_rls_lgpd.sql).
2. Antes de iniciar o novo backend, cole e execute todo o arquivo [add_projeto_acompanhamento.sql](../backend/migrations/sql/add_projeto_acompanhamento.sql). É idempotente. Projetos sem marcos aparecem como **Dimensionado**.
3. Configure `DATABASE_URL` no ambiente do backend com a URI PostgreSQL do Supabase (`postgresql://` ou `postgresql+psycopg://`, com `sslmode=require`) e reinicie a API. Preserve as chaves `JWT_SECRET_KEY` e `LGPD_ENCRYPTION_KEY` da instalação. O CRM não precisa de chaves do Storage. Sem `DATABASE_URL`, o padrão é SQLite local.

## Conferência em um minuto

Execute no SQL Editor. Deve aparecer uma linha com as duas flags verdadeiras e a política `tenant_isolation_projeto_acompanhamento`.

```sql
SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, p.polname
FROM pg_class c
LEFT JOIN pg_policy p ON p.polrelid = c.oid
WHERE c.oid = to_regclass('public.projeto_acompanhamento');
```

Confirme `database_dialect = postgresql` em `GET /health`. A API define `app.current_integrador_id` a partir da sessão autenticada. Para que o RLS seja efetivo, use um papel de aplicação com as permissões necessárias, sem privilégios de superusuário ou `BYPASSRLS`.
