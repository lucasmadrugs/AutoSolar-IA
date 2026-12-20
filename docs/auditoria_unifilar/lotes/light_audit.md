# Light · NT-GD-BT · Julho/2026

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_light.pdf) · [Especificação](../../../specs/unifilar/light.json) · [Placa](../previews/light/placa.pdf) · [Auditoria CAD](../previews/light/audit.json)

Item 1.2.3, figura 3, conexão por inversor. DSV facultativo omitido. RJ / Rede urbana 127/220 V. Confirmar carga e demanda pela RECON-BT. Confirmar a edição e a numeração da placa na p. 43 (texto 9, legenda 6).

Origem Supabase, leitura de 18/12/2026. SHA-256 `00af6a187e5f164ad760c38127268e8ee8fd43864b9b9fed5cff1a8f5618bede`. [Portal cadastrado](https://www.light.com.br/SitePages/page-downloads.aspx). Vigência externa pendente.

| Requisito | Exigência e página física | Modelo anterior | Status inicial | Ajuste e limites |
|---|---|---|---|---|
| Edição | Apresentação, p. 4 | IT DTE/DTP 01/2012, revisão de 2024 | Divergente | Edição de julho de 2026 cancela as anteriores. Conferir folhas internas com indicação de 2025. |
| Conexão | Tabela 2 p. 28 | Universal | Ausente | Abaixo de 8 kW admite uma, duas ou três fases. De 8 a 15 kW admite duas ou três. Usados dois e três polos em rede urbana. |
| Entrada | RECON-BT jan/2026 tabela 7.3 pp. 158–159 | Sem categoria | Ausente | UB1 com demanda até 8 kVA e T1 até 15 kVA como hipóteses, medição direta. Exemplos pp. 162–166. |
| Unifilar | §1.2.3 figura 3 p. 29 | Universal | Divergente | MF, CDI ou CPG, derivação da carga, DJ da geração, interrupção dentro do inversor e gerador. |
| DSV e interface | Notas 1–4 p. 29 | Sem DSV | OK | Dispensa com inversor. Confirmar acesso e certificado. Gerador de emergência exigiria outros esquemas e intertravamento. |
| Placa | §1.7 p. 43 | Texto genérico | Ausente | 25 × 20 cm. Policarbonato UV de pelo menos 2 mm, sem cola. Texto remete à figura 9 e legenda diz 6. Prova em Liberation Sans, conferir Arial Black antes da fabricação. |
| Outros cenários | BT pp. 22 e 30, MT pp. 33–35 | Fora do cenário | N/A | Somente referência. As duas pranchas avulsas são de entrada. |

## Provas simuladas

| Projeto | Entrada | Rede FN/FF | Fases | Conferência | Arquivos |
|---|---|---|---|---|---|
| Bifásico · 4.44 kWp | UB1 | 127/220 V | L1-L2 | I por fase 18.37 A ≤ 40 A do DJ geral | [DXF](../previews/light/individual-bi.dxf) · [PDF](../previews/light/individual-bi.pdf) · [PNG](../previews/light/individual-bi.png) |
| Trifásico · 11.7 kWp | T1 | 127/220 V | L1-L2-L3 | I por fase 26.51 A ≤ 40 A do DJ geral | [DXF](../previews/light/individual-tri.dxf) · [PDF](../previews/light/individual-tri.pdf) · [PNG](../previews/light/individual-tri.png) |

Os valores do circuito FV vêm da engine. O disjuntor geral de 40 A é uma hipótese de ensaio, sem levantamento de carga ou de demanda. Projeto em BT, um inversor string, medição direta e carga local. A3 completo, sem bateria ou controle de exportação. Não protocolar sem confirmar padrão de entrada, faseamento, dados reais, vigência e aprovação do responsável técnico.
