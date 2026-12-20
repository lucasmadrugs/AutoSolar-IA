# EDP SP · PT.DT.PDN.00059 · 08

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_edp_sp.pdf) · [Especificação](../../../specs/unifilar/edp-sp.json) · [Placa](../previews/edp-sp/placa.pdf) · [Auditoria CAD](../previews/edp-sp/audit.json)

Anexo B, desenho 002, conexão com inversor em baixa tensão. SP / Rede 127/220 V. Excluída a configuração em delta 120/240 V. Obter padrão BT individual da EDP SP. A PT.DT.PDN.00028 trata de central geradora.

Origem Supabase, leitura de 18/12/2026. SHA-256 `9bd378103cb021763857e11e1ba58add15417c5fc4332732bbbfa0e1fc2c816e`. [Portal cadastrado](https://www.edp.com.br/normas-e-padroes-tecnicos/). Vigência externa pendente.

| Requisito | Exigência e página física | Modelo anterior | Status inicial | Ajuste e limites |
|---|---|---|---|---|
| Abrangência | §2 p. 2, grupo EDP no Brasil | Mesma referência | OK | Versão 08 com início em 14/04/2026 e término condicionado. |
| Rede | Tabela 001, p. 15 | 220 V trifásico | OK | Preservada rede 220/127 V, sem delta. |
| Entrada | §5.5.3 p. 9 e desenho 001 p. 19 | Cadastro aponta PT.DT.PDN.00028 | Divergente | O documento cadastrado trata de central geradora. Conferir o padrão local e a maior corrente entre geração e carga instalada. |
| Unifilar | Anexo B desenho 002 p. 20 | Universal | Divergente | Medição, disjuntor da entrada, derivação de cargas, DJ FV, inversor e gerador. |
| Interface | Tabela 002 p. 15 e §5.7.4.c p. 12 | Nota genérica | Divergente | DJ termomagnético junto à central. Verificar interrupção automática e anti-ilhamento em até 2 s. |
| Placas | §5.8 pp. 12–13 e desenho 004 p. 22 | Aviso único | Divergente | Três placas de PVC 25 × 15 cm com rua e número, sem adesivo ou propaganda. Medição, poste de derivação e poste de manobra mais próximo. Endereço pendente nas provas. |
| MT | PT.DT.PDN.00058 v08 pp. 22–23 e 26 | Fora do cenário | N/A | Apenas configurações de 15 kV deste estado e placa de MT. |

## Provas simuladas

| Projeto | Entrada | Rede FN/FF | Fases | Conferência | Arquivos |
|---|---|---|---|---|---|
| Bifásico · 4.44 kWp | BT simulada | 127/220 V | L1-L2 | I por fase 18.37 A ≤ 40 A do DJ geral | [DXF](../previews/edp-sp/individual-bi.dxf) · [PDF](../previews/edp-sp/individual-bi.pdf) · [PNG](../previews/edp-sp/individual-bi.png) |
| Trifásico · 11.7 kWp | BT simulada | 127/220 V | L1-L2-L3 | I por fase 26.51 A ≤ 40 A do DJ geral | [DXF](../previews/edp-sp/individual-tri.dxf) · [PDF](../previews/edp-sp/individual-tri.pdf) · [PNG](../previews/edp-sp/individual-tri.png) |

Os valores do circuito FV vêm da engine. O disjuntor geral de 40 A é uma hipótese de ensaio, sem levantamento de carga ou de demanda. Projeto em BT, um inversor string, medição direta e carga local. A3 completo, sem bateria ou controle de exportação. Não protocolar sem confirmar padrão de entrada, faseamento, dados reais, vigência e aprovação do responsável técnico.
