# ELFSM · 5A · 19/12/2026

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_elfsm.pdf) · [Ficha](../../../specs/unifilar/elfsm.json) · [Auditoria DXF](../previews/elfsm/audit.json) · [Placa](../previews/elfsm/placa.pdf)

[PDF cadastrado](https://portal.elfsm.com.br/wp-content/uploads/2024/02/NT-ENG-003-NORMA_GERACAODISTRIBUIDA_VS_2022_V4.pdf) · NT-ENG-003 · edição 02 · dezembro/2022. Cópia do Supabase, SHA-256 `20bd017e5098327ce1dd3281991f127ead28e0a76dff4c9c4daa23f501e2451e`. Páginas físicas contadas desde a capa. O endereço público retornou 403.

Figuras 03 e 04. O CAD usa um inversor e representa o QDC em unifilar. **Confirmar a posição do disjuntor geral e obter padrão BT/MT vigente. A capa indica revisão 02, apesar do nome V4.** A classificação `conforme_texto_norma` descreve a adaptação de estudo à edição indicada. A vigência e a aprovação técnica estão pendentes. A simulação mantém o carimbo AutoSolar e os projetos reais usam o Universal.

| Elemento | Documento | Modelo anterior | Status | Tratamento |
|---|---|---|---|---|
| Unifilar | §12, pp. 21–22, figuras 03 e 04 | Universal sem a distribuição da figura | Divergente | Dois ramais no QDC, medição direta e DPS. A figura 04 com dois inversores fica apenas no caderno. |
| Ordem da proteção | §9.6, p. 16, indica antes da medição. Figura 03, p. 21, mostra depois | Sem ressalva | Divergente | O estudo segue a figura e destaca a divergência no desenho. Confirmar com a ELFSM. |
| Placa e terra | §§9.5 e 9.8, p. 16, figura 2 | Genérico | OK | PE, advertência de 25 × 18 cm em PVC de pelo menos 1 mm. |
| Projeto | §7.2.2–3, p. 9 e selo da figura 03 | Selo AutoSolar | Ausente | Carimbo próprio com titular, ART/TRT, data e folha. Completar memorial, registro, localização e documentação do RT. |

## Simulações com a engine

| Projeto | Entrada simulada | Rede FN/FF | Inversor | Corrente | Provas |
|---|---|---|---|---|---|
| Bifásico · 4.44 kWp | BT simulada | 127/220 V | L1-L2 | I por fase 18.37 A ≤ 50 A do DJ geral | [DXF](../previews/elfsm/individual-bi.dxf) · [PDF](../previews/elfsm/individual-bi.pdf) · [PNG](../previews/elfsm/individual-bi.png) |
| Trifásico · 11.7 kWp | BT simulada | 127/220 V | L1-L2-L3 | I por fase 26.51 A ≤ 50 A do DJ geral | [DXF](../previews/elfsm/individual-tri.dxf) · [PDF](../previews/elfsm/individual-tri.pdf) · [PNG](../previews/elfsm/individual-tri.png) |

A3 horizontal, DXF AC1024, um inversor string e medição direta. Os dados de cliente, UC, RT e entrada são de ensaio ou sinalizados como ausentes. A conferência gráfica e o ezdxf.audit não substituem o levantamento de campo nem a validação do RT.
