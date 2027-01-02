# Conexão & Sincronização com o Supabase — AutoSolar IA

O **AutoSolar IA** já possui suporte nativo de ponta a ponta ao **Supabase** (PostgreSQL 15+ com Row-Level Security multi-tenant + Supabase Storage 100% privado com Signed URLs temporárias + compatibilidade opcional com Supabase Auth).

---

## 1. Variáveis de Ambiente Necessárias (`backend/.env`)

```env
# Banco PostgreSQL do Supabase (Direct ou Session/Transaction Pooler)
# Aceita tanto `postgresql://` quanto `postgresql+psycopg://` (normalizado automaticamente)
DATABASE_URL=postgresql://postgres.<PROJECT_REF>:<SENHA>@aws-0-sa-east-1.pooler.supabase.com:5432/postgres?sslmode=require

# Segredos privados obrigatórios para PostgreSQL. Preserve os valores já em uso.
JWT_SECRET_KEY=<SEGREDO_JWT>
LGPD_ENCRYPTION_KEY=<CHAVE_LGPD>

# Storage Privado no Supabase (ativado automaticamente quando SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY estão definidos)
STORAGE_BACKEND=supabase
# Sufixos como `/rest/v1/` são removidos automaticamente pela aplicação
SUPABASE_URL=https://<PROJECT_REF>.supabase.co
# Use a chave `service_role` (JWT `eyJ...` em Project Settings -> API Keys -> Legacy API Keys) para a API de Storage v1
SUPABASE_SERVICE_ROLE_KEY=<SUA_SERVICE_ROLE_JWT>
SUPABASE_STORAGE_BUCKET=autosolar-private

# Opcional: habilitar validação de JWT emitidos pelo Supabase Auth
SUPABASE_JWT_SECRET=
```

> **Segurança:** Nunca comite `backend/.env` nem chaves `service_role` no Git. O arquivo `backend/.env` já está protegido no `.gitignore`.

---

### Biblioteca em serviços já publicados

Configure o provedor `supabase` no **backend** do Render. Confira se a URL, a chave privada e o bucket acima pertencem ao mesmo projeto que hospeda os anexos. Em serviços existentes, os campos `sync: false` do Blueprint precisam estar preenchidos no painel do Render. Preserve as chaves de criptografia atuais. Antes de trocar o provedor de um serviço com uploads locais, garanta a persistência desses arquivos e planeje a migração.

Após o deploy, confirme que `GET /health` retorna `storage_backend` igual a `supabase`. Entre na Biblioteca, abra uma norma com anexo e confira a visualização e o download. O contador indica vínculos cadastrados. A leitura do arquivo é verificada ao abrir.

Se o serviço ainda estiver em `local_private`, a Biblioteca procura no Supabase somente normas globais ausentes no disco e somente quando as credenciais estão configuradas. Arquivos de integradoras permanecem no provedor selecionado. A consulta não requer republicar o acervo ou conceder acesso público ao bucket.

## 2. Sincronização Automática em Um Comando (`scripts/conectar_supabase.py`)

O script [`scripts/conectar_supabase.py`](../scripts/conectar_supabase.py) executa automaticamente:

1. **Validação de conectividade** com o PostgreSQL do Supabase e com a API de Storage.
2. **Criação de schema + Migrations SQL com RLS Multi-Tenant:**
   - `Base.metadata.create_all()` (`init_db()`).
   - [`backend/migrations/sql/001_multi_tenant_rls_lgpd.sql`](../backend/migrations/sql/001_multi_tenant_rls_lgpd.sql) (isolamento multi-tenant + LGPD).
   - [`backend/migrations/sql/002_normas_concessionarias_rls.sql`](../backend/migrations/sql/002_normas_concessionarias_rls.sql) (66 concessionárias + normas globais/privadas com RLS).
3. **Provisionamento do Bucket Privado:** garante a existência do bucket `autosolar-private` com `public = false` e limite de `50 MB` por arquivo.
4. **Seed & Upload Deduplicado por `SHA-256` da Biblioteca Técnica:**
   - Popula os 55 equipamentos solares (módulos e inversores), as 66 concessionárias, a Base Regulatória Nacional e os checklists de projeto.
   - Sobe os arquivos validados do cofre (`storage/normas_brutas/`) para `global/normas/...` no Supabase Storage **deduplicando por `SHA-256`** entre concessionárias do mesmo grupo econômico (economizando ~75% de espaço no plano gratuito de 1 GB!).
5. **Smoke Test Ponta a Ponta:** confirma contagens SQL, políticas RLS ativas, geração de Signed URL e leitura de cabeçalho `%PDF-` diretamente do Supabase Storage.

### Comandos

```bash
# 1. Testar conectividade sem alterar dados
backend/.venv/bin/python scripts/conectar_supabase.py --apenas-testar

# 2. Executar migração, RLS, seed e sincronização completa da Biblioteca
backend/.venv/bin/python scripts/conectar_supabase.py

