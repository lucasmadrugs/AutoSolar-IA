# Equatorial GO · 4A · 19/12/2026

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_equatorial_go.pdf) · [Ficha](../../../specs/unifilar/equatorial-go.json) · [Placa](../previews/equatorial-go/placa.pdf) · [Auditoria DXF](../previews/equatorial-go/audit.json)

[NT.00020.EQTL rev. 07](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) · Origem Supabase · Homologação 30/10/2026 · SHA-256 `0603693227007d4677dc810d3cdd4a6500acddc278ecbcb27dfb2fc3d3f8c26b`

**Estudo de BT para revisão do responsável técnico.** Hipóteses urbanas de carga de 5,1 a 8 kW para 1P de 40 A e de 12,1 a 24 kW para 3P de 40 A. Rede 220/380 V (FN/FF). A nota 29, p. 81, admite ligação bifásica em 380/220 V apenas para clientes existentes de GO e RS nas condições indicadas. Essa exceção não integra as provas.

| Requisito | Evidência no PDF | Modelo anterior | Status inicial | Alteração e limite |
|---|---|---|---|---|
| Área | NT.00020 pp. 30–31, 69 e 77 | Regra de grupo | OK | Localização em UTM 22 ou 23 ou graus decimais. Para ligação nova, inserir planta com poste, derivação, ramal e confrontações conforme desenho 1 p. 86. |
| Rede e entrada | NT.00020 pp. 45–46 e tabela 5 p. 81. NT.00001 §§6.2.1.1–3, pp. 19–20 e tabela 1 pp. 29–30 | Sem seleção regional da tabela | Ausente | Hipóteses urbanas de carga de 5,1 a 8 kW para 1P de 40 A e de 12,1 a 24 kW para 3P de 40 A. Rede 220/380 V (FN/FF). Conferir carga instalada, equipamentos e fator de potência. |
| Desenho | NT.00020 §6.3.3 e figura 5, pp. 57–58 | Universal com textos | Divergente | Fluxo vertical, medição bidirecional, D1, D2, quadro com cargas e D3, D4, inversor, D5 e gerador. A geração utiliza um inversor string. |
| Entrada e terra | NT.00001 pp. 24–27, 48, 59–60 e 73–74. NT.00020 nota 15 p. 57 | Texto genérico | Divergente | Caixa polimérica polifásica. Medidor antes de D1, proteção separada, neutro contínuo e aterrado. Definir malha e BEP com o RT. |
| Seccionamento | NT.00020 nota 16 p. 57 e tabela 7 pp. 82–83 | Sem DSV | OK | DSV recomendado e dispensado com inversor. Verificar abertura dos condutores ativos e interrupção automática. |
| Proteções | NT.00020 §§6.1.7.1–2 pp. 47–49, figura 5 e tabela 8 pp. 83–84 | Sem discriminar D1 a D5 | Divergente | D1 de ensaio, D4 da engine. D2, D3, D5, proteção das cargas e fusíveis pendentes. Conferir relatório do inversor, ajustes e aplicabilidade de 32. |
| Surtos | Figura 5, detalhe 1 e anexo III p. 9 | Sem detalhe do arranjo CC | Ausente | DPS no quadro, proteção CA e CC, detalhe em Y. Validar corrente nominal, máxima e seleção do DPS do quadro. |
| Unifilar e blocos | NT.00020 §5.14.2 d–e p. 29 e desenho 2 p. 87 | Sem blocos da norma | Ausente | Blocos de geração, proteção CC, inversor, proteção CA, medição e rede. Derivação para cargas. Levantar kW, V e A por circuito. |
| Placa | NT.00020 §6.1.9 pp. 52–53 e anexo III pp. 10–11 | Texto de alerta | Divergente | Figura 3 de 25 × 18 cm junto à medição. Policarbonato anti-UV de 2 mm, fixação mecânica. Prova em fonte substituta. Confirmar Arial Black e remissão à figura 10 antes de fabricar. |
| Formato e protocolo | NT.00020 §5.14.1 p. 28 | DXF 2010 | Divergente | DXF AC1021 para AutoCAD 2007 e PDF A3. Selo próprio. Exige assinatura do RT e até 5 MB por arquivo de projeto. |
| MT, geração sem inversor, transformador e armazenamento | NT.00020 pp. 59–60, 62–68 e 87–88 | Sem validação | N/A | Referência no caderno. Fora deste escopo de CAD. |

## Provas simuladas

| Ligação e potência | Faixa de carga da UC | Rede FN/FF | Fases | Conferência | Arquivos |
|---|---|---|---|---|---|
| Monofásico · 4.44 kWp | 5,1 a 8 kW | 220/380 V | L1-N | I por fase 18.37 A ≤ 40 A do DJ geral | [DXF](../previews/equatorial-go/individual-mono.dxf) · [PDF](../previews/equatorial-go/individual-mono.pdf) · [PNG](../previews/equatorial-go/individual-mono.png) |
| Trifásico · 11.7 kWp | 12,1 a 24 kW | 220/380 V | L1-L2-L3 | I por fase 23.02 A ≤ 40 A do DJ geral | [DXF](../previews/equatorial-go/individual-tri.dxf) · [PDF](../previews/equatorial-go/individual-tri.pdf) · [PNG](../previews/equatorial-go/individual-tri.png) |

A carga da UC é independente da potência dos módulos. O disjuntor geral precisa ser conferido em campo. A potência disponível em kW depende do fator de potência. Não foram atribuídos dados de cliente, CPF, RT, registro ou ART reais. A vigência externa e os formulários editáveis estão pendentes na [fila manual](../fila_download_manual.md).
