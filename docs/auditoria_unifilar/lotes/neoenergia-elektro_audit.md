# Neoenergia Elektro · SP e MS

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_neoenergia_elektro.pdf) · [Especificação](../../../specs/unifilar/neoenergia-elektro.json) · [Placa](../previews/neoenergia-elektro/placa.pdf) · [Auditoria CAD](../previews/neoenergia-elektro/audit.json) · [Fontes e datas](../07_neoenergia_b.md)

**Estudo condicionado à confirmação da distribuidora.** Notas 14 e 18, p. 60. Não extrapolar o estudo a redes especiais. A nota da p. 51 sobre B0 e B2 diverge das categorias da tabela rural, p. 64.

Tabela 3, B1 com carga de 11,1 a 13 kW e T0 com demanda de até 19 kVA. Não inferir a categoria pela potência dos módulos. A nota 18 da p. 60 identifica uma exceção de tensão em parte de São João da Boa Vista. O FAQ da Elektro, p. 3, pergunta 10, distingue instalação de microgeração de aumento de carga. A p. 4 remete à 030. O FAQ não resolve a ordem do disjuntor. No caderno, o Anexo II da DIS-NOR-067, p. 64, foi girado para leitura. Aplica-se à subestação em seccionamento (§5.7.4.3 p. 40). Para 34,5 kV verificar DIS-NOR-033 §6.7.18.3 p. 16.

| Requisito | Exigência e página | Modelo anterior | Status | Ajuste ou limite |
|---|---|---|---|---|
| Abrangência | DIS-NOR-031 rev. 02 p. 5 e DIS-NOR-030 rev. 07 p. 5 | Regra de grupo | OK | Distribuidora identificada nos documentos. |
| Entrada | DIS-NOR-030 tabela 3, p. 63, notas pp. 59–60 | Sem seleção regional | Ausente | Notas 14 e 18, p. 60. Não extrapolar o estudo a redes especiais. A nota da p. 51 sobre B0 e B2 diverge das categorias da tabela rural, p. 64. |
| Proteção geral | DIS-NOR-031 §7.8.3 p. 19 e DIS-NOR-030 §6.12.1.1 p. 34 e nota 12 p. 60 | Sem ressalva sobre a ordem | Divergente | DJ antes da medição apenas como hipótese da 031. A 030 indica depois. Aguardar orientação escrita. |
| Corrente | DIS-NOR-031 §§7.6.3–6 pp. 16–17, comparar corrente por fase com proteção geral e limitar desequilíbrio a 63 A | Sem comparação regional | Ausente | Fases declaradas, um inversor em todas as fases da UC simulada. Conferir fator de potência do equipamento. |
| Caixa e DPS | DIS-NOR-030 §§6.11.11 e 6.12.16 pp. 33 e 35 | Sem indicação da caixa do DPS | Ausente | Caixa polifásica de medição. DPS CA em caixa própria após medição e proteção. Verificar neutro contínuo. |
| Interface | DIS-NOR-031 pp. 17 e 19–21 | Símbolos gerais | Divergente | DJ FV, interrupção, anti-ilhamento e proteções de tensão e frequência. Validar atuação e ensaios com o RT. |
| Placa | DIS-NOR-031 §7.11.1, figura 1, p. 27 | Advertência por texto | Ausente | Placa de 25 × 18 cm na entrada. PVC, inox ou alumínio. |
| Controle de exportação, SAE, MT e AT | DIS-NOR-031 pp. 32–35, DIS-NOR-082 p. 15, DIS-NOR-033 pp. 49–52, DIS-NOR-067 | Sem validação | N/A | Desenhos de referência no caderno. Fora das provas de BT. |

## Ensaios de 18/12/2026

| Projeto | Categoria | Rede FN/FF | Fases | Conferência | Arquivos |
|---|---|---|---|---|---|
| Bifásico · 4.44 kWp | B1 | 127/220 V | L1-L2 | I por fase 18.37 A ≤ 63 A do DJ geral | [DXF](../previews/neoenergia-elektro/individual-bi.dxf) · [PDF](../previews/neoenergia-elektro/individual-bi.pdf) · [PNG](../previews/neoenergia-elektro/individual-bi.png) |
| Trifásico · 11.7 kWp | T0 | 127/220 V | L1-L2-L3 | I por fase 26.51 A ≤ 50 A do DJ geral | [DXF](../previews/neoenergia-elektro/individual-tri.dxf) · [PDF](../previews/neoenergia-elektro/individual-tri.pdf) · [PNG](../previews/neoenergia-elektro/individual-tri.png) |

As entradas, categorias e proteções gerais são hipóteses dos ensaios. A engine calcula o circuito FV. A escolha unipolar do DJ FV nas simulações monofásicas precisa de confirmação do RT no projeto real. Sem dados de titular, endereço ou registro profissional reais. Não protocolar estas provas.
