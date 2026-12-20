# CERMISSÕES · 6B · 20/12/2026

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_cermissoes.pdf) · [Ficha](../../../specs/unifilar/cermissoes.json) · [Auditoria DXF](../previews/cermissoes/audit.json) · [Placa](../previews/cermissoes/placa.pdf)

[PDF cadastrado](https://www.fecoergs.com.br/anexos/035-01-08_Requisitos_Tecnicos_para_conexao_da_micro_e_minigeracao.pdf?v=5) · OTD 035.01.08 · revisão de 10/09/2025 · emissão em 10/04/2013. Cópia do Supabase, SHA-256 `2f584028fa5d121e98432cf8996070977ac7781ab1439b126803de210d8def16`. Páginas físicas contadas desde a capa. O endereço público retornou 403.

FECOERGS, anexos V e XVII. Caixa individual em BT. Anexo XVIII apenas para consulta. **Sem edição local separada. Confirmar adoção da OTD de 10/09/2025 e obter REGD 035.01.06 (BT) e 035.01.07 (MT).** A classificação `conforme_texto_norma` descreve a adaptação de estudo à edição indicada. A vigência e a aprovação técnica estão pendentes. A simulação usa um selo de estudo e os projetos reais usam o Universal.

| Elemento | Documento | Modelo anterior | Status | Tratamento |
|---|---|---|---|---|
| Edição | FECOERGS, pp. 1 e 5, escopo nas cooperativas do RS | Sem edição local separada. | Divergente | Usar a cópia federativa como referência compartilhada. Confirmar a adoção pela CERMISSÕES. |
| Entrada | Tabela 3, p. 18 e §§7.5, 11, pp. 20–21 e 28 | Sem verificação de faixa local | OK | Simular rede 380/220 V, mono até 8 kW CA e tri. Medidor antes do geral. Sem DSV na hipótese FV com inversor. |
| Unifilar | Anexo V, p. 34 e anexo XVII, p. 63 | Universal sem detalhe da entrada | Divergente | Ramais, medição direta, cargas, disjuntores, inversor e DPS. Ramais, DPS da entrada e DJ CC dependem de dados e dimensionamento adicional. |
| Proteção | Tabela 4, pp. 19–20, §11 p. 27 e anexo XI, pp. 47–48 | Sem ressalva à indicação 78 na p. 63 | Divergente | Não parametrizar salto de vetor com conversor. Indicar anti-ilhamento, reconexão a confirmar e sobrecorrente. |
| Placa | Anexo XII, p. 49 | Genérica | OK | 13 × 13 cm. Confirmar visibilidade e local de fixação. |
| Selo e imagens | §12, pp. 28–29 e anexo XVII, p. 63 | Selo AutoSolar | Ausente | Selo adaptado com proprietário, CPF, RT, registro, endereço, potência, descrição, escala e folha. Faltam planta de situação e imagens da UC. Anexo XVIII fora do CAD. |

## Simulações com a engine

| Projeto | Entrada simulada | Rede FN/FF | Inversor | Corrente | Provas |
|---|---|---|---|---|---|
| Monofásico · 4.44 kWp | BT simulada | 220/380 V | L1-N | I por fase 18.37 A ≤ 40 A do DJ geral | [DXF](../previews/cermissoes/individual-mono.dxf) · [PDF](../previews/cermissoes/individual-mono.pdf) · [PNG](../previews/cermissoes/individual-mono.png) |
| Trifásico · 11.7 kWp | BT simulada | 220/380 V | L1-L2-L3 | I por fase 23.02 A ≤ 40 A do DJ geral | [DXF](../previews/cermissoes/individual-tri.dxf) · [PDF](../previews/cermissoes/individual-tri.pdf) · [PNG](../previews/cermissoes/individual-tri.png) |

A3 horizontal, DXF AC1024, um inversor string e medição direta. Os dados de cliente, UC, RT e entrada são de ensaio ou sinalizados como ausentes. A conferência gráfica e o ezdxf.audit não substituem o levantamento de campo nem a validação do RT.
