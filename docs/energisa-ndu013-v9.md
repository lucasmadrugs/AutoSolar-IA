# Energisa · NDU 013 v9.0

A aba Dossiê consulta o mesmo motor que autoriza a exportação. O relatório público de escopo está em `GET /api/v1/concessionarias/ESS/manifesto`. Consulte a mesma rota pela chave completa ou pela sigla de outra empresa do grupo.

## O que está disponível

O cadastro ativo inclui EAC, ERO, EMT, EMS, ETO, EPB, ESE, EMR e ESS. EPB abrange a área incorporada da antiga Borborema. A chave do projeto salvo continua intacta. Ausência, nome removido, Energisa sem unidade, EMG e ENF geram `revisao_distribuidora_pendente`. A correção é feita pela escolha explícita no cabeçalho. O filtro de empresas ativas também se aplica à biblioteca em bases que guardam registros históricos. A atualização usa o campo JSON de homologação existente.

O recorte de estudo para ESS é BT, até 75 kW, um inversor string, ligação bi ou trifásica de 220/127 V e medição direta. Conferir tensão, fases, disjuntor geral, ambiente do DPS e geração já instalada. A tela usa FN/FF. A potência disponibilizada usa a tensão da ligação da UC. Um disjuntor de 50 A numa entrada monofásica de 127 V corresponde a 6,35 kW na estimativa a fator de potência unitário. O inversor precisa ser compatível com essa tensão. Não se altera a placa nominal do equipamento para fazer a conta fechar.

Na ESS há pendência de desenho monofásico e de 254 V. Outros casos pendentes incluem inversor mono em entrada tri, microinversor, híbridos e baterias (013.21–24), redução de potência, Grid Zero (§8.9), EMUC ou agrupamento (NDU 003), MT e minigeração (NDU 015). O DXF de estudo passa por `audit()`. O carimbo é do AutoSolar. A revisão visual é o campo booleano `revisao_visual_humana` da ficha de evidência em `specs/unifilar`, fora do controle da declaração de download. O editor e a confirmação de responsabilidade não concedem aprovação.

O dossiê de estudo inclui o formulário I, o memorial II em PDF e XLSX e a compensação III em PDF, todos genéricos. A página 98 só mostra uma referência visual. Para integrar o modelo editável oficial, enviar os pares nome/conteúdo de PDF e planilha a `documents.insert_memorial`. Nomes inseguros interrompem o empacotamento. Espaços, acentos, caixa e pontuação são preservados. O ZIP lista os avisos em `00_Pendencias.txt`. Termo de paralelismo, orçamento e declarações de redução e Grid Zero estão marcados como ausentes. Nenhum desses estudos recebe o estado “Apto para protocolo”. O campo de assinatura fica reservado para o RT, sem certificado ou imagem aplicada.

## Evidência e divergências

Foram usados os [recortes ESS](../backend/assets/modelos_norma/modelo_diagrama_norma_energisa_sul_sudeste.pdf), [recortes EAC](../backend/assets/modelos_norma/modelo_diagrama_norma_energisa_ac.pdf) e o [histórico local](auditoria_unifilar/05_energisa_a.md). A numeração de páginas a seguir é da fonte original. O portal não pôde ser revalidado. A especificação separada em Markdown, o PDF integral da NDU 013 e a capa da NDU 003 não acompanharam o texto recebido.

| Referência | Decisão e ressalva |
| --- | --- |
| NDU 013 v9.0 e NDU 015 v8.0 | Inícios informados em 01/04/2026 e 25/04/2026. Os históricos das pp. 69 e 104 registram 26/10/2026. |
| NDU 001 v7.0 | Vigência informada em 01/11/2024. A auditoria registra 01/07/2024 no histórico da p. 161. |
| NDU 003 v8.1 | A tabela informada indica 01/11/2024 e a capa relatada indica fevereiro/2025. Confirmar a capa e a vigência no portal. |
| NDU 013 §7.2.6, pp. 39–40 | Acima de 10 kW de geração, a alínea (a) pede planta 013.11, a (b) diagrama e a (c) vista frontal 013.13. As notas I a IV tratam de A1, PDF, ICP do RT e geração instalada. A procuração de terceiro em cartório ou ICP fica como ressalva. A cláusula exata não consta do recorte. |
| Tabela 1, Nota I, p. 21 | 380/220 V residual em áreas do interior de MT e SE depende de aprovação prévia. ESS não consta nessa tensão. |
| §8.2, Tabelas 3–5, pp. 44–45 | ESS admite 127 V mono até 8,8 kW, 220 V bi até 17,7 kW e tri até o limite de microgeração. EAC/ERO têm 120 V mono até 7,5 kW e 240 V bi de 7,5 a 37,5 kW. O limite de 220/127 V não consta para as duas na Tabela 5. Exportação pendente nessa rede. |
| Tabelas 6–7 | A Tabela 6 cita ENF e a 3 cita EMR. Não há equivalência automática. Em 230/115 V, a 4 inclui ESS e a 7 só relaciona EMR e ESE. |
| Tabela 8 e notas, p. 46 | 254 V mono ou bi até 23 kW para EMT/ESS/ESE, embora a síntese recebida só cite MRT mono. Em 254 V as tabelas de disponibilidade e geração divergem também quanto a EMS/ESE. 440 V bi até 23 kW consta para ETO. Nota I remete à NDU 001, nota II pede alteração do padrão ao superar o limite. |
| Tabela 11, p. 57 | Confirmar o elemento de desconexão. A exigência de DSV externo em BT está sem confirmação. A chave aparece quando selecionada. |
| §11.8, p. 66 | Conferir AFCI, tensão de circuito aberto superior a 120 Vcc e corrente de curto acima de 20 A, certificação e eventual dispensa. Ver Portaria 515/2023 que altera a 140/2022, ABNT NBR 17193 e NBR IEC 62116. |
| §7.2.6(c), §11.9 e 013.13, pp. 40, 66, 83 | A remissão ao item 10.8 diverge da seção de sinalização 11.9. O desenho ilustrativo indica placa de 25 × 18 cm. PVC ou acrílico ≥ 1 mm, tinta anticorrosiva, sem adesivos ou publicidade. |

Acima de 10 kW, o módulo consulta o centroide confirmado em [Cliente e UC](mapa.md), separado do padrão de entrada. PROJ calcula o fuso pela longitude e valida as faixas UTM em SIRGAS 2000. Para o hemisfério Norte, a revisão fica pendente. A coordenada manual da ART/TRT legada só pode ser usada em prévia. Um centroide não substitui limites, logradouros, ramal, derivação, conexão e vista real do padrão. O conjunto acima de 10 kW permanece bloqueado até haver esses entregáveis. A prancha A1 do unifilar é um estudo separado.

## Próxima distribuidora

Em `backend/app/services/utility_modules`, adicionar o módulo versionado ao registro `MODULES`. Definir chaves, siglas, manifestação de escopo, tabelas, avisos, condições da entrada e catálogo de documentos. Associar a ficha de evidência e o renderer ao hash verificado. Reutilizar o controle de saída em `protocol.py` e os geradores em `documents.py`. As regras de tensão, proteção e exceções devem vir das fontes daquela distribuidora. Incluir casos de limite, fora de escopo e exportação nos testes.

A partir de `backend`, executar `python -m pytest tests/test_energisa_v9.py` com as dependências de `requirements.txt`.
