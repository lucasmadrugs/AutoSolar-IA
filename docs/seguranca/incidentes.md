# Incidentes e publicação do beta

## Primeiros minutos

Quem detectar abre um registro privado com ID, hora UTC e local, sintomas, escopo provável e evidências mínimas. Acionar Lucas e Xará imediatamente por canal interno confirmado, fora do sistema afetado. Se houver suspeita de conta comprometida, confirmar por segunda via. Xará coordena contenção e recuperação. Lucas decide publicação, rollback, porta-voz e contato jurídico. Nomear substituto e registrar a passagem se alguém estiver indisponível.

1. Pausar publicação, migrations, jobs e escritas que agravem o incidente. Preservar evidências antes de alterar o estado, sem retardar a contenção. Nunca colar tokens, URLs privadas, CNPJ, PDFs, dumps ou dados de outra empresa em tickets ou mensagens.
2. Conferir separadamente `/live` (processo), `/ready` e `/health` (dependências e schema). Não deduzir disponibilidade do storage ou isolamento a partir de um único probe. Registrar códigos, horários, versão, última mudança, ID de correlação e decisão. Checagens reais são do operador.
3. Se dados pessoais puderem estar envolvidos, ativar imediatamente o relógio abaixo, inclusive em perda de integridade ou disponibilidade. Não esperar o fim da investigação.
4. Lucas avisa os integradores afetados individualmente pelo canal pactuado quando houver impacto, mudança de conduta ou risco. Dar horário da próxima atualização e cumpri-lo mesmo sem diagnóstico completo. Manter registro do envio. Não divulgar destinatários entre si.

## Sondas e troca manual no Render

| GET | O que mede | Resultado |
|---|---|---|
| `/live` | O processo atende HTTP sem abrir sessão ou conexão de banco. | 200 com `{"status":"ok"}` |
| `/ready` | A operação verifica conexão com o banco e estrutura exigida pelo backend. | 200 com `{"status":"ok"}` ou 503 com `{"status":"unavailable"}` |
| `/health` | Mantém a mesma verificação de prontidão de `/ready` para os consumidores atuais. | Mesmos códigos e corpos de `/ready` |

As rotas dispensam credenciais, não gravam dados e não detalham o erro. O Next encaminha as três rotas ao FastAPI sem o prefixo `/api`. O pré-voo do PostgreSQL no início do processo continua necessário. Se o serviço nem iniciar, a sonda HTTP também não responderá.

