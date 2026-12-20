# Energisa AC · EAC

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_energisa_ac.pdf) · [Auditoria DXF](../previews/energisa-ac/audit.json) · [Placa](../previews/energisa-ac/placa.pdf) · [Fontes](../download_energisa_b.json)

No Acre, a Tabela 5 indica 120 e 240 V para a EAC. A rede trifásica de 220/127 V aparece na Tabela 3. Consultar a distribuidora sobre potência e ligação de GD nessa rede. A hipótese de ensaio é 220/127 V (FF/FN). Conferir tensão, demanda e carga antes de selecionar a categoria de atendimento. A tabela da unidade não determina a potência FV a instalar. A p. 75, notas XII a XIV, condiciona as categorias à carga e às exigências de fases e tensão, com eventual custo de adequação. B1 e T1 são hipóteses, sem levantamento da UC.

| Requisito | Exigência e página | Modelo anterior | Status | Ajuste ou limite |
|---|---|---|---|---|
| Ligação | NDU-013 v9.0, p. 45, tabela 5. NDU-001 v7.0, tabela 16, p. 73 e notas seguintes | Universal com notas | Divergente | Fases, rede e corrente por fase da engine. Confirmar o padrão existente. |
| Enquadramento GD | NDU-013 pp. 21 e 44–45, tabelas 1, 3 e 5. NDU-001 p. 74 nota I | Sem confronto das tabelas | Ausente | A Tabela 5 só especifica 120 e 240 V para esta distribuidora. Pendente de confirmação por escrito para 220/127 V. Sem extrapolação de limite de potência. |
| Geração e cargas | 013.01, pp. 72–73. Medição, DG, DPS, QGBT, saída de cargas e proteção FV | Circuito genérico | Divergente | Percurso horizontal com retorno pela segunda linha. Sem transformador, inversor de tensão compatível. |
| Proteção geral | NDU-001 p. 50. Após o medidor, neutro contínuo | Sem verificação regional | Ausente | Medidor bidirecional antes do DG. Confirmar os circuitos do QGBT pelo levantamento. |
| DPS | NDU-001 p. 51, tabelas 2 e 3 | DPS do circuito FV | Ausente | Entrada independente, 275 V. No urbano sem PDA classe II e 6 mm². Com PDA ou em zona rural classe I e 16 mm². Conferir proteção interna e ligação ao PEN até 500 mm. |
| Desconexão | NDU-013 p. 57, tabela 11 e 9.4.1, pp. 58–59 e 66 | Sem DSV específico | Divergente | DSV e funções de interrupção, anti-ilhamento, sincronismo, tensão e frequência. Validar dispositivos e AFCI no equipamento. |
| Blocos e sinalização | 013.09 p. 80, 013.13 p. 83 e texto p. 66 | Referência textual | Ausente | Blocos para inversor único e placa 25 × 18 cm. PVC ou acrílico de pelo menos 1 mm com tinta anticorrosiva, sem adesivo. |
| Projeto acima de 10 kW | NDU-013 pp. 39–40, 81–83. A1, PDF, localização UTM, vista frontal e situação da geração | A3 | Divergente | A1 de referência em ambas as provas. Informar situação real. Planta, entrada como construída e assinatura ICP dependem da UC e do RT. |
| Autotransformador, baterias, MT | 013.01 nota I, 013.14–19, 21–24 e NDU-015 | Sem validação | N/A | Consulta de desenhos no caderno. Sem validação dessas variantes no DXF. |

## Ensaios

- Bifásico · 4.44 kWp · B1 · L1-L2 · I por fase 18.37 A ≤ 50 A do DJ geral · [DXF](../previews/energisa-ac/individual-bi.dxf) · [PDF](../previews/energisa-ac/individual-bi.pdf) · [PNG](../previews/energisa-ac/individual-bi.png)
- Trifásico · 11.7 kWp · T1 · L1-L2-L3 · I por fase 26.51 A ≤ 40 A do DJ geral · [DXF](../previews/energisa-ac/individual-tri.dxf) · [PDF](../previews/energisa-ac/individual-tri.pdf) · [PNG](../previews/energisa-ac/individual-tri.png)

O desenho adapta a norma em carimbo próprio. As saídas de carga são esquemáticas e o detalhamento do QGBT e da entrada precisa de levantamento. Os valores da proteção geral são hipóteses da UC de teste. A vigência externa não foi reconfirmada. Sem liberação para execução ou protocolo.
