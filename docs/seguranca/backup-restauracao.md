# Backup conjunto e ensaio de restauração

**Responsáveis** — Xará opera e registra a prova. Lucas autoriza janela, acesso, retenção e publicação. Os comandos para o beta são um roteiro para os responsáveis. Nenhuma credencial, cópia remota, tarefa agendada ou notificação foi configurada por este PR.

## O que recuperar

O formato adotado é `pg_dump -Fc` do schema `public` mais os bytes originais do bucket privado, em um diretório por captura. O [roteiro de criptografia](../criptografia.md) exige preservar as chaves separadamente. O dump contém dados pessoais e pode conter credenciais derivadas. Usar disco e cópia externa cifrados, permissões privadas e acesso auditado. Nunca anexar ao Git, PR, CI ou chat.

| Área | Origem e finalidade |
|---|---|
| Banco | Todas as tabelas de `public`, funções, sequências, índices, gatilhos e políticas incluídos pelo pg_dump. Inclui auditoria, CRM 011, direitos 012 e beta 013. |
| Bucket privado | `SUPABASE_STORAGE_BUCKET` (padrão do código `autosolar-private`). Em S3 vale `S3_BUCKET_NAME`, em disco vale `PRIVATE_STORAGE_DIR`. Conferir o backend efetivo na janela. |
| `tenants/{empresa}/projetos/{projeto}/{tipo}/` | Faturas, fotos, ART e documentos do fluxo. Conferir anexos, configuração de homologação, históricos e filas de exclusão. |
| `tenants/{empresa}/perfil/{tipo}/` | Logo, assinatura, documentos técnicos de equipamentos, fichas e uploads que ainda aguardam vínculo com projeto. Preservar inclusive rascunhos. |
| `tenants/{empresa}/normas/{sigla}/` e `global/normas/{sigla}/` | Documentos normativos privados e globais. |
| Fora do pacote | Roles, donos, ACLs, extensões externas a public, configuração Supabase, políticas do bucket, serviços Auth/Storage e segredos. Manter inventário restrito das configurações e versões das chaves LGPD/HMAC no cofre independente. URLs externas e ativos empacotados dependem do fornecedor ou do build preservado. |

A exportação SQL de metadados do Storage não recupera os objetos. Guardar o inventário do provedor com versões, MIME e políticas em área restrita à parte. Se houver referências antigas em `/uploads/`, múltiplos buckets ou objetos fora do padrão, interromper a declaração de cobertura até conciliá-los.

## Prova repetível sem credenciais

Linux, usuário comum, Python 3.12 com dependências do backend e de teste, ferramentas do servidor PostgreSQL no PATH. Na raiz do checkout sem `.env`, ajustar somente o diretório dos binários locais conforme a versão.

```bash
set -eu
umask 077
test ! -e backend/.env && test ! -e .env
lab="$(mktemp -d)"
env -i PATH="/usr/lib/postgresql/17/bin:$PATH" HOME="$lab" TMPDIR="$lab" \
  APP_ENV=test PYTHONPATH=backend DATABASE_URL="sqlite:///$lab/test.sqlite" \
  STORAGE_BACKEND=local_private PRIVATE_STORAGE_DIR="$lab/storage" \
  bash -ec 'export JWT_SECRET_KEY="$(openssl rand -hex 48)"
    exec backend/.venv/bin/python -m pytest -q -rs backend/tests/test_backup_restore.py'
```

Exigir zero falhas e zero skips. As fixtures criam uma projeção sintética, com chaves efêmeras, sem migrations. Cada cluster tem socket Unix privado, TCP desativado e diretório conferido no servidor. Apenas os testes simulam o terminal da confirmação do #65. O ensaio positivo usa 19 tabelas e três objetos cifrados. Também há falhas induzidas de hash, dump truncado mesmo com novo hash, RLS, tabela, vínculo, índice da 013, cifra, órfãos, privilégio e substituição de alvo.

## Captura pelo Xará