**Lucas ou Xará, após autorização**. Confirme primeiro HTTP 200 em `/live` e `/ready` na versão publicada. No [Render Dashboard](https://dashboard.render.com), abra o Web Service `autosolar-ia` → **Settings → Health Checks → Edit**. Anote o caminho anterior, informe `/live` em **Health Check Path** e clique em **Save Changes**. Para desfazer, restaure o caminho anotado. O Blueprint `render.yaml` declara `/health`. Se o serviço estiver vinculado ao Blueprint, alinhe a configuração antes da próxima sincronização para evitar que ela desfaça a escolha.

O [Render usa a sonda também para liberar tráfego em deploys](https://render.com/docs/health-checks). Com `/live`, uma instância pode receber tráfego mesmo com o banco indisponível. Confira `/ready` separadamente após cada publicação e durante incidentes. Se retornar 503, registre o horário e o ID de correlação, suspenda a liberação operacional e investigue banco e migrations. Não conclua que o sistema está pronto apenas pelo painel verde.

## Decisões por cenário

Em todos os casos, aplicar a triagem LGPD, anotar responsável e hora de cada ação e só anunciar recuperação depois da validação.

| Incidente e detecção | Contenção imediata | Rollback ou recuperação e prova | Aviso a Lucas | Aviso aos integradores afetados |
|---|---|---|---|---|
| Deploy quebrado. Falhas de boot, 5xx ou fluxo logado falha após troca de versão | Suspender publicação, preservar logs sanitizados e retirar versão defeituosa do tráfego | Voltar ao artefato anterior somente se compatível com o schema. Caso contrário isolar e corrigir em staging. Validar probes, login e leitura de projeto | SHA, início, escopo, compatibilidade e opção de recuo | Informar funções afetadas, orientar a preservar rascunhos e evitar reenvios. Após retorno, pedir recarga das abas |
| Migration errada. DDL fora de ordem, erro SQL, schema 011–013 degradado ou contagens divergentes | Suspender toda escrita e DDL. Identificar alvo, executor, transação, versão e backup prévio. Preservar estado atual | Reverter transação aberta se seguro. Se confirmada, ensaiar correção versionada ou restaurar o par anterior em destino isolado. Conferir diferenças, RLS, concessões e perda potencial antes de trocar | Alvo nomeado, janela de risco, alterações, último ponto íntegro e aprovação necessária | Pedir pausa de edição, indicar intervalo a conferir e combinar reconciliação sem prometer preservação ainda desconhecida |
| Login 403 após CORS/CSRF. Preflight, Origin ou cookies rejeitados | Isolar alteração, comparar origem HTTPS exata, proxy, domínio e cookies com [roteiro de operação](operacao_pr29.md). Não liberar curingas nem desligar CSRF | Repor última configuração aprovada ou versão compatível. Validar navegador permitido, origem estranha recusada e escrita autenticada | Origem pública afetada, status, mudança e resultado dos dois controles, sem cookies | Orientar uso do endereço oficial e novo login após correção. Nunca solicitar senha ou captura de token |
| Banco fora. Timeout, pool saturado, live responde e readiness falha | Limitar retentativas, suspender filas e gravações. Verificar status do provedor, conectividade e capacidade | Recuperar conectividade ou pool. Só restaurar se houver perda confirmada, com [ensaio conjunto](backup-restauracao.md). Conferir eventos pendentes e operações idempotentes antes de retomar | Início, disponibilidade, último ponto recuperável e risco de perda | Avisar indisponibilidade de consulta/salvamento, preservar edição local, conferir último salvamento antes de repetir |
| Storage fora. Upload, download ou leitura de anexo falha mesmo com readiness verde | Parar uploads, exclusões, expurgos e gerações dependentes. Manter bucket privado e preservar referências | Restabelecer endpoint e permissões mínimas. Em perda, reconciliar com o banco do mesmo lote. Exigir hashes, zero órfãos não explicados, leitura autorizada e recusa entre empresas | Operações afetadas, provedor e totais divergentes | Pedir que aguardem antes de reenviar arquivos. Não pedir documentos por canais improvisados |
| Segredo vazado. Alerta de scanner, exposição em log ou uso anômalo | Restringir acesso, preservar trilha, interromper uso indevido e acionar os responsáveis pelo [inventário](inventario-segredos.md) | Lucas/Xará coordenam revogação, rotação e invalidação de sessões conforme o segredo. Preservar versões necessárias para recuperação. Testar consumidores, recusa da credencial antiga e leitura de dados | Nome do segredo, período e alcance provável, nunca o valor. Acionar jurídico se afetar dados | Se necessário, orientar encerramento de sessões, novo acesso e atenção a fraude. Não compartilhar detalhes exploráveis |
| Dado de cliente exposto. Relato de acesso cruzado, link público ou acesso indevido | Bloquear rota/link ou tenant afetado, preservar logs e escopo sem replicar o dado. Acionar controlador e jurídico | Corrigir autorização, revogar acessos, restringir cópias e testar duas empresas, inclusive ID direto. Restaurar integridade se houve alteração. Restauração não desfaz divulgação | Hora do conhecimento, categorias, quantidade estimada, riscos, contenção e decisão de comunicar | Contato individual seguro, com fatos, riscos, medidas e canal de apoio. Coordenar aviso formal ao titular com o controlador |

## Relógio de privacidade

Orientação operacional sujeita à validação do advogado. Referências oficiais — [LGPD, art. 48](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm), [Resolução CD/ANPD 15/2024](https://www.in.gov.br/en/web/dou/-/resolucao-cd/anpd-n-15-de-24-de-abril-de-2024-556243024) e [procedimento da ANPD](https://www.gov.br/anpd/pt-br/canais_atendimento/agente-de-tratamento/comunicado-de-incidente-de-seguranca-cis).

- **Imediato.** Registrar separadamente detecção, conhecimento de que o incidente afetou dados pessoais pelo controlador (T0), notificações e fusos. Identificar por tratamento se a empresa atua como controladora ou operadora. Como operadora, avisar o controlador sem demora injustificada, cumprir contratos e fornecer informações para a avaliação. Confirmar recebimento.
- **Decisão do controlador.** Lucas aciona encarregado e advogado para avaliar risco ou dano relevante, inclusive impacto em direitos, dados sensíveis, financeiros, autenticação, pessoas vulneráveis, sigilo e escala. Registrar avaliação, justificativa, responsável e prazo mesmo se não comunicar. Validar papéis, norma específica, calendário, exceções e eventual regime diferenciado com advogado. Não presumir prazo em dobro.
- **Regra geral de três dias úteis a partir de T0.** Se puder acarretar risco ou dano relevante, o controlador comunica à ANPD pelo canal oficial vigente e aos titulares afetados dentro desse prazo, ressalvada legislação específica. Preparar comunicação direta, individual e clara aos titulares. Validar com advogado meios alternativos se inviável, informações obrigatórias e representação. Não confiar que o aviso de indisponibilidade ao integrador cumpra essa obrigação.
- **Informação incompleta.** Protocolar a comunicação preliminar à ANPD em tempo hábil, justificar lacunas e complementar no mesmo processo em até **20 dias úteis a partir da comunicação**. Registrar razões de atraso se houver. Guardar protocolos e comprovantes em área restrita. Reavaliar risco a cada descoberta e manter o registro dos incidentes, inclusive não comunicados, por pelo menos cinco anos da data do registro, observando obrigações específicas.
- **Conteúdo a revisar.** Natureza, datas, categorias de dados e titulares, volume estimado, consequências, medidas técnicas pertinentes sem expor segredos, contenção, ações recomendadas, contato do controlador/encarregado, incertezas e próxima atualização. Advogado valida redação, alcance, prazos e necessidade de outras autoridades.

## Mensagens e evidências

**Lucas, canal privado** — “Incidente [ID] detectado em [hora/fuso]. Afeta [função e alcance]. Contivemos [ação]. Dados pessoais [avaliação e T0]. Precisamos decidir [opção e impacto] até [hora]. Responsável [nome]. Próxima atualização [hora].”

**Integrador, individual** — “Desde [hora/fuso], [função] apresenta [impacto confirmado]. Pedimos [conduta segura]. Estamos [medida]. Voltaremos até [hora/fuso] por [canal]. Para ajuda, use [contato confirmado].” No encerramento, informar resultado validado, pendências e como conferir dados. Comunicações legais seguem revisão própria.

**Registro privado de mudança ou incidente** — manter linha do tempo e decisões em ticket restrito, logs mínimos e evidências com hashes em cofre de acesso auditado, segredos em cofre separado. Registrar também comunicações, recibos, decisão LGPD e horário de retorno. Lucas fecha após validação, reconciliação de pendências e revisão de causa com responsáveis e prazos. No PR registrar apenas status sem dados pessoais.

## Publicação manual

| Ordem | Evidência no ticket privado da mudança |
|---|---|
| 1. Lucas autoriza a janela. Xará confirma alvo, congela escritas, faz backup fresco conjunto e ensaia a restauração | ID, horário UTC, hash independente, cópia externa e RESTORE_OK. Ausência de prova bloqueia o próximo passo |
| 2. Conferir schema atual e aplicar manualmente somente migrations pendentes autorizadas | Número, checksum, alvo confirmado, operador e resultado. Não repetir 009–013 por histórico presumido. Manter guarda do #65 e recusar substituições PG* |
| 3. Deploy manual do SHA aprovado, após confirmar compatibilidade, versão de recuo e configuração | SHA anterior/novo, aprovação, horários e probes. Merge não publica |
| 4. Recarregar abas, testar logado com perfis autorizados, validar isolamento, salvar e reler projeto de teste e anexo privado | Resultados sem conteúdo do cliente. Liberar escritas gradualmente, observar erros e registrar encerramento. Se falhar, voltar ao cenário correspondente |
