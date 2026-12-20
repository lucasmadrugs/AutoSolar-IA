# Neoenergia Cosern · RN

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_neoenergia_cosern.pdf) · [Especificação](../../../specs/unifilar/neoenergia-cosern.json) · [Placa](../previews/neoenergia-cosern/placa.pdf) · [Auditoria CAD](../previews/neoenergia-cosern/audit.json) · [Fontes e datas](../07_neoenergia_b.md)

**Estudo condicionado à confirmação da distribuidora.** Nota 15, p. 60. Cabo concêntrico de cobre ou alumínio na ligação monofásica. Caixa polifásica (§6.11.11).

A tabela 2 não apresenta categoria bifásica. Na hipótese M2 a carga instalada é de até 10 kW. T7 pressupõe demanda de 21,2 a 26 kVA. O parecer DIS-PTC-077 inclui Cosern no item 5.2, mas tem prazos conflitantes e fica no arquivo histórico. Para AT, a DIS-NOR-067 p. 37 indica 69 kV.

| Requisito | Exigência e página | Modelo anterior | Status | Ajuste ou limite |
|---|---|---|---|---|
| Abrangência | DIS-NOR-031 rev. 02 p. 5 e DIS-NOR-030 rev. 07 p. 5 | Regra de grupo | OK | Distribuidora identificada nos documentos. |
| Entrada | DIS-NOR-030 tabela 2, p. 62, notas pp. 59–60 | Sem seleção regional | Ausente | Nota 15, p. 60. Cabo concêntrico de cobre ou alumínio na ligação monofásica. Caixa polifásica (§6.11.11). |
| Proteção geral | DIS-NOR-031 §7.8.3 p. 19 e DIS-NOR-030 §6.12.1.1 p. 34 e nota 12 p. 60 | Sem ressalva sobre a ordem | Divergente | DJ antes da medição apenas como hipótese da 031. A 030 indica depois. Aguardar orientação escrita. |
| Corrente | DIS-NOR-031 §§7.6.3–6 pp. 16–17, comparar corrente por fase com proteção geral e limitar desequilíbrio a 63 A | Sem comparação regional | Ausente | Fases declaradas, um inversor em todas as fases da UC simulada. Conferir fator de potência do equipamento. |
| Caixa e DPS | DIS-NOR-030 §§6.11.11 e 6.12.16 pp. 33 e 35 | Sem indicação da caixa do DPS | Ausente | Caixa polifásica de medição. DPS CA em caixa própria após medição e proteção. Verificar neutro contínuo. |
| Interface | DIS-NOR-031 pp. 17 e 19–21 | Símbolos gerais | Divergente | DJ FV, interrupção, anti-ilhamento e proteções de tensão e frequência. Validar atuação e ensaios com o RT. |
| Placa | DIS-NOR-031 §7.11.1, figura 1, p. 27 | Advertência por texto | Ausente | Placa de 25 × 18 cm na entrada. PVC, inox ou alumínio. |
| Controle de exportação, SAE, MT e AT | DIS-NOR-031 pp. 32–35, DIS-NOR-082 p. 15, DIS-NOR-033 pp. 49–52, DIS-NOR-067 | Sem validação | N/A | Desenhos de referência no caderno. Fora das provas de BT. |

## Ensaios de 18/12/2026

| Projeto | Categoria | Rede FN/FF | Fases | Conferência | Arquivos |
|---|---|---|---|---|---|
| Monofásico · 4.44 kWp | M2 | 220/380 V | L1-N | I por fase 18.37 A ≤ 40 A do DJ geral | [DXF](../previews/neoenergia-cosern/individual-mono.dxf) · [PDF](../previews/neoenergia-cosern/individual-mono.pdf) · [PNG](../previews/neoenergia-cosern/individual-mono.png) |
| Trifásico · 11.7 kWp | T7 | 220/380 V | L1-L2-L3 | I por fase 23.02 A ≤ 40 A do DJ geral | [DXF](../previews/neoenergia-cosern/individual-tri.dxf) · [PDF](../previews/neoenergia-cosern/individual-tri.pdf) · [PNG](../previews/neoenergia-cosern/individual-tri.png) |

As entradas, categorias e proteções gerais são hipóteses dos ensaios. A engine calcula o circuito FV. A escolha unipolar do DJ FV nas simulações monofásicas precisa de confirmação do RT no projeto real. Sem dados de titular, endereço ou registro profissional reais. Não protocolar estas provas.
