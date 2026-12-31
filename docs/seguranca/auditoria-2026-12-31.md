# Auditoria de segredos e dependências • 31/12/2026 UTC

Base `47c6cc019e2d2955e3a0ba23791c062616cda080`. Revisão somente de leitura do repositório e dos avisos públicos. Nenhuma credencial foi experimentada, nenhum ambiente de produção foi consultado e nenhuma chave foi rotacionada.

| Severidade | Resultado | Ação |
|---|---|---|
| Crítica ou alta | Nenhum segredo real confirmado. Nenhuma vulnerabilidade alta ou crítica nas dependências auditadas. | Manter monitoramento. |
| Média | Pillow 13.0.0 afetado por CVE-2026-137940. Sem versão corrigida publicada na consulta. | Reavaliar antes de 09/01/2027 UTC. |
| Informativa | 20 falsos positivos no histórico, 18 deles presentes na árvore. Nenhuma exceção órfã, duplicada ou ampla. | Manter as 20 exceções exatas. |

## Alcance e evidências

- Clone completo, após atualização de branches e tags. 403 commits alcançáveis por referências locais, 385 na ancestralidade da main. Árvore de 1.504 arquivos versionados extraída por `git archive`. O único arquivo de ambiente encontrado no histórico por nome foi `backend/.env.example`.
- Gitleaks 8.24.2 com redação integral, sem supressões de linha. Repetição em espelho bare fora da árvore, sem carregar o arquivo de exceções, com `--log-opts='--all --full-history'`. O scanner contabilizou 290 commits com diferenças examinadas. Comparação exata entre os 20 identificadores retornados e as 20 entradas únicas. Varredura independente em modo diretório e comparação de cada linha com o blob original.
- Segunda verificação por padrões nos 3.861 blobs distintos e nas mensagens dos 403 commits. Procurou assinaturas de provedores e chaves privadas nos bytes, e credenciais em URLs, cabeçalhos, atribuições e variáveis nos textos. Dos 74 candidatos distintos por tipo e conteúdo, 20 eram nomes Python que continham o prefixo buscado, 4 eram URLs exemplificativas com marcadores, 1 era um cabeçalho sintético em teste e 49 eram atribuições. Estas se dividem entre dados de teste, referências a variáveis ou caminhos, geração em tempo de execução, exemplos e texto de interface. Nenhum candidato nas mensagens. Nenhum valor reproduzido aqui.
- O resultado cobre as referências disponíveis. Não alcança clones alheios, objetos inacessíveis, arquivos ignorados locais, conteúdo cifrado ou todo conteúdo interno de formatos compactados. Nenhum teste de validade em provedores.

## Revisão individual de .gitleaksignore

Cada entrada abaixo é um falso positivo informativo da regra `generic-api-key`. O arquivo usa o SHA completo, caminho, regra e linha. A tabela abrevia o SHA e segue a ordem do arquivo. A coluna atual indica a linha correspondente em `47c6cc0`. As duas ocorrências apenas históricas continuam reproduzíveis no scan do histórico.