1. **Preparar antes da janela.** Usar executor privado, sem `.env`, diretórios cifrados fora do repo e binários compatíveis com a origem. Fixar versões de servidor e ferramentas no registro. A CLI só recebe um diretório absoluto de socket Unix privado do operador (0700, sem symlink), porta 5432 e banco `postgres`. Não recebe URI. Para um servidor remoto, o operador deve provisionar previamente um acesso privado por socket, por exemplo PgBouncer local em **modo sessão**, destino único conferido, TLS com verificação completa até a origem e duas sessões simultâneas para snapshot. Não usar pool por transação. Confirmar o vínculo do socket ao projeto certo por canal independente. A etiqueta `beta` não comprova identidade.
2. **Credenciais.** Lucas deve autorizar uma identidade de leitura exclusiva que consiga ler todas as tabelas e sequências mesmo com RLS, sem receber permissões de escrita. Credencial em `.pgpass` privado 0600 no HOME dedicado ou autenticação local do proxy. Nunca reutilizar a role da API. O modo beta recusa superusuário, criação de roles/bancos, CREATE em public e DML/truncate nas tabelas. Auditar também privilégios indiretos e funções. Se o provedor não permitir leitura integral segura, parar e escalar. Não desligar RLS. Para arquivos, preparar perfil `privado` do rclone de leitura e listagem apenas, com endpoint compatível, TLS e configuração protegida. Se isso não estiver disponível, pedir exportação privada verificável ao operador.
3. **Congelar as escritas** em todas as instâncias, uploads, jobs, filas de expurgo e alterações de schema. Drenar operações em curso e registrar hora UTC. Manter o bloqueio até concluir a segunda conferência remota. Sem janela consistente, descartar a captura como ponto de recuperação conjunto. O snapshot do PostgreSQL não inclui o bucket.
4. **Executar em shell limpo** na raiz do repo. Exemplo com diretórios provisionados pelo operador, HOME dedicado, bucket padrão já conferido e PostgreSQL 17. Ajustar os nomes locais antes de aprovar o agendamento. Não rodar com rastreamento de comandos.

```bash
env -i HOME=/seguro/operador PATH=/usr/lib/postgresql/17/bin:/usr/local/bin:/usr/bin:/bin \
  DATABASE_URL=sqlite:///:memory: STORAGE_BACKEND=local_private APP_ENV=test PYTHONPATH=backend \
  bash --noprofile --norc <<'CAPTURA'
set -euo pipefail
umask 077
trap 'echo BACKUP_FAILED >&2' ERR
test ! -e backend/.env
exec 9>/seguro/operador/captura.lock
flock -n 9
stage="$(mktemp -d /seguro/entrada/lote.XXXXXXXX)"
rclone copy privado:autosolar-private "$stage" --quiet 2>/dev/null
rclone check privado:autosolar-private "$stage" --download --quiet 2>/dev/null
result="$(backend/.venv/bin/python -m scripts.backup_restore backup \
  --origin beta --socket /seguro/socket --role backup_reader \
  --storage "$stage" --vault /seguro/lotes --keep 7)"
rclone check privado:autosolar-private "$stage" --download --quiet 2>/dev/null
printf '%s\n' "$result"
CAPTURA
```

5. **Evidência.** Aceitar somente saída zero, `BACKUP_OK`, ID novo e SHA-256 do manifesto. Guardar o hash em registro independente imutável, junto da origem aprovada, janela, versões, responsável e duração. O manifesto contém UTC do snapshot, contagens de todas as tabelas, estado de RLS, números de políticas/gatilhos, bytes e hashes do dump e da árvore ordenada de arquivos. Não contém caminhos de objetos. A CLI rejeita variáveis PG*, executa leitura repetível com snapshot exportado para pg_dump e exige visibilidade integral. `row_security=off` na transação faz o PostgreSQL recusar filtragem parcial, sem mudar política ou conceder acesso. Verifica a árvore antes, durante e depois. Só publica o pacote por rename ao final.
6. **Separar e proteger.** Se falhar a última conferência, colocar o lote em quarentena e repetir com nova janela. Não promover o resultado. Após conferir a cópia cifrada externa e seu hash independente, descartar o staging privado pelo procedimento de retenção do operador. A rotação local mantém os últimos sete lotes completos por origem por padrão, ajustável por `--keep`. Ela ocorre na publicação local, antes da prova de restauração. Manter a última cópia testada e a pré-migration fora da rotação, em domínio de falha separado. Nunca executar lotes simultâneos. Se houver interrupção, verificar sobras privadas antes de reutilizar o executor.
7. **Agendamento proposto.** Xará deve instalar o bloco em executor privado somente depois de validar congelamento, retomada e cópia externa. Lucas define frequência, retenção, RPO/RTO e destino do alerta. Proposta inicial diária, antes de cada publicação e ensaio mensal ou após alteração de schema. Enquanto não houver janela coordenada, executar manualmente. Integrar `BACKUP_FAILED` no stderr, status diferente de zero, timeout e ausência de `BACKUP_OK` no intervalo ao monitor escolhido. Abrir incidente, preservar último lote bom, bloquear publicação, avisar Lucas e repetir após corrigir. Simular falha e exigir recibo antes de considerar o alerta ativo.

