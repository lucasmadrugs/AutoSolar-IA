# Neoenergia Brasília · DF

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_neoenergia_brasilia.pdf) · [Especificação](../../../specs/unifilar/neoenergia-brasilia.json) · [Placa](../previews/neoenergia-brasilia/placa.pdf) · [Auditoria CAD](../previews/neoenergia-brasilia/audit.json) · [Fontes e datas](../07_neoenergia_b.md)

**Estudo condicionado à confirmação da distribuidora.** Notas 15 e 16, p. 60. Cabo concêntrico na ligação monofásica. Caixa polifásica e DIS-ETE-145 com NDB-PTC-001 enquanto vigente e disponível.

A tabela 2 não apresenta categoria bifásica. A hipótese M2 usa carga de até 10 kW e T7 demanda de 21,2 a 26 kVA. A DIS-NOR-030 §6.11.1, p. 33, condiciona o uso do NDB-PTC-001 à vigência e disponibilidade. O caderno inclui o esquema do Plano Piloto na p. 15 do manual de MT, sem transpor a configuração para a entrada de BT.

| Requisito | Exigência e página | Modelo anterior | Status | Ajuste ou limite |
|---|---|---|---|---|
| Abrangência | DIS-NOR-031 rev. 02 p. 5 e DIS-NOR-030 rev. 07 p. 5 | Regra de grupo | OK | Distribuidora identificada nos documentos. |
| Entrada | DIS-NOR-030 tabela 2, p. 62, notas pp. 59–60 | Sem seleção regional | Ausente | Notas 15 e 16, p. 60. Cabo concêntrico na ligação monofásica. Caixa polifásica e DIS-ETE-145 com NDB-PTC-001 enquanto vigente e disponível. |
| Proteção geral | DIS-NOR-031 §7.8.3 p. 19 e DIS-NOR-030 §6.12.1.1 p. 34 e nota 12 p. 60 | Sem ressalva sobre a ordem | Divergente | DJ antes da medição apenas como hipótese da 031. A 030 indica depois. Aguardar orientação escrita. |
| Corrente | DIS-NOR-031 §§7.6.3–6 pp. 16–17, comparar corrente por fase com proteção geral e limitar desequilíbrio a 63 A | Sem comparação regional | Ausente | Fases declaradas, um inversor em todas as fases da UC simulada. Conferir fator de potência do equipamento. |
| Caixa e DPS | DIS-NOR-030 §§6.11.11 e 6.12.16 pp. 33 e 35 | Sem indicação da caixa do DPS | Ausente | Caixa polifásica de medição. DPS CA em caixa própria após medição e proteção. Verificar neutro contínuo. |
| Interface | DIS-NOR-031 pp. 17 e 19–21 | Símbolos gerais | Divergente | DJ FV, interrupção, anti-ilhamento e proteções de tensão e frequência. Validar atuação e ensaios com o RT. |
| Placa | DIS-NOR-031 §7.11.1, figura 1, p. 27 | Advertência por texto | Ausente | Placa de 25 × 18 cm na entrada. PVC, inox ou alumínio. |
| Controle de exportação, SAE, MT e AT | DIS-NOR-031 pp. 32–35, DIS-NOR-082 p. 15, DIS-NOR-033 pp. 49–52, DIS-NOR-067 | Sem validação | N/A | Desenhos de referência no caderno. Fora das provas de BT. |

## Ensaios de 18/12/2026

| Projeto | Categoria | Rede FN/FF | Fases | Conferência | Arquivos |
|---|---|---|---|---|---|
| Monofásico · 4.44 kWp | M2 | 220/380 V | L1-N | I por fase 18.37 A ≤ 40 A do DJ geral | [DXF](../previews/neoenergia-brasilia/individual-mono.dxf) · [PDF](../previews/neoenergia-brasilia/individual-mono.pdf) · [PNG](../previews/neoenergia-brasilia/individual-mono.png) |
| Trifásico · 11.7 kWp | T7 | 220/380 V | L1-L2-L3 | I por fase 23.02 A ≤ 40 A do DJ geral | [DXF](../previews/neoenergia-brasilia/individual-tri.dxf) · [PDF](../previews/neoenergia-brasilia/individual-tri.pdf) · [PNG](../previews/neoenergia-brasilia/individual-tri.png) |

As entradas, categorias e proteções gerais são hipóteses dos ensaios. A engine calcula o circuito FV. A escolha unipolar do DJ FV nas simulações monofásicas precisa de confirmação do RT no projeto real. Sem dados de titular, endereço ou registro profissional reais. Não protocolar estas provas.
