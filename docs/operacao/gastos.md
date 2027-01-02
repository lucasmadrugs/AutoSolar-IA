# Gastos de infraestrutura · item 268

**Desligado por padrão.** Destino de notificação pendente de definição pelo Lucas.
O verificador emite eventos JSON na saída padrão quando executado. Não há envio
externo, agendamento ativo, consulta de conta, nem alteração de plano ou serviço.

## Preparação

1. No painel de faturamento de cada fornecedor, confira a conta, a moeda, o ciclo
   em curso e a data da última atualização. Use o gasto acumulado do ciclo até
   hoje, em centavos inteiros. Para moedas sem duas casas decimais, não use este
   verificador. Sem valor confirmado, trate a leitura como ausente.
2. Defina com o responsável financeiro o aviso antecipado e/ou teto de cada
   categoria. Não há tarifa, franquia ou percentual presumido.
3. Forneça ao processo a variável de ambiente opcional `INFRA_BUDGET_JSON`.
   Ausente ou vazia desliga tudo. Omita uma categoria para desligá-la.
   A ferramenta não lê arquivos .env. Use uma variável do processo de operação,
   sem credenciais de banco ou do provedor.

| Chave | Origem da leitura |
| --- | --- |
| `supabase` | Total acumulado da organização Supabase no ciclo |
| `render` | Total acumulado do espaço de trabalho Render no ciclo |
| `storage` | Custo de armazenamento discriminado na cobrança do fornecedor usado |
| `egress` | Custo de transferência de saída discriminado na cobrança |

Cada limite é independente. Storage e egress podem já integrar os totais de
Supabase ou Render. Nunca some as quatro leituras. Não converta bytes em dinheiro
por conta própria. Se a cobrança não detalhar um componente, deixe sua categoria
desligada até ter uma fonte confiável. As cotas por integradora e o orçamento
de IA da aplicação continuam separados.

## Execução

Na raiz do repositório, com Python 3.12 e as dependências do backend, execute
após atualizar as leituras ou antes de uma tarefa opcional de custo elevado.

```sh
backend/.venv/bin/python -I backend/scripts/check_infra_budget.py < leituras.json
```

O formato abaixo é um molde. Substitua os marcadores antes de usar, mantenha
os arquivos locais fora do Git e repita o par para cada chave habilitada.

**Variável INFRA_BUDGET_JSON**

```text
{"supabase":{"currency":"<MOEDA>","alert":<AVISO_CENTAVOS>,"cap":<TETO_CENTAVOS>}}
```

**Entrada leituras.json**

```text
{"supabase":{"currency":"<MOEDA>","spent":<GASTO_CENTAVOS>,"date":"<AAAA-MM-DD>"}}
```

Use o mesmo código de moeda de três letras maiúsculas nos dois lados.
A data é a da leitura em UTC e deve ser a de hoje. Não renove a data de
uma leitura antiga. Na virada de ciclo, obtenha os novos acumulados diretamente
do provedor. A ferramenta não armazena histórico nem confirma a origem dos dados.

Os números devem ser inteiros não negativos. Pelo menos um de `alert` ou `cap`
é obrigatório por categoria ativa. Se ambos forem definidos, o aviso deve ser
menor que o teto. Zero é um limite ativo e dispara inclusive com gasto zero.

## Como agir

| Saída | Evento ou motivo | Ação |
| --- | --- | --- |
| 0 | `infra_budget_disabled` | Sem verificação. Confira a variável se esperava monitoramento. |
| 0 | `infra_budget_ok` | Leituras abaixo dos limites configurados. |
| 0 | `infra_<categoria>_alert` | Aviso atingido. Revise a tendência antes de ampliar o uso. |
| 2 | `infra_<categoria>_cap` | Teto atingido. Interrompa a tarefa dependente e revise a cobrança. |
| 3 | `infra_*_invalid` | Pare e corrija a configuração ou leitura. Não presuma gasto zero. |

Motivos são publicados como `operations_alert`, sem valores financeiros nem dados
de clientes. Cada execução pode repetir o alerta. Na mesma categoria o teto
prevalece sobre o aviso. Um erro de leitura tem prioridade no código de saída.

Para condicionar um comando ao resultado, exija a variável na rotina com
`test -n "$INFRA_BUDGET_JSON"` e encadeie a verificação e a tarefa com `&&`.
Isso impede a continuação dessa rotina em caso de teto, erro ou ausência de
configuração. O verificador não limita a fatura, não interrompe tráfego nem
bloqueia uploads. A cobrança pode ter atraso. Confira no painel de cada
provedor os controles nativos disponíveis no plano antes de depender de um
bloqueio financeiro. A ativação de limites no provedor depende de autorização.
