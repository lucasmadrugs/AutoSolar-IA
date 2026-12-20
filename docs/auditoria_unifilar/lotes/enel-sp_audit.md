# Enel SP · GRI-EDBR-CNC-GRI-0005 · 05

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_enel_sp.pdf) · [Especificação](../../../specs/unifilar/enel-sp.json) · [Placa](../previews/enel-sp/placa.pdf) · [Auditoria CAD](../previews/enel-sp/audit.json)

Anexo B, desenho 01, forma 1 com inversor, BT sem bateria. SP / Tabela 5. Rede 127/220 V. Excluir secundário reticulado e Zero Grid. Obter o padrão BT CNC-OMBR-MAT-24-1569-EDBR e confirmar sinalização (§7.7.1).

Origem Supabase, leitura de 18/12/2026. SHA-256 `aa2bbd9dba348e852d5bcfc403115358e38586bad0f5134099fc92e49cc742b9`. [Portal cadastrado](https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html). Vigência externa pendente.

| Requisito | Exigência e página física | Modelo anterior | Status inicial | Ajuste e limites |
|---|---|---|---|---|
| Abrangência | §1 p. 2 e histórico p. 3, SP, RJ e CE | Cadastro v3.0 ou código CNC | Divergente | Aplicada GRI v05 de 30/07/2024. Link remoto a confirmar. |
| Rede | Tabela 5, p. 18 e nota 4 p. 19 | Regra de grupo | Ausente | Rede 220/127 V neste estudo. A tabela também lista 240/120 V e 120/208 V. Não aplicar ao secundário reticulado sem avaliar as restrições de injeção da nota 2. |
| Unifilar | Anexo B p. 44, desenho 01, forma 1 | Universal | Divergente | Rede à esquerda, medição, DJ geral, DPS, DJ FV, cargas, inversor e gerador. Conferir ligação de cargas na UC real. |
| DSV | §7.4.4.2 p. 29 e desenho 03 nota 2 p. 49 | Marcado obrigatório no checklist | Divergente | Sem DSV automático com inversor. Mantida opção explícita pelo Universal. A forma sem inversor exige DSV. |
| Interface | §§7.6.1.4–6 p. 33 | Proteções genéricas | Divergente | DPS na instalação interna. Verificar certificados ou registro Inmetro para o modelo e tensão. |
| Sinalização | §7.7.1, pp. 39–40 e desenho 03 pp. 48–49 | Advertência genérica | Ausente | Etiqueta interna sem perfurar a caixa. Figura 3 indica 25 × 18 cm se inviável o adesivo. Galvalume e fibra de vidro 140 × 270 mm aparecem no texto. Confirmar antes de fabricar. |
| Baterias e MT | Anexos C, D e E pp. 45–47 | Fora do cenário | N/A | Apenas consulta. |

## Provas simuladas

| Projeto | Entrada | Rede FN/FF | Fases | Conferência | Arquivos |
|---|---|---|---|---|---|
| Bifásico · 4.44 kWp | BT simulada | 127/220 V | L1-L2 | I por fase 18.37 A ≤ 40 A do DJ geral | [DXF](../previews/enel-sp/individual-bi.dxf) · [PDF](../previews/enel-sp/individual-bi.pdf) · [PNG](../previews/enel-sp/individual-bi.png) |
| Trifásico · 11.7 kWp | BT simulada | 127/220 V | L1-L2-L3 | I por fase 26.51 A ≤ 40 A do DJ geral | [DXF](../previews/enel-sp/individual-tri.dxf) · [PDF](../previews/enel-sp/individual-tri.pdf) · [PNG](../previews/enel-sp/individual-tri.png) |

Os valores do circuito FV vêm da engine. O disjuntor geral de 40 A é uma hipótese de ensaio, sem levantamento de carga ou de demanda. Projeto em BT, um inversor string, medição direta e carga local. A3 completo, sem bateria ou controle de exportação. Não protocolar sem confirmar padrão de entrada, faseamento, dados reais, vigência e aprovação do responsável técnico.
