# Changelog, deploys e decisões operacionais

Registro operacional da AutoSolar IA (checklist item 140), criado em
2026-12-31 a partir da `main` em `c53f36d` (merge do PR #99);
atualizado em 2027-01-01 até a `main` em `5c78dcc` (merge do PR #109).

## Regra central: merge não é deploy

- Um merge na `main` prova que o código entrou no repositório. **Não prova
  que ele está em produção.**
- Neste arquivo, um deploy só é registrado com evidência verificável:
  data/hora, commit implantado e onde conferir (por exemplo, o registro do
  deploy no provedor de hospedagem e a verificação feita depois dele).
- Sem evidência, o campo de deploy fica **"não registrado"** — nunca
  preenchido por dedução a partir da data do merge.
- Decisão operacional (exceção temporária, troca de configuração, prazo de
  revisão) só entra com responsável e, quando tiver vencimento, a data de
  vencimento. Exceção sem prazo não é decisão registrada, é risco esquecido.

## Como o histórico abaixo foi montado

- Fonte: `git log` da `main` até `c53f36d`, commits de merge de pull
  request entre 2026-12-28 e 2026-12-31. Datas como constam no git (UTC).
- O resumo de cada linha é o título do PR no commit de merge, sem
  reinterpretação. Para o detalhe, abrir o PR ou o commit citado.
- Commits que não são merge de PR (correções diretas, merges de atualização
  de branch) não entram na tabela; eles fazem parte do PR que os trouxe.
- Este histórico começa em 2026-12-28 porque é o recorte recente conferido
  na criação do arquivo. Merges anteriores continuam no `git log` e podem
  ser acrescentados depois, com a mesma regra de evidência.

## Merges recentes (evidência: git log da main)

### 2027-01-01

| Merge | PR | Título do PR |
| --- | --- | --- |
| `5c78dcc` | #109 | feat(a11y): declaração de acessibilidade (item 223) |
| `48ea2da` | #108 | feat(docs): editor inline de documentos A4 com fonte única e autosave (item 258) |
| `72dd83a` | #107 | Item 186 · Plano de saída Render/Supabase |
| `e782340` | #105 | docs(operacao): procedimento de rollback (item 75) |
| `b99f0d2` | #104 | Item 19 · Teclado em diálogos: Enter seguro e foco |
| `e7e7b9c` | #97 | Proposta comercial da integradora em PDF com kit e premissas verificáveis |
| `09d5f0e` | #103 | CI · Filtros por caminho, cache e quatro partições verificadas do pytest |
| `b0f1d5d` | #94 | fix(landing): promessas dentro do escopo validado |
| `fbe429c` | #92 | feat(docs): padrão visual inspirado na ABNT para documentos gerados |
| `3b929be` | #102 | Complemento do #98 · Nome acessível da quantidade e auditoria de rastreamento |
| `bcd2d46` | #101 | fix(ux): erro com tentar novamente e sem detalhe interno no dashboard e projetos (item 61) |

### 2026-12-31

| Merge | PR | Título do PR |
| --- | --- | --- |
| `3c27b8a` | #96 | Perfil · Backup e Dados com exportação e restauração segura da conta (255) |
| `fa223be` | #100 | docs: changelog/deploy/decisões operacionais (140) e direito de imagem/LGPD (14) |
| `6b4bf45` | #95 | Redesenha a prancha viva da landing com módulos visíveis e unifilar responsivo (256) |
| `c53f36d` | #99 | fix(a11y): aria-hidden explícito em ícones Lucide decorativos (item 17) |
| `d870a3b` | #98 | fix(a11y): alt/aria pontual e auditoria de rastreamento e cookies (itens 8, 11, 17) |
| `d8ea4fd` | #91 | Prova a extração do projeto grátis e corrige a descrição do dossiê CPFL (244/249) |
| `7bd5665` | #93 | docs(design): paleta, proporção de uso e governança do UIKit |
| `713a0cb` | #86 | Trava vazamentos entre concessionárias no fluxo e no ZIP de estudo |
| `fe18366` | #90 | Sondas de operação — /live sem banco e prontidão separada no Render |
| `d9e656d` | #89 | feat(frontend): acessibilidade da jornada (teclado, foco, leitor de tela e axe) |
| `6fce0a8` | #87 | Central de ajuda no dashboard e na jornada do projeto |
| `b04228f` | #88 | Auditoria de segredos, exceções do Gitleaks e Pillow em 31/12/2026 |
| `e7362e8` | #85 | feat(frontend): padrão claro ao entrar, prancha sempre clara, captcha centralizado e scrollbar no tema |

### 2026-12-30

| Merge | PR | Título do PR |
| --- | --- | --- |
| `47c6cc0` | #77 | chore(deps): bump the frontend-minor-patch group in /frontend with 14 updates |
| `b39a444` | #83 | Guia o primeiro projeto do beta com boas-vindas e checklist do fluxo real |
| `04fcb61` | #84 | feat(frontend): robots, sitemap e metadados públicos honestos |
| `b2ea93b` | #80 | Admin do sócio, 2FA TOTP e trilha de auditoria administrativa (181, 229) |
| `1ef5816` | #81 | feat(frontend): modo escuro do sistema (jornada, admin, CRM e perfil) |
| `b5d472b` | #82 | Testa prancha nativa Energisa e motivos de fallback nas 64 distribuidoras |
| `bb22b11` | #79 | E-mails transacionais do beta com fila, confirmação e tentativas limitadas |
| `f368748` | #72 | CPFL · preencher Anexos E, F, G.1 e G.2 com dados salvos e comprovar o arquivo exportado |
| `9b76630` | #78 | feat(frontend): manifest, theme-color, skeleton no catálogo e buscas acessíveis |
| `e3a47c6` | #74 | feat(jornada): interface 237/251/252, cabeçalho recolhível e nomes legíveis |
| `c5d0d13` | #75 | Protege uploads por finalidade, limita o armazenamento e exige varredura no beta (#174) |
| `f2149a9` | #71 | Direitos LGPD no perfil — exportação, exclusão e retenção (65, 67, 68) |
| `602eebb` | #67 | Aceite versionado dos termos e do beta, privacidade e consentimentos (#238) |
| `7f66a43` | #73 | Landing: modo escuro com alternância, persistência e sem flash |
| `4b7274a` | #69 | Observabilidade, orçamento de IA e controle da geração de documentos (208, 76, 171) |
| `e1029c5` | #70 | Frontend leve: página 404 amigável, skip link focável e descrição honesta |
| `568f5c5` | #66 | Exigir modelo exato, limitar protocolo à Elektro e invalidar documentos desatualizados |
| `c3e46d7` | #68 | Prova de restauração de banco e storage, backup e resposta a incidentes (itens 56, 72, 192, 193 do checklist) |
| `21656b2` | #63 | fix: bugs do teste logado pós-publicação (layout, UC, autosave, ART, stepper, prévia, dossiê) |
| `87870c4` | #65 | Segurança e operação do beta · DDL, prontidão, CORS, CSRF e auditoria |
| `bfc28cf` | #64 | fix(landing): redirects permanentes das URLs legadas de privacidade e termos |
| `7e3cba5` | #47 | chore(deps): bump the actions-minor-patch group with 3 updates |

### 2026-12-29

| Merge | PR | Título do PR |
| --- | --- | --- |
| `35f6719` | #62 | Fechar o beta por convite, exigir captcha e limitar novas contas (244) |
| `96eb0af` | #61 | feat: livro de concessões por CNPJ, antifraude no CRM e /admin/concessoes (migration 012) |
| `4cbcb1f` | #59 | feat(admin): CRM interno de integradoras e primeiro projeto grátis por CNPJ |
| `7fcddc0` | #58 | Jornada única e diagramas com tela cheia e zoom por zona (232–235) |
| `ece974e` | #60 | feat: autosave, recuperação de rascunho e concorrência otimista (item 145) |

### 2026-12-28

| Merge | PR | Título do PR |
| --- | --- | --- |
| `428a9aa` | #57 | CPFL BT (GED 15303 v13.0 / GED 13 v46.0): modelos oficiais, Anexo H, unifilar mono e Serviço 60 |
| `3862a69` | #56 | Catálogo da Empresa com preços privados e kits sem projeto prévio |
| `03b73cd` | #54 | Neoenergia · perfis do grupo, conferência Elektro BT e dossiê |

## Deploys: o que o repositório prova (e o que não prova)

Deploy registrado com evidência do provedor:

- **2026-12-31 — deploy manual do commit `d9e656d`** (merge do PR #89,
  incluindo os merges até ele): deploy `dep-dcr7jrnb9u1s73ce5600` no
  Render, status live, site respondendo 200 após a publicação. Merges
  posteriores a `d9e656d` **não** estão implantados por esse deploy;
  cada leva nova exige deploy manual próprio e registro aqui.
- **Auto-deploy desligado (decisão de Lucas, 2026-12-31):** a conferência
  no Render mostrou o serviço principal com auto-deploy ligado por
  commit; Lucas decidiu desligar e a configuração foi verificada como
  `autoDeploy: no`. Merge na `main` não publica sozinho — publicação é
  ato manual, com backup/migrations quando aplicável e teste depois.

O que o repositório mostra, além disso:

- O PR #63 (merge `21656b2`, 2026-12-30) corrige "bugs do teste logado
  pós-publicação" e veio da branch `fix/bugs-teste-publicacao-2026-12-29`:
  houve uma publicação antes desse teste, mas o histórico não diz qual
  commit foi implantado nela. Não preencher esse vazio por dedução.
- O `render.yaml` na base deste arquivo declara o serviço web
  `autosolar-ia` (Docker, plano free) com `healthCheckPath: /health` e
  **não declara `autoDeploy`**. O modo de deploy vive na configuração do
  provedor: auto-deploy desligado e verificado em 2026-12-31 (acima);
  se o serviço for recriado a partir do `render.yaml`, conferir e
  desligar de novo antes do primeiro merge.
- O PR #90 (merge `fe18366`, 2026-12-31) criou as sondas `/live` e de
  prontidão e documentou a troca manual do health check no Render
  (commit `b9c0c68`). Enquanto o `render.yaml` seguir com `/health`, a
  troca não está refletida no repositório; registrá-la aqui exige a
  evidência da troca feita no provedor, não só o merge do PR.

Quando um deploy for feito, registrar na entrada correspondente (modelo
abaixo) e, se ele implantar vários merges de uma vez, dizer explicitamente
até qual commit ele foi. Deploy retroativo só entra com evidência da época
(registro do provedor, por exemplo), nunca de memória.

## Decisões operacionais registradas no histórico

Exemplos do padrão que este arquivo passa a exigir — decisão nomeada, com
prazo quando é exceção:

- PR #75 (merge `c5d0d13`, 2026-12-30): exceção temporária de varredura de
  uploads em produção **até 2027-01-31**, com alerta por arquivo (commit
  `429e9cd`), desligada por padrão e vencida volta a recusar upload sem
  provedor de varredura. Confirmar a flag em produção antes de anunciar
  upload/restauração; provedor definitivo antes do vencimento.
- PR #88 (merge `b04228f`, 2026-12-31): auditoria de segredos sem segredo
  real encontrado; Pillow 13.0.0 sem versão corrigida publicada na data,
  **reavaliar antes de 2027-01-09**. Prazo vencido sem reavaliação vira
  pendência aberta aqui.
- PR #90 (merge `fe18366`, 2026-12-31): health check do Render continua
  `/health` até troca manual decidida e registrada; a sonda nova não muda
  produção sozinha.

## Modelo de entrada futura

Copiar para cada merge relevante e completar o bloco de deploy **depois**
que ele acontecer. Entrada sem deploy fica com o campo como está.

```markdown
### AAAA-MM-DD — PR #NNN · título curto

- Merge: `abcdef0` na `main` em AAAA-MM-DD (UTC)
- O que muda para quem usa: uma ou duas frases, sem promessa nova
- Migração de banco/storage: nenhuma | número e o que faz
- Risco conhecido: o que pode quebrar e como perceber
- Deploy: não registrado
  <!-- ao implantar, substituir por:
  - Deploy: AAAA-MM-DD HH:MM (America/Sao_Paulo), commit `abcdef0`
    (ou "até o commit `abcdef0`", se implantar vários merges)
  - Evidência: registro do deploy no provedor (id/link) e verificação
    feita depois (página/rota conferida, teste logado, por quem)
  - Rollback: como voltar, se precisar
  -->
- Decisão operacional: nenhuma | decisão, responsável e prazo de revisão
```

## Regras de manutenção

1. Quem faz o merge acrescenta a entrada; quem faz o deploy completa o
   bloco de deploy na mesma entrada. São dois atos, dois registros.
2. Nunca editar uma entrada antiga para "corrigir" um deploy sem evidência
   nova; acrescentar a evidência e a data em que ela foi conferida.
3. Exceção temporária (segurança, limite, flag) entra com vencimento.
   Venceu e não foi reavaliada: registrar a pendência, não prorrogar em
   silêncio.
4. Este arquivo é interno e operacional. Ele não é changelog público nem
   promessa para cliente: texto para fora sai daqui só depois de revisão
   do que está de fato implantado e validado.
