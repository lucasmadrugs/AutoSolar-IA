# Inventário de segredos do AutoSolar IA

Revisão de código e histórico em 30/12/2026, base `35f6719`. Os locais e acessos abaixo são os previstos no código. Não foram consultados o Render, o Supabase ou os painéis dos provedores. Presença efetiva, pessoas com acesso e datas de rotação precisam ser confirmadas pelos responsáveis. Acesso operacional restrito aos administradores autorizados do ambiente. A decisão e a execução de qualquer rotação cabem ao Lucas e ao Xará.

| Nome | Local previsto | Quem usa | Última rotação | Risco se exposto |
|---|---|---|---|---|
| `DATABASE_URL` | Variável privada do Render e ambiente local isolado | API, operador de migrações | Desconhecida | Crítico. Acesso direto a dados e possível DDL |
| `SUPABASE_SERVICE_ROLE_KEY` | Render, ferramenta manual de sincronização | API de storage e operador da biblioteca | Desconhecida | Crítico. Acesso privilegiado ao storage e ao projeto Supabase |
| `LGPD_ENCRYPTION_KEY` | Render, cofre operacional e restauração | Backend, manutenção autorizada | Desconhecida | Crítico. Dados pessoais, índices de busca, vínculo de convites e restauração |
| `JWT_SECRET_KEY` | Render. Só em desenvolvimento SQLite pode ser gerada em `backend/.env.jwt` | Backend de sessões, URLs assinadas e identificadores de segurança | Desconhecida | Crítico. Falsificação de tokens e invalidação de sessões. Localmente pode proteger dados em disco |
| `ENTITLEMENT_HMAC_KEY` | Ambiente privado do serviço, independente da LGPD | Backend de concessões | Desconhecida | Crítico. Vínculos de identidade e sinais antifraude |
| `ENTITLEMENT_HMAC_LEGACY_KEYS` | Mesmo serviço, durante rotação planejada | Backend de concessões | Desconhecida | Crítico. Continuidade dos direitos vinculados às versões anteriores |
| `AUTH_CAPTCHA_SECRET` | Ambiente do backend e provedor de captcha | API de autenticação e espera | Desconhecida | Alto. Integração antiabuso |
| `RESEND_API_KEY` | Ambiente do backend e Resend, se habilitado | Recuperação de senha | Desconhecida | Alto. Envio indevido de e-mail |
| `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | Ambiente privado, somente no storage S3 ou R2 | Backend de storage | Desconhecida | Alto. Acesso a arquivos privados. O ID sozinho identifica a chave |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` | Ambiente de credenciais AWS, se configurado | SDK de storage | Desconhecida | Alto. Acesso no escopo do papel AWS |
| `SUPABASE_JWT_SECRET` | Campo legado de configuração | Sem uso na autenticação atual | Desconhecida | Crítico se a chave ainda estiver ativa no provedor |
| `OPENAI_API_KEY`, `GEMINI_API_KEY` | Campos opcionais do backend | Sem consumidor ativo identificado nesta revisão | Desconhecida | Alto. Uso indevido de cota e custos |
| Cookies de acesso e refresh, tokens de recuperação, links assinados e convites | Navegador, destinatário e backend conforme o fluxo | Apenas titular e serviço emissor. O admin vê o convite na emissão | Por emissão, expiração ou revogação | Alto. Acesso temporário ou uso indevido de convite |
| `GITHUB_TOKEN` | Runner temporário do GitHub Actions | Checkout da CI, leitura do conteúdo | Por execução | Leitura do repositório no escopo concedido |

`AUTH_CAPTCHA_SITE_KEY`, `ENTITLEMENT_HMAC_KEY_VERSION`, origens CORS e URL do projeto Supabase são parâmetros de configuração. Não substituem segredos. O prefixo `NEXT_PUBLIC_` publica valores no navegador.

## Pontos para a operação

- O entrypoint retira várias credenciais do ambiente antes de iniciar o Next.js. Na revisão, as duas variáveis HMAC não estavam nessa remoção. Se definidas no serviço conjunto, o processo servidor do Next também as herda. Não há evidência de envio ao navegador. A restrição dessa herança ficou para revisão separada do operador.
- Manter valores fora de arquivos versionados, registros, relatórios, argumentos de linha de comando e previews. Registrar em cofre o responsável, a versão, a data e o resultado da validação. Não registrar o valor em tickets.
- Antes de uma rotação, mapear consumidores e restauração. A troca direta de LGPD pode tornar dados ilegíveis. Preservar as versões necessárias de HMAC para consultar direitos antigos. Planejar a invalidação de sessões e links na troca da chave JWT. Validar primeiro em ambiente isolado. Esta auditoria não realizou rotação.

## Auditoria de Git em modo de leitura

Gitleaks 8.24.2 com binário verificado pelo SHA-256 da CI. Todas as referências locais após buscar branches e tags, com 300 commits alcançáveis no momento da cópia. A execução com as exceções do projeto não produziu alertas. A segunda execução em espelho bare isolado, sem essas exceções e sem aceitar comentários de dispensa, encontrou 19 ocorrências da regra `generic-api-key`. As 19 correspondem a impressões digitais já registradas em `.gitleaksignore`. Não se alteraram as exceções.

| Contexto | Commit | Arquivo e linhas |
|---|---|---|
| Dados de teste | `1a4bf9bff` | `backend/tests/test_p12_sessions_and_tokens.py` linhas 232 |
| Dados de teste | `21941f49c` | `backend/tests/test_bom.py` linhas 28 |
| Identificador de anexo CPFL | `2b6ccae39` | `frontend/src/lib/api.ts` linhas 778, 780 |
| Chave de CI histórica | `2ec980f29` | `.github/workflows/ci.yml` linhas 61 |
| Dados de teste | `715df5586` | `backend/tests/test_energisa_v9.py` linhas 77 |
| Dados de teste | `795b65851` | `backend/tests/test_neoenergia_modularity_hardening.py` linhas 222 |
| Dados de teste | `98dfc8a36` | `backend/tests/test_p12_sessions_and_tokens.py` linhas 137, 157, 165, 166 |
| Identificador de carimbo | `9968ae933` | `docs/auditoria_unifilar/padroes/cpfl_ged15303.json` linhas 218 |
| Identificador de carimbo | `9968ae933` | `docs/auditoria_unifilar/padroes/energisa_ndu013.json` linhas 238 |
| Identificador de carimbo | `9968ae933` | `docs/auditoria_unifilar/padroes/neoenergia_disnor031.json` linhas 183 |
| Dados de teste | `a03daa167` | `backend/tests/test_normas_arquivos.py` linhas 18 |
| Dados de teste | `b7a667f82` | `backend/tests/test_p03_upload_xss_security.py` linhas 372 |
| Dados de teste | `de396ffae` | `backend/tests/test_p11_sync_and_quotas.py` linhas 37 |
| Dados de teste | `de693bfb7` | `backend/tests/test_location.py` linhas 52 |
| Dados de teste | `f5584f3f3` | `backend/tests/test_postgres_rls.py` linhas 33 |

A análise identificou 13 ocorrências em testes, uma em configuração histórica de CI, três em identificadores de carimbo e duas em identificadores de anexos. Não foi confirmada credencial de produção. A varredura não prova ausência de segredos em formatos desconhecidos, objetos inacessíveis, serviços externos ou logs. Nenhum valor foi testado contra provedores.
