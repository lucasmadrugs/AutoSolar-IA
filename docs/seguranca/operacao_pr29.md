# Operação da integração de segurança

## Antes de qualquer publicação

1. Validar em staging uma cópia restaurável do banco e o plano de retorno. Congelar gravações durante a migração. O rollback de aplicação requer compatibilidade de esquema e cookies. Preservar as chaves existentes e os dados cifrados.
2. Com papel de migração autorizado, atualizar o esquema da main, inclusive BOM e overrides de diagrama. Para banco novo, `PYTHONPATH=backend python -c 'from app.core.database import init_db; init_db()'` cria as tabelas e aplica as políticas. O comando também executa a migração de dados sensíveis e exige as chaves corretas. Executar apenas na janela de manutenção.
3. Aplicar os arquivos SQL de `backend/migrations/sql` na ordem 004, 005, 006, 007 e `rls_autosolar.sql` com parada no primeiro erro e em transação. Se a role de runtime for diferente da de migração, o DBA deve conceder explicitamente SET para `autosolar_tenant` sem herança e validar os acessos de serviço para autenticação, contadores e sessões antes de restringir a transação. Não dar BYPASSRLS ao papel de tenant. O pré-voo verifica estrutura, RLS e SET ROLE sem executar DDL. Uma falha interrompe o boot e aparece no log. Investigar o erro antes de reiniciar.
4. Em manutenção exclusiva, inicializar os catálogos com a conexão de manutenção autorizada, separada do tráfego de tenant. Conferir os PDFs e o manifesto do mesmo commit.

```bash
PYTHONPATH=backend python - <<'PY'
from app.core.database import SessionLocal
from app.services.equipment_library import ensure_default_equipment_library
from app.services.normas_seed import ensure_normas_concessionarias_seeded
with SessionLocal() as db:
    ensure_default_equipment_library(db)
    ensure_normas_concessionarias_seeded(db)
PY
```

5. Conferir no ambiente privado `DATABASE_URL`, `JWT_SECRET_KEY`, `LGPD_ENCRYPTION_KEY`, backend de storage, bucket privado e permissões de listar, ler, mover, criar e excluir objetos. Manter `COOKIE_SECURE=true`, `COOKIE_SAMESITE=lax`, `CORS_ORIGINS` com origem HTTPS exata sem caminho e `TRUSTED_PROXIES` limitado aos saltos verificados. O Uvicorn mantém o peer TCP para o extrator. Validar por dois clientes em staging. Não sincronizar Blueprint automaticamente nem substituir chaves.
6. Apenas depois das verificações e da aprovação, publicar e checar `/health`. O entrypoint aguarda até 150 tentativas e detecta encerramento prematuro do backend. **Todos precisarão entrar novamente**. Executar o [bootstrap privado](platform_admin_bootstrap.md) na janela reservada.

## Limites e decisões

- Login preserva o limite por IP e aplica a pressão da conta ao par que falhar. Captcha permanece desligado até existir uma interface de desafio utilizável, com provedor e segredo configurados juntos. Cadastro 201/400 permite enumeração. O modo 202 uniforme precisa de confirmação de e-mail obrigatória, bloqueio de uso antes da confirmação e UX própria para ativação.
- Família de sessão com teto de 30 dias por padrão e rotação com 5 segundos de tolerância para o token imediatamente anterior no mesmo IP e agente. Esse sinal não comprova identidade. O balanço entre troca de rede e detecção de reuso exige acompanhamento.
- Reservas de projeto e storage usam locks transacionais. O inventário físico percorre o prefixo privado do tenant e inclui bytes cifrados, versões abandonadas, uploads de perfil, equipamento, normas privadas, projetos, fluxo guiado e rascunhos. Globais usam outro prefixo. Não há coleta automática de órfãos. A listagem remota pode aumentar latência e custo. Verificar paginação, consistência e movimentação em staging antes da publicação. Uma falha de inventário bloqueia novas gravações.
- Tentativas caras são cobradas antes do processamento, inclusive falhas. Os limites da fila são por processo. Operações compostas cobram o tipo da rota, com trava adicional na conversão LibreOffice. Bloqueios de projeto e operação são amostrados em intervalos de cinco minutos. Programar a execução diária de `retencao_quotas.sql` sob papel de manutenção autorizado, repetindo lotes até esgotar registros com mais de 30 dias.
- PDF inline exige validação estrutural e rejeita ações executáveis, anexos e conteúdo ativo identificados pelo validador. A política recusa uploads XLSM, partes VBA e vínculos externos OOXML. DOC/XLS binários e ODT são formatos reconhecidos para download, sem garantia de ausência de macros. Não executar automaticamente documentos enviados. Os modelos oficiais empacotados da Energisa seguem o fluxo próprio. A validação não substitui antivírus.
- O build da imagem roda em CI sem push e usa smoke em rede isolada com SQLite descartável. O teste PostgreSQL usa uma instância separada. Nenhum deles comprova os grants reais, a cadeia de proxy ou o tempo de partida no Render.

## Atualizar dependências

Em cada alteração do Dependabot em `backend/requirements.txt`, revisar o pacote e regenerar o lock a partir da raiz, com Python 3.12 e uv 0.13.9. Para atualizar um pacote ainda permitido pelo intervalo, acrescentar `--upgrade-package` com seu nome ao primeiro comando. Conferir o diff de versões transitivas e hashes e incluir o lock no mesmo PR.

```bash
uv pip compile --generate-hashes --python-version 3.12 --python-platform x86_64-unknown-linux-gnu backend/requirements.txt -o backend/requirements.lock
python -m pip install --require-hashes -r backend/requirements.lock
python -m pip install -r backend/requirements-dev.txt
python -m pip check
pip-audit -r backend/requirements.lock --no-deps --disable-pip
```

Reexecutar os testes com PostgreSQL descartável, o build e o smoke. Investigar os alertas sem desativar o scan. Reavaliar as exceções por fingerprint do Gitleaks se os commits mudarem.

## Exceção temporária do Pillow 13.0.0

- [ ] **Sócios — revisar até 2027-01-09 UTC** no [PR #30](https://github.com/lucasmadrugs/AutoSolar-IA/pull/30). O CI deixa de ignorar [CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) nessa data ou se mudar o pin. Qualquer extensão exige decisão explícita registrada. O comando local acima mantém a auditoria integral.
- O Pillow 13.0.0 continua vulnerável a encerramento do processo em operações inteiras de divisão ou módulo de `ImageMath`. Em 2026-12-23, a [correção upstream](https://github.com/python-pillow/Pillow/pull/10641) já estava integrada, prevista para 13.1.0, ainda ausente do PyPI.
- `git grep -inE 'imagemath|_imagingmath' ad3746b -- .` não encontrou referências. Nos fontes Python dos 68 pacotes do lock, só houve referência na própria implementação `PIL/ImageMath.py`. A trava offline [test_p13_ci_deps_container.py](../../backend/tests/test_p13_ci_deps_container.py) detecta referências literais inclusive em imports com alias e scripts. Análise estática não exclui chamadas dinâmicas ou mudanças transitivas futuras.
- Assim que houver versão corrigida, confirmar a correção publicada, subir o mínimo de Pillow em `backend/requirements.txt` e executar o bloco acima com `--upgrade-package pillow` no comando do uv. Conferir versão e hashes. No mesmo PR, retirar a condicional e `--ignore-vuln` do CI, restaurar o comando integral, remover o teste de ImageMath, restaurar a proibição total de exceções e encerrar esta pendência. Repetir auditoria, pytest e CI completo.
