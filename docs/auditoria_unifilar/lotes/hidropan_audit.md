# Hidropan · 5B · 19/12/2026

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_hidropan.pdf) · [Ficha](../../../specs/unifilar/hidropan.json) · [Auditoria DXF](../previews/hidropan/audit.json) · [Placa](../previews/hidropan/placa.pdf)

[PDF cadastrado](https://www.hidropan.com.br/wp-content/uploads/2020/03/NormaMicroMiniGeracaoHid2013.pdf) · Hidropan · Conexão de micro e minigeração · edição 00 · janeiro/2013. Cópia do Supabase, SHA-256 `2b200ac0680177581e543984ef85d84b9679db63bc3967eb94edf0f8795e17c7`. Páginas físicas contadas desde a capa. O endereço público retornou 403.

Anexos IV e V em BT. Estudo do ramo fotovoltaico do IV, até 15 kW e 40 A por fase. **Confirmar edição atual de GD, NIC/RIC e exigência do DSV. O RIC disponível é de 2014.** A classificação `conforme_texto_norma` descreve a adaptação de estudo à edição indicada. A vigência e a aprovação técnica estão pendentes. A simulação mantém o carimbo AutoSolar e os projetos reais usam o Universal.

| Elemento | Documento | Modelo anterior | Status | Tratamento |
|---|---|---|---|---|
| Ramo FV | Anexo IV, p. 24, até 15 kW e 40 A por fase | Universal sem QDP/QDG distintos | Divergente | QDP com cargas, QDG, DJ, EC e inversor com proteções integradas. O ramo síncrono não se aplica. |
| Entrada | §§4.1.9.5–11, pp. 12–13 e anexo VII, p. 27 | Sem DSV | Divergente | DSV a jusante do geral com indicação CR30. Confirmar corrente de interrupção e padrão. |
| Categoria | Tabela 2, p. 13 e RIC 5ª edição, tabela 11, p. 80 | Sem categoria individual | OK | Simular A com 35 A e C2 com 40 A. Carga e demanda reais continuam pendentes. |
| Advertência | Anexo VIII, p. 28 | Genérica | OK | Prancha e placa de 25 × 18 cm junto à entrada. |
| Outras variantes | Anexo V, p. 25 e MT, pp. 30–32 | Universal | N/A | Referência no caderno, fora das simulações. |

## Simulações com a engine

| Projeto | Entrada simulada | Rede FN/FF | Inversor | Corrente | Provas |
|---|---|---|---|---|---|
| Monofásico · 4.44 kWp | A | 220/380 V | L1-N | I por fase 18.37 A ≤ 35 A do DJ geral | [DXF](../previews/hidropan/individual-mono.dxf) · [PDF](../previews/hidropan/individual-mono.pdf) · [PNG](../previews/hidropan/individual-mono.png) |
| Trifásico · 11.7 kWp | C2 | 220/380 V | L1-L2-L3 | I por fase 23.02 A ≤ 40 A do DJ geral | [DXF](../previews/hidropan/individual-tri.dxf) · [PDF](../previews/hidropan/individual-tri.pdf) · [PNG](../previews/hidropan/individual-tri.png) |

A3 horizontal, DXF AC1024, um inversor string e medição direta. Os dados de cliente, UC, RT e entrada são de ensaio ou sinalizados como ausentes. A conferência gráfica e o ezdxf.audit não substituem o levantamento de campo nem a validação do RT.
