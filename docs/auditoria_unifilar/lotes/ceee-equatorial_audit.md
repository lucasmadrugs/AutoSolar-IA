# CEEE Equatorial · 4B · 19/12/2026

[Modelo Norma](../../../backend/assets/modelos_norma/modelo_diagrama_norma_ceee_equatorial.pdf) · [Ficha](../../../specs/unifilar/ceee-equatorial.json) · [Placa](../previews/ceee-equatorial/placa.pdf) · [Auditoria DXF](../previews/ceee-equatorial/audit.json)

[NT.00020.EQTL rev. 07](https://al.equatorialenergia.com.br/wp-content/uploads/2026/11/NT.00020.EQTL-07-Conexao-de-Micro-e-Minigeracao-Distribuida-ao-Sistema-de-Distribuicao.pdf) · Origem Supabase · Homologação 30/10/2026 · SHA-256 `0603693227007d4677dc810d3cdd4a6500acddc278ecbcb27dfb2fc3d3f8c26b`

**Estudo de BT para revisão do responsável técnico.** Hipóteses urbanas de carga de 10,1 a 12 kW para 2P de 63 A e de 15,1 a 17 kW para 3P de 50 A. Rede 127/220 V (FN/FF). A NT.00001 remete nas pp. 19–20 à tabela 12, que na p. 54 trata de condutores e haste. O quadro municipal está na tabela 8, pp. 39–40. A prova está restrita a localidade com 127 V fase-neutro. A rede de 220 V fase-neutro requer outro estudo. A NT.00020 rev. 06 do portal estadual é anterior à edição usada. A nota 29, p. 81, admite ligação bifásica em 380/220 V apenas para clientes existentes de GO e RS nas condições indicadas. Essa exceção não integra as provas.

| Requisito | Evidência no PDF | Modelo anterior | Status inicial | Alteração e limite |
|---|---|---|---|---|
| Área | NT.00020 pp. 30–31, 69 e 77 | Regra de grupo | OK | Localização em UTM 21 ou 22 ou graus decimais. Para ligação nova, inserir planta com poste, derivação, ramal e confrontações conforme desenho 1 p. 86. |
| Rede e entrada | NT.00020 pp. 45–46 e tabela 5 p. 81. NT.00001 §§6.2.1.1–3, pp. 19–20 e tabela 2 pp. 31–32 | Sem seleção regional da tabela | Ausente | Hipóteses urbanas de carga de 10,1 a 12 kW para 2P de 63 A e de 15,1 a 17 kW para 3P de 50 A. Rede 127/220 V (FN/FF). Conferir carga instalada, equipamentos e fator de potência. |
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
| Bifásico · 4.44 kWp | 10,1 a 12 kW | 127/220 V | L1-L2 | I por fase 18.37 A ≤ 63 A do DJ geral | [DXF](../previews/ceee-equatorial/individual-bi.dxf) · [PDF](../previews/ceee-equatorial/individual-bi.pdf) · [PNG](../previews/ceee-equatorial/individual-bi.png) |
| Trifásico · 11.7 kWp | 15,1 a 17 kW | 127/220 V | L1-L2-L3 | I por fase 26.51 A ≤ 50 A do DJ geral | [DXF](../previews/ceee-equatorial/individual-tri.dxf) · [PDF](../previews/ceee-equatorial/individual-tri.pdf) · [PNG](../previews/ceee-equatorial/individual-tri.png) |

A carga da UC é independente da potência dos módulos. O disjuntor geral precisa ser conferido em campo. A potência disponível em kW depende do fator de potência. Não foram atribuídos dados de cliente, CPF, RT, registro ou ART reais. A vigência externa e os formulários editáveis estão pendentes na [fila manual](../fila_download_manual.md).
