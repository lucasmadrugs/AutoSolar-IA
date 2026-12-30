# Operação do beta — observabilidade, orçamento e geração

## Acompanhar uma falha

Pedir ao integrador apenas o horário e o valor de `X-Correlation-ID` da resposta. A API cria um UUID por requisição, inclusive em 403, 404 e 500. Nunca solicitar a URL completa, o arquivo, os cookies ou a chave de idempotência. Procurar esse UUID no fluxo de logs JSON do backend. Não há endpoint público de métricas.

| Evento | Uso |
|---|---|
| `http` | Modelo da rota ou `unmatched`, status, duração em ms e contador de erros HTTP da rota quando há erro |
| `generation` | Tipo interno do gerador, estado e contador. `duplicate` e `rejected` não representam novos documentos |
| `operations_alert` | Ponto único de integração. Filtrar por `reason` e agrupar pelo ID de correlação para evitar alertas repetidos |
| `diagnostic` | Nível e componente dos loggers filtrados em produção, sem texto livre da requisição |

Os contadores reiniciam com cada processo. Para somar entre réplicas, contar eventos por janela, sem somar valores acumulados. O controle financeiro e os recibos ficam em `tenant_usage_events`, com isolamento por empresa. Em produção a API suprime o access log bruto do Uvicorn. Logs do proxy e do provedor exigem conferência própria pelo operador.

**Lucas** escolhe canal e responsáveis. **Xará** configura filtro no coletor aprovado e testa em ambiente isolado. Validar recebimento de `http_5xx`, `generation_timeout`, `ai_budget_last_reservation`, `ai_budget_exceeded` e `ai_budget_unconfigured`. Anotar ID, hora e recibo no registro privado. Sem canal configurado, o alerta existe apenas no log. Para falhas recorrentes, seguir o [runbook](incidentes.md).

## Orçamento de IA

O beta mantém `INVOICE_OCR_ENABLED=false`. A leitura nativa de PDF e a digitação manual não consomem chamadas. O OCR local, quando autorizado, reserva uma unidade por página antes dos motores locais. Não há adaptador de IA paga ativo. Alterar os tetos não ativa OCR, OpenAI ou Gemini.

| Variáveis do backend | Padrão | Unidade |
|---|---:|---|
| `AI_USER_DAILY_CALLS`, `AI_TENANT_DAILY_CALLS` | 60 cada | Páginas de OCR e tentativas de IA paga no dia UTC |
| `AI_USER_MONTHLY_CALLS`, `AI_TENANT_MONTHLY_CALLS` | 1800 cada | Mesmas unidades no mês UTC |
| `AI_USER_DAILY_CENTS`, `AI_TENANT_DAILY_CENTS` | 0 cada | Centavos reservados no dia UTC |
| `AI_USER_MONTHLY_CENTS`, `AI_TENANT_MONTHLY_CENTS` | 0 cada | Centavos reservados no mês UTC |
| `AI_CALL_MAX_CENTS` | 0 | Pior custo admitido de uma chamada externa, em centavos da mesma moeda dos tetos |

Os limites técnicos de chamadas usam a referência de 60 páginas/dia já existente e 30 vezes esse valor no mês. São configuráveis e cumulativos com a quota anterior. O primeiro limite atingido bloqueia. As janelas começam à meia-noite UTC e no primeiro dia do mês. Manter relógios sincronizados e configuração igual em todas as réplicas. O script manual de retenção preserva o mês corrente inclusive no dia 31.

- Antes de qualquer integração paga, Lucas precisa definir a moeda, os quatro tetos e o pior custo por chamada. Com qualquer valor financeiro zero, `call_paid_ai` recusa com 503 e `ai_budget_unconfigured`. Atingir o teto gera 429 e `ai_budget_exceeded` com escopo e período. O OCR informa também `X-Invoice-Error`.
- Cada futura tentativa deve passar por `call_paid_ai`, com um único envio síncrono sem retry interno. O adaptador terá de limitar modelo, entrada e saída para garantir o custo máximo, incluindo conversão cambial quando aplicável. Sem essa garantia, não habilitar. A reserva é conservadora e não mede a fatura do fornecedor.
- A reserva é serializada por empresa e confirmada antes da chamada. Uma resposta perdida pode ter custo. Por isso, falhas e tentativas estornadas da quota de OCR continuam contando no teto técnico. Investigar alertas antes de ampliar limites. Não apagar registros para liberar consumo.

## Geração e retry

Cobertura das rotas de projeto de documento individual, dossiê ZIP e PDF unificado, CAD PDF/DXF/SVG e proposta PDF (GET/POST). A prévia, os endpoints da jornada e a biblioteca de modelos seguem seus fluxos próprios. Não há alteração de interface.

Enviar `X-Idempotency-Key` com identificador opaco de 1 a 128 caracteres, preferencialmente UUID novo por intenção de geração. Reutilizar a mesma chave e os mesmos parâmetros nas repetições. Escopo por empresa, usuário, projeto e gerador. O recibo registra apenas hashes da identidade e dos parâmetros na operação, sem chave em claro ou bytes. Sem chave, o controle automático protege chamadas concorrentes idênticas na mesma versão. Downloads posteriores continuam permitidos para clientes antigos.

| Resposta | Conduta |
|---|---|
| 200, `X-Generation-State: completed` | Usar o arquivo recebido |
| 409, `generation_pending` | Aguardar `Retry-After`. Não criar nova chave durante o processamento |
| 409, `generation_completed` | Chave já confirmada nas últimas 24 horas. Não repetir automaticamente. Não há cache dos bytes. Se o download se perdeu, uma nova geração intencional exige outra chave e passa novamente pelas verificações |
| 409, `generation_key_conflict` | A chave aponta para um pedido pendente ou confirmado com parâmetros diferentes. Conferir o pedido |
| 504, `generation_timeout`, ou 503, `generation_busy` | Aguardar capacidade e tentar com a mesma chave. Se persistir, informar o ID de correlação |
| Demais falhas | Preservar o motivo de autorização, validação, cota ou alteração de projeto. Corrigir antes de repetir |

`GENERATION_TIMEOUT_SECONDS` vale 120 por padrão (maior que zero, máximo 3600). O prazo cobre a execução após a reserva. O trabalho tem sessão própria. No timeout, a API invalida a tentativa. A thread não é encerrada à força e ocupa uma das quatro vagas por processo até sair. A confirmação condicional na mesma transação do livro de extrações ou da proposta impede que um resultado atrasado seja publicado. Uma confirmação já durável prevalece se ocorrer falha posterior. Após queda do processo, a próxima tentativa pode substituir uma reserva vencida. Permanecem as verificações de direito, versão e quota por tentativa. Acompanhar saturação e revisar o tempo limite do proxy antes da publicação.