| Commit | Arquivo | Linha original | Atual | Evidência |
|---|---|---:|---:|---|
| `b7a667f82` | `backend/tests/test_p03_upload_xss_security.py` | 372 | 383 | Referência de objeto privado no teste de upload |
| `1a4bf9bff` | `backend/tests/test_p12_sessions_and_tokens.py` | 232 | 234 | Segredo sintético do teste de sessão |
| `2ec980f29` | `.github/workflows/ci.yml` | 61 | — | Chave fixa do job de pytest histórico. A CI atual gera uma por execução |
| `de396ffae` | `backend/tests/test_p11_sync_and_quotas.py` | 37 | 37 | Senha de cadastro da fixture de quotas |
| `98dfc8a36` | `backend/tests/test_p12_sessions_and_tokens.py` | 137 | 139 | Senha de teste de sessão |
| `98dfc8a36` | `backend/tests/test_p12_sessions_and_tokens.py` | 157 | 159 | Senha da mesma fixture em novo passo |
| `98dfc8a36` | `backend/tests/test_p12_sessions_and_tokens.py` | 165 | 167 | Campo de senha em teste de troca |
| `98dfc8a36` | `backend/tests/test_p12_sessions_and_tokens.py` | 166 | 168 | Campo de senha em teste de troca |
| `de693bfb7` | `backend/tests/test_location.py` | 52 | 53 | Senha da fixture de localização |
| `715df5586` | `backend/tests/test_energisa_v9.py` | 77 | 78 | Senha da fixture Energisa |
| `21941f49c` | `backend/tests/test_bom.py` | 28 | 30 | Senha da fixture de materiais |
| `a03daa167` | `backend/tests/test_normas_arquivos.py` | 18 | 20 | Chave de objeto PDF no teste de arquivos |
| `f5584f3f3` | `backend/tests/test_postgres_rls.py` | 33 | 71 | Senha do login no PostgreSQL descartável |
| `9968ae933` | `docs/auditoria_unifilar/padroes/energisa_ndu013.json` | 238 | 238 | Identificador de carimbo no JSON do desenho |
| `9968ae933` | `docs/auditoria_unifilar/padroes/cpfl_ged15303.json` | 218 | 261 | Identificador de carimbo no JSON do desenho |
| `9968ae933` | `docs/auditoria_unifilar/padroes/neoenergia_disnor031.json` | 183 | 228 | Identificador de carimbo no JSON do desenho |
| `795b65851` | `backend/tests/test_neoenergia_modularity_hardening.py` | 222 | 228 | Marcador sintético em asserção de segurança |
| `2b6ccae39` | `frontend/src/lib/api.ts` | 778 | 1079 | Identificador de anexo CPFL no cliente |
| `2b6ccae39` | `frontend/src/lib/api.ts` | 780 | 1081 | Identificador de anexo CPFL no cliente |
| `d7917f771` | `backend/app/services/storage_service.py` | 589 | — | Parâmetros Key e IfNoneMatch na cópia de objeto S3 |

## Dependências e decisão sobre Pillow

Em 31/12/2026, o [aviso do GitHub](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) classifica a falha como média e não indica versão corrigida. O [OSV](https://osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9) inclui 13.0.0. A [correção upstream](https://github.com/python-pillow/Pillow/pull/10641) foi integrada em 27/11/2026, com marco 13.1.0. O [PyPI](https://pypi.org/project/pillow/#history) só oferecia 13.0.0 na série 13. Portanto ainda não há versão corrigida publicada para validar. A faixa atual permite 13.1.0.

- `pip-audit==2.10.1` sobre `backend/requirements.lock` sem ignorar CVEs encontrou somente esse aviso. Conferência independente das 81 versões fixadas pelos metadados do PyPI com o mesmo resultado. `npm audit --omit=dev --package-lock-only --ignore-scripts` no lock do frontend encontrou zero avisos.
- A divisão ou módulo de inteiros em ImageMath pode encerrar o processo. O teste `test_aplicacao_e_scripts_nao_usam_imagemath` passou em ambiente limpo com SQLite temporário. Nenhuma referência direta entre os 516 arquivos pesquisados além do próprio teste. Isso reduz a exposição conhecida, sem excluir chamadas indiretas por bibliotecas.
- **Proposta separada — Atualizar Pillow e retirar a exceção CVE-2026-137940.** Conferir a publicação e o aviso antes de 09/01/2027. Quando houver versão corrigida, confirmar suporte a Python 3.12 e disponibilidade no contêiner, elevar o mínimo, regenerar o lock com hashes e seguir o [procedimento do CI](operacao_pr29.md#exceção-temporária-do-pillow-1300). Retirar a exceção e repetir auditoria integral, testes de imagens, PDFs e CI. A condição atual expira no início de 09/01 UTC ou antes se mudar o pin. Sem correção nessa data, o CI poderá bloquear. Qualquer prorrogação depende de decisão explícita dos sócios.

## Rotação condicional sob responsabilidade de Lucas e Xará

Nenhuma rotação indicada pelos achados. Se uma fixture histórica tiver sido reutilizada fora de testes ou surgir prova de exposição, Lucas abre o incidente e identifica a credencial pelo [inventário](inventario-segredos.md). Xará restringe o acesso e revoga imediatamente a credencial comprometida em caso de abuso. Para substituição planejada, emitir a nova chave no provedor, atualizar os consumidores no Render e no CI aplicável, testar e invalidar a anterior. Para JWT, invalidar sessões e exigir novo login. Para chaves de cifragem, preservar backup recuperável, recifrar e conferir a recuperação antes de desativar a antiga. Revisar acessos e registrar horários, responsáveis e evidências sem valores. Nenhuma alteração de histórico está autorizada por esta auditoria.
