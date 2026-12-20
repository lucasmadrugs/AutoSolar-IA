# Nova Palma (UHENPAL) · 5C · 19/12/2026

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_nova_palma_uhenpal.pdf) · [Ficha](../../../specs/unifilar/nova-palma-uhenpal.json) · [Auditoria DXF](../previews/nova-palma-uhenpal/audit.json)

[PDF cadastrado](http://www.novapalmaenergia.com.br/GD3.pdf) · Nova Palma · Microgeração e minigeração · edição 03 · 01/08/2019. Cópia do Supabase, SHA-256 `b732aec7209a63d2050ce78bf435104a6df921312bd04b304e925dddbf7f95eb`. Páginas físicas contadas desde a capa. O endereço público retornou 403.

Requisitos escritos e formulários. Não há desenho padrão no PDF. O traçado é do AutoSolar. **Obter GD e RIC vigentes. Confirmar a caixa de seccionamento com inversor e o modelo da placa.** A classificação `conforme_texto_norma` descreve a adaptação de estudo à edição indicada. A vigência e a aprovação técnica estão pendentes. A simulação mantém o carimbo AutoSolar e os projetos reais usam o Universal.

| Elemento | Documento | Modelo anterior | Status | Tratamento |
|---|---|---|---|---|
| Escopo | Projeto, pp. 8–9 e formulários pp. 17–18 | Unifilar sem blocos regionais | Divergente | Ramal, medição, carga e geração. Acrescentados blocos funcionais próprios. Nenhum modelo gráfico identificado. |
| Chave | Item 10, p. 10 e item 12, p. 11 | Sem indicação individual | Divergente | Chave manual após o geral. O item 10 exige caixa anexa na ausência de inversor. Não presumir essa caixa com inversor. |
| Proteções | Item 12, p. 11 | Notas comuns | OK | Indicar 27, 59, 81 O/U, 25 e anti-ilhamento para validação do RT. |
| Placa, planta e memorial | Item 10, p. 10 e pp. 8–9 | Genéricos | Ausente | Sem dimensão ou desenho de placa atribuído à distribuidora. Completar planta UTM, esquema de proteção, memorial e ART. |

## Simulações com a engine

| Projeto | Entrada simulada | Rede FN/FF | Inversor | Corrente | Provas |
|---|---|---|---|---|---|
| Monofásico · 4.44 kWp | BT simulada | 220/380 V | L1-N | I por fase 18.37 A ≤ 40 A do DJ geral | [DXF](../previews/nova-palma-uhenpal/individual-mono.dxf) · [PDF](../previews/nova-palma-uhenpal/individual-mono.pdf) · [PNG](../previews/nova-palma-uhenpal/individual-mono.png) |
| Trifásico · 11.7 kWp | BT simulada | 220/380 V | L1-L2-L3 | I por fase 23.02 A ≤ 40 A do DJ geral | [DXF](../previews/nova-palma-uhenpal/individual-tri.dxf) · [PDF](../previews/nova-palma-uhenpal/individual-tri.pdf) · [PNG](../previews/nova-palma-uhenpal/individual-tri.png) |

A3 horizontal, DXF AC1024, um inversor string e medição direta. Os dados de cliente, UC, RT e entrada são de ensaio ou sinalizados como ausentes. A conferência gráfica e o ezdxf.audit não substituem o levantamento de campo nem a validação do RT.
