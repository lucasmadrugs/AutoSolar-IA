# CERBRANORTE · 6A · 20/12/2026

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_cerbranorte.pdf) · [Ficha](../../../specs/unifilar/cerbranorte.json) · [Auditoria DXF](../previews/cerbranorte/audit.json) · [Placa](../previews/cerbranorte/placa.pdf)

[PDF cadastrado](https://cerbranorte.com.br/wp-content/uploads/FECO-G-03-Requisitos-para-Conexao-de-Micro-e-Minigeracao-Distribuida-na-Rede-da-CERBRANORTE_V_03_20.pdf) · FECO-G-03 · edição 03/20 · início de vigência em 05/05/2020. Cópia do Supabase, SHA-256 `4fe01fa29b3e20f02c37a049281e52f0d79e79dc358c4aaa8f28ebd8f227064a`. Páginas físicas contadas desde a capa. O endereço público retornou 403.

Figura 3, p. 35. Inversor em BT e proteção integrada. Placa da figura 13. **Confirmar FECO-G-03 local de 2020 e obter FECO-D-04. O link da CooperAliança não comprova revisão mais nova.** A classificação `conforme_texto_norma` descreve a adaptação de estudo à edição indicada. A vigência e a aprovação técnica estão pendentes. A simulação usa um selo de estudo e os projetos reais usam o Universal.

| Elemento | Documento | Modelo anterior | Status | Tratamento |
|---|---|---|---|---|
| Circuito | Figura 3, p. 35, até 75 kW | Universal | Divergente | Entrada, medidor, geral, DPS, cargas, DJ FV e inversor. E.I e ressalva de ajuste para a faixa acima de 65 até 75 kW, fora da simulação. |
| Proteções | §9.2.1, tabela 4, p. 39 | Notas genéricas | OK | Identificar 27, 59, 81 U/O, 50/51, 25 e anti-ilhamento segundo a tabela. Confirmar ajustes da tabela 5 com o RT. |
| Medição e seccionamento | §10, pp. 49–51 | Sem distinção de variante | OK | Medição bidirecional em BT. DSV da configuração sem inversor excluído. |
| Sinalização | §12.3, p. 53 | Genérica | OK | Placa em PVC mínimo 1 mm, 250 × 180 mm. |
| Complementos | Documentação do projeto, pp. 23–25 | Sem dados reais | Ausente | Completar documentação, entrada e dados de cliente e RT. Selo próprio do AutoSolar. |

## Simulações com a engine

| Projeto | Entrada simulada | Rede FN/FF | Inversor | Corrente | Provas |
|---|---|---|---|---|---|
| Monofásico · 4.44 kWp | BT simulada | 220/380 V | L1-N | I por fase 18.37 A ≤ 40 A do DJ geral | [DXF](../previews/cerbranorte/individual-mono.dxf) · [PDF](../previews/cerbranorte/individual-mono.pdf) · [PNG](../previews/cerbranorte/individual-mono.png) |
| Trifásico · 11.7 kWp | BT simulada | 220/380 V | L1-L2-L3 | I por fase 23.02 A ≤ 40 A do DJ geral | [DXF](../previews/cerbranorte/individual-tri.dxf) · [PDF](../previews/cerbranorte/individual-tri.pdf) · [PNG](../previews/cerbranorte/individual-tri.png) |

A3 horizontal, DXF AC1024, um inversor string e medição direta. Os dados de cliente, UC, RT e entrada são de ensaio ou sinalizados como ausentes. A conferência gráfica e o ezdxf.audit não substituem o levantamento de campo nem a validação do RT.
