# E-mails transacionais do AutoSolar IA

## Inventário

| Evento | Antes da 015 | Com a fila habilitada |
| --- | --- | --- |
| Emissão de convite beta | Operador recebia o código para compartilhar manualmente | Mantém a entrega manual e informa `email_status`. O e-mail leva a `/cadastro#convite=…` e mostra a validade real do convite, por padrão 14 dias. |
| Recuperação de senha | Uma tentativa com Resend via BackgroundTasks, sem registro durável | Link em `/redefinir-senha#token=…`, uso único, validade de 30 minutos. Só para conta e empresa ativas. |
| Cadastro | Sem envio, apesar da mensagem no modo uniforme | Confirmação da criação da conta após o commit. Não verifica a titularidade da caixa postal. |
| Exclusão | Sem envio | Confirmação após encerramento, com ressalva sobre dados compartilhados e retenção. |

São quatro modelos fixos em português, com texto simples e HTML. Não há disparos para lista de espera, importação de contatos, campanhas ou ofertas. A preferência de marketing não participa do fluxo. Os links usam fragmentos lidos pelas páginas já existentes e trazem a expiração em UTC. O servidor continua verificando validade, uso e revogação.

## Decisões antes da ativação

Lucas precisa confirmar o provedor, o remetente, o domínio de envio e a origem HTTPS da aplicação. Resend é o adaptador já usado na recuperação. Validar autenticação do domínio (SPF, DKIM e DMARC) e desativar rastreamento e reescrita de links no provedor. Revisar com o responsável por privacidade a retenção do provedor, dos metadados locais e das cópias de segurança, além do uso temporário do endereço após a exclusão. Nenhum prazo jurídico é definido aqui.

| TRANSACTIONAL_EMAIL_PROVIDER | Comportamento |
| --- | --- |
| `disabled` | Desliga todos os envios. |
| `recovery_only` (padrão) | Conserva a configuração anterior de recuperação com `RESEND_API_KEY`, `PASSWORD_RESET_FROM` e `PUBLIC_WEB_URL`. A entrega passa a exigir a fila e o worker. |
| `resend` | Exige `RESEND_API_KEY` e `TRANSACTIONAL_EMAIL_FROM` para os novos eventos. A recuperação usa `PASSWORD_RESET_FROM` se definido, senão o remetente comum. Links exigem `PUBLIC_WEB_URL` sem caminho, credenciais, consulta ou fragmento. |

Sem configuração válida para o evento, convite, cadastro e exclusão continuam com registro `disabled/not_configured` sem conteúdo. Sem a tabela, esses eventos continuam sem registro e há aviso `transactional_email.queue_unavailable`. Nos dois casos de indisponibilidade, a recuperação retorna 503 uniforme antes de consultar a conta ou gerar token. O 202 indica recebimento do pedido, sem revelar se a conta existe. Não há envio síncrono alternativo.

## Operação manual

1. Conferir a base, backup, permissões e migrations anteriores. A 015 é exclusivamente manual. Para PostgreSQL, usar `backend/migrations/sql/015_transactional_emails.sql` com a função de serviço proprietária da tabela. RLS e revogações impedem acesso do papel da integradora. A alternativa local fica em `backend/migrations/sql/sqlite/015_transactional_emails.sql`. Não há DDL na inicialização.
2. Preparar o consumidor antes de trocar a API. Ambos precisam do mesmo banco explícito (`DATABASE_URL`), chaves da aplicação incluindo `LGPD_ENCRYPTION_KEY`, origem, remetentes e configuração do provedor. Sem o consumidor, pedidos aceitos ficarão pendentes até expirar.
3. Após autorização operacional, agendar lotes frequentes, por exemplo a cada minuto. Na raiz, o comando **com envio real** é `PYTHONPATH=backend python -m app.services.email_worker --deliver --limit 25`. O limite por lote vai de 1 a 100. Não executar esse comando para testar. Com `APP_ENV=test` o CLI recusa entrega e os testes usam apenas `httpx.MockTransport`.
4. Monitorar o código de saída, a idade da fila e os motivos de falha. Para suspender envios, interromper consumidores e configurar `disabled` em API e worker. Retomar o processamento ainda desabilitado para limpar pendências. Uma requisição HTTP já iniciada pode terminar. Registros finais não são reativados ao religar.

Consulta agregada para a equipe de operação, sem destinatários ou material cifrado. Os horários são segundos Unix.

```sql
SELECT kind, state, reason, count(*) AS total, min(created_at) AS mais_antigo
FROM transactional_emails
GROUP BY kind, state, reason
ORDER BY kind, state, reason;
```

## Estados, repetição e minimização

- O evento entra em `pending` na transação do negócio. Cada pedido de recuperação elegível substitui o anterior fora da janela de 60 segundos. Nessa janela, o mesmo destinatário com convite válido ou recuperação vigente pendente ou enviada não recebe nova mensagem do mesmo tipo. Os limites de abuso existentes continuam valendo. Emissão manual de outro convite ainda pode gerar outro código.
- A reserva atômica dura 90 segundos. Uma reserva abandonada consome uma tentativa. O worker tenta no máximo três vezes, com intervalos de 60 e 300 segundos após falhas transitórias. Usa a mesma chave de idempotência do evento no Resend. Em caso de timeout, a deduplicação remota depende do provedor.
- `sent` significa que o provedor respondeu com sucesso e identificador válido. A entrega na caixa postal não é comprovada. Falhas de rede, HTTP 408, 429 ou 5xx geram `provider_unavailable`. Sucesso sem identificador gera `invalid_response`. Rejeição permanente gera `provider_rejected`. O estado final de erro é `failed`.
- Antes do envio, o worker confere destinatário, vínculo, código, validade e configuração. Pendências substituídas, inválidas ou expiradas terminam sem nova tentativa. A exclusão cancela os avisos anteriores da conta e os convites associados ainda na fila.
- A tabela conserva tipo, identificadores internos, chave de evento, horários, estado, motivo e tentativas. Nenhum corpo, link completo ou resposta do provedor é gravado. O material temporário usa Fernet, incluindo o código quando necessário. O endereço é relido da conta ou convite e conferido por índice protegido. Só a confirmação de exclusão precisa guardar temporariamente o endereço cifrado, pois a conta é anonimizada na mesma transação.
- A janela operacional para tentar o envio é de até 30 minutos, limitada também pela expiração do link. O material cifrado é limpo ao finalizar ou na primeira varredura após expirar. Se o worker parar, a limpeza aguarda a retomada. A validade de um convite já enviado independe dessa janela.