# 3. Sincronizar apenas banco PostgreSQL/RLS (sem enviar binários ao Storage)
backend/.venv/bin/python scripts/conectar_supabase.py --pular-upload-storage
```

## Isolamento por integradora no PostgreSQL

O FastAPI aplica [rls_autosolar.sql](../backend/migrations/sql/rls_autosolar.sql) na
mesma transação em que inicializa as tabelas. O script de conexão também executa
essa migração depois das anteriores. A configuração exige o esquema `public` e
uma conexão de serviço proprietária das tabelas, com permissão para criar o papel
`autosolar_tenant` ou com esse papel já concedido diretamente. O papel deve ser
`NOLOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS NOCREATEROLE`. Se a instalação falhar,
a API interrompe a inicialização. Reserve uma janela para a primeira atualização
pois a criação das políticas exige bloqueios nas tabelas.

A autenticação, a recuperação de senha e a carga inicial usam a conexão de serviço.
Nas operações da integradora, a API assume `autosolar_tenant` e define a empresa
validada no servidor por transação. O contexto é reaplicado após commit ou rollback.
O frontend acessa o FastAPI. Os papéis `anon` e `authenticated` não recebem acesso
direto a essas tabelas. As normas globais permanecem compartilhadas e podem ser
gerenciadas pelos administradores, conforme a regra da biblioteca.

### Erro 500 ao entrar ou cadastrar no Render

Procure `permission denied to set role "autosolar_tenant"` nos logs do Render.
No PostgreSQL 16 ou superior, o criador de um papel pode administrá-lo sem poder
assumi-lo. Nesse caso, até uma API que responde `200` em `/health` pode falhar
ao executar `SET LOCAL ROLE` durante a autenticação.

Na conexão usada pela API, confira a permissão com esta consulta (PostgreSQL 16+).

```sql
SELECT current_user, pg_has_role(current_user, 'autosolar_tenant', 'SET') AS pode_assumir;
```

Se o resultado for `false`, publique a versão corrigida no Render. Na inicialização,
a migração concede `SET` à conta de serviço se ela puder administrar o papel.
Se o banco exigir intervenção do administrador, ele pode executar o comando abaixo
no SQL Editor do Supabase **somente se a conta da API for `postgres`**. Para outra
conta, substitua `postgres` pelo papel de serviço confirmado na conexão da API.

```sql
GRANT autosolar_tenant TO postgres WITH SET TRUE, INHERIT FALSE;
```

O SQL Editor pode usar uma conta diferente da API. Verifique a permissão novamente
com a conta da API e teste o login e o cadastro. Mantenha o RLS ativo e preserve
as chaves existentes conforme o [guia de criptografia](criptografia.md).

### Teste de isolamento

Para testar em PostgreSQL descartável, defina `AUTOSOLAR_TEST_POSTGRES_URL` e execute
`python -m pytest -q tests/test_postgres_rls.py` em `backend`. O teste cria empresas e
projetos fictícios e usa uma única conexão no pool. SQLite continua usando os filtros
da API e não oferece RLS nativo.

## Prova negativa da Data API (item 267)

O teste `test_data_api_denied` usa o PostgreSQL descartável do CI. O navegador
da plataforma usa FastAPI. Um usuário autenticado do produto não precisa de
acesso direto pelo papel PostgreSQL `authenticated`.

A prova mede o resultado do [perfil de isolamento](../backend/security/data_api.sql)
aplicado após as migrations, dentro de uma transação de teste. **O perfil não é
aplicado no startup nem comprova a configuração de um ambiente publicado.**
As migrations existentes têm escopos diferentes de FORCE e algumas revogações
condicionais à existência dos papéis. Repetir a inicialização antiga pode
remover FORCE de catálogos.

1. Cria os dois papéis sem login, tabela, view atualizável, funções de leitura e
   escrita com privilégios do proprietário e um modelo mínimo de
   `storage.buckets` e `storage.objects`. Concede acesso direto e via PUBLIC e
   confirma operações permitidas antes do isolamento.
2. Recusa bucket público e aplica o perfil duas vezes. Para cada papel, verifica
   as ACLs efetivas de tabelas, colunas e rotinas no catálogo. Exige SQLSTATE
   42501 em SELECT, INSERT, UPDATE, DELETE, chamadas das funções e uso da sequência
   de projetos. Verifica ENABLE e FORCE em cada tabela.
3. Devolve privilégios CRUD a ambos e simula uma política permissiva nas tabelas
   sintéticas. A política restritiva mantém linhas invisíveis, bloqueia inserção
   e impede alteração e exclusão. O teste reverte os objetos sintéticos ao sair.

### Limites da prova

O SQL pressupõe esquema public exclusivo do AutoSolar, controle administrativo
sobre os objetos e acesso de serviço compatível com FORCE. Pode interromper
autenticação, tarefas de serviço e extensões que dependam dos privilégios
anteriores. Não execute em banco compartilhado ou em produção. Não altere
tabelas gerenciadas do Supabase com esse roteiro. A prova cobre os objetos
presentes na execução. Refaça a conferência depois de criar objetos ou trocar
o proprietário. Não há concessão de BYPASSRLS pelo script.

O CI valida a fronteira PostgreSQL. Para validar também PostgREST e Storage HTTP,
use uma instância Supabase descartável autorizada, com dados sintéticos e
bucket privado. Confira as operações com chave pública e sessão de teste,
sem chave de serviço no cliente. Compare leituras e tentativas de gravação com
um controle autorizado e confirme que os objetos originais ficaram intactos.
Não confunda ausência de rota ou sessão inválida com prova de isolamento.