## Restaurar e decidir

O comando abaixo **só ensaia**. Usar máquina isolada sem rede, limpa, com temporários cifrados, binários confiáveis, usuário sem privilégios e lote montado somente leitura. Um dump pode conter SQL executável. Só aceitar origem confiável e SHA do registro independente. Não recalcular a confiança a partir do próprio pacote. Injetar a versão correta da chave em arquivo efêmero privado, separado do lote. O JWT é aleatório e local.

```bash
read -r -p "ID do lote aprovado: " lote
read -r -p "SHA-256 independente: " hash
env -i HOME=/seguro/ensaio PATH=/usr/lib/postgresql/17/bin:/usr/local/bin:/usr/bin:/bin \
  APP_ENV=test DATABASE_URL=sqlite:///:memory: STORAGE_BACKEND=local_private PYTHONPATH=backend \
  bash -ec 'export LGPD_ENCRYPTION_KEY="$(cat /seguro/chaves/lgpd)"
    export JWT_SECRET_KEY="$(openssl rand -hex 48)"
    exec backend/.venv/bin/python -m scripts.backup_restore restore \
      --bundle "/seguro/lotes/$1" --sha256 "$2" --work /seguro/ensaio/clone' -- "$lote" "$hash"
```

- Conferir no terminal o caminho novo exibido. Declarar data UTC do dia e digitar `APLICAR DDL /seguro/ensaio/clone:5432/postgres` apenas se o alvo corresponder. A trava do #65 roda antes do initdb. Não há DDL na captura. Não automatizar as respostas. O restore cria o próprio cluster, copia arquivos, usa pg_restore em transação única com papel sem superusuário, verifica e destrói o clone mesmo em falha normal.
- Exigir `RESTORE_OK`, `ready=["011","012","013"]`, 16 consultas de negócio e totais iguais ao manifesto. Incluem vínculos de empresa, usuário, cliente, projeto, perfil, proposta, anexo, auditoria, CRM, convites, interesse, eventos, snapshots, sinais e extrações. O verificador de startup do #65 confere também políticas, colunas, índices e gatilhos. O ensaio não reproduz grants nem testa o provedor.
- `MANIFEST_HASH`, `DUMP_HASH`, `PG_RESTORE`, `STORAGE_HASH`, `STORAGE_DECRYPT`, `RLS`, `SCHEMA_0xx` ou divergência de contagens bloqueiam liberação. Recuperar outra cópia íntegra ou a chave correta. Em `ORPHANS`, `missing` conta chaves sem objeto e `extra` objetos sem referência. Investigar os dois no ambiente restrito, inclusive rascunhos e expurgos pendentes. Nunca excluir automaticamente nem misturar pontos no tempo. Registrar apenas totais. Um processo morto à força pode deixar cluster ou dados residuais. Isolar e descartar a máquina após a perícia.
- **Recuperação real, sob autorização separada.** Lucas aprova a perda possível desde o ponto escolhido. Xará preserva o estado corrente, bloqueia escritas e restaura em infraestrutura nova e privada pelo procedimento do provedor. Recriar extensões, roles e políticas revisadas, importar public e depois o bucket do mesmo ID, preservar chaves e MIME. Reaplicar privilégios mínimos revisados fora do ensaio. Conferir hashes, contagens, duas empresas isoladas, ledger, leitura de arquivos, readiness e teste logado antes de trocar banco e storage juntos. Manter o par anterior isolado para recuo e reconciliar escritas posteriores sem repetir concessões. Registrar tempo de recuperação e perda efetivos no [registro de incidente](incidentes.md).
