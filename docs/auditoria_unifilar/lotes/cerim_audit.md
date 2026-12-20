# CERIM · 6C · 20/12/2026

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_cerim.pdf) · [Ficha](../../../specs/unifilar/cerim.json) · [Auditoria DXF](../previews/cerim/audit.json) · [Placa](../previews/cerim/placa.pdf)

[PDF cadastrado](https://www.cerim.com.br/uploads/NTC_D_09-Requisitos_de_Conexao_para_Conexao_de_Mini_e_Micro_Geradores_no_Sistema_de_Distribuicao_de_Energia_Eletrica-CERIM.pdf) · NTC-D-09 · edição 03/2024 · início de vigência em 09/12/2024. Cópia do Supabase, SHA-256 `48c82766215cab6c3f57b02f53e65e61a72ac2e10f19203e8a626af7fc44a075`. Páginas físicas contadas desde a capa. O endereço público retornou 403.

Figura 1, p. 50. Inversor em BT e proteção integrada. Placa da figura 7. **Obter padrão de entrada em BT e modelos avulsos de inversor e microinversor (DWG/PDF). A NTC-D-03 é de tensão primária.** A classificação `conforme_texto_norma` descreve a adaptação de estudo à edição indicada. A vigência e a aprovação técnica estão pendentes. A simulação usa um selo de estudo e os projetos reais usam o Universal.

| Elemento | Documento | Modelo anterior | Status | Tratamento |
|---|---|---|---|---|
| Circuito | Figura 1, p. 50, até 75 kW | Universal | Divergente | Entrada, medidor, geral, DPS, cargas, DJ FV e inversor. DG e fixação por rebites, observando os locais adicionais da p. 65. |
| Proteções | §9.2.1, tabela 5, p. 52 | Notas genéricas | OK | Identificar 27, 59, 81 U/O, 50/51, 25 e anti-ilhamento segundo a tabela. Confirmar ajustes da tabela 6 com o RT. |
| Medição e seccionamento | §10, pp. 60–62 | Sem distinção de variante | OK | Medição bidirecional em BT. DSV da configuração sem inversor excluído. |
| Sinalização | §12.3, p. 64 | Genérica | OK | Placa em PVC mínimo 1 mm, 250 × 180 mm. |
| Complementos | Documentação do projeto, pp. 39–41 | Sem dados reais | Ausente | Completar documentação, entrada e dados de cliente e RT. Selo próprio do AutoSolar. |

## Simulações com a engine

| Projeto | Entrada simulada | Rede FN/FF | Inversor | Corrente | Provas |
|---|---|---|---|---|---|
| Bifásico · 4.44 kWp | BT simulada | 127/220 V | L1-L2 | I por fase 18.37 A ≤ 50 A do DJ geral | [DXF](../previews/cerim/individual-bi.dxf) · [PDF](../previews/cerim/individual-bi.pdf) · [PNG](../previews/cerim/individual-bi.png) |
| Trifásico · 11.7 kWp | BT simulada | 127/220 V | L1-L2-L3 | I por fase 26.51 A ≤ 50 A do DJ geral | [DXF](../previews/cerim/individual-tri.dxf) · [PDF](../previews/cerim/individual-tri.pdf) · [PNG](../previews/cerim/individual-tri.png) |

A3 horizontal, DXF AC1024, um inversor string e medição direta. Os dados de cliente, UC, RT e entrada são de ensaio ou sinalizados como ausentes. A conferência gráfica e o ezdxf.audit não substituem o levantamento de campo nem a validação do RT.
