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

## Matriz ESS-1 de evidências e comportamento · 25/12/2026

A data identifica a revisão do produto. “Síntese” designa a pesquisa de homologação fornecida pelo responsável pelo produto nesta rodada, sem nova verificação independente no portal. A pesquisa de práticas não traz texto oficial que fixe fatores de proteção. A conferência fica com o RT ou integrador autenticado.

| Regra | Fonte e versão | Confiança | Comportamento |
|---|---|---|---|
| Vigência | NDU 013 v9.0, capa com início em 01/04/2026 e ressalva do histórico p. 69 | Versão informada, revalidação externa pendente | Mostrar data e ressalva. Mudança da revisão ou dos hashes invalida artefatos e aceites anteriores |
| Potência e conexão | NDU 013 v9.0 §8.2, Tabelas 5 e 8 e notas, pp. 44–46 | Alta, conferida no recorte local | Em 127/220 V, até 8,8 kW mono e até 17,7 kW bi ou tri. Acima de 17,7 kW, somente tri até o limite de 75 kW. Em 254 V, mono/bi até 23. A potência disponibilizada sempre limita. Os limites não autorizam novos desenhos |
| Documentos | NDU 013 v9.0 §7.2.6, síntese ESS-1 e Portarias Inmetro 140/2022 e 515/2023 | Alta para a lista informada, conteúdo externo requer leitura humana | Manter ART/TRT real, modelos e INMETRO ativo. Conferir relatório em português, INMETRO/ILAC, memorial, unifilar e blocos. Confrontar potência, titular, modelos e fichas. ILAC isolado não substitui o controle existente de INMETRO |
| Prancha e assinatura | NDU 013 v9.0 §7.2.6 e notas I–IV, pp. 39–40, desenhos 013.11 e 013.13 | Alta para ICP-Brasil. Equivalência automática de gov.br sem evidência | Acima de 10 kW de geração CA, conferir A1, planta UTM, unifilar/trifilar aplicável, vista com placa e PDF assinado pelo RT. Exceção gov.br exige declaração específica e referência do aceite |
| Sinalização | NDU 013 v9.0 §11.9 e 013.13, pp. 66 e 83 | Alta para texto, material e posição. Tamanho ilustrativo | Conferir CUIDADO – RISCO DE CHOQUE ELÉTRICO – GERAÇÃO PRÓPRIA junto ao padrão/caixa, PVC ou acrílico ≥ 1 mm sem adesivo. Nenhum bloqueio por dimensão |
| Anexo III | PDF local de compensação, pacote NDU 013 v9 / 015 v8, sem revisão impressa | Alta para termos e seis linhas do formulário. Continuação sem aceite oficial comprovado | Percentuais positivos de até duas casas e soma ≤ 100%. Saldo na geradora. Conferir contratos ativos, mesma titularidade no remoto, antecedência de 30 dias para alteração e substituição do pedido anterior. Acima de seis UCs confirmar continuação |
| Portal e procuração | Síntese ESS-1, modelos locais e recorte §7.2.6 | Nome original informado. Campos, ordem e formalidades exatas sem comprovação | Preservar nomes e recuperar original se renomeado. Conferir WSGPE, poderes do procurador se aplicável, cotas, DSV e demais interpretações |
| Prazos | Síntese ESS-1, sem reconferência online | Informados, acompanhamento apenas | Triagem 5 dias úteis, orçamento 15 dias sem obra ou 30 com obra, vistoria/medição 5 úteis, pendência 3 úteis, nova vistoria até 120 dias. Sem promessa de prazo |
| gPV | Prática relatada na síntese ESS-1 e limites de ficha/BOM | Recomendação de projeto, sem fator fixado pela NDU | Por MPPT. 1,5 × Isc recomendado. Somente a faixa de 1,4 até menos de 1,5 admite conferência. Abaixo do piso técnico de 1,4 do BOM, redimensionar. O menor teto entre 2,4 × Isc, módulo e cabo protege contra sobrecorrente e não admite dispensa |
| DPS | Prática relatada na síntese ESS-1 e coordenação elétrica preexistente | Sugestão de integrador | CA Tipo II 275 Vca 10/20 kA ou variante dimensionada. CC Classe II, Ucpv ≥ Voc máxima, segundo DPS acima de 10 m. Conferir desvios e trecho longo. Permanecem os controles existentes de parâmetros, In/Imáx e 1,1 × Voc |
| Checklist | Relato de integradores, síntese ESS-1 | Sugestão | Fatura, foto do padrão, datasheets e ordem de anexação orientam a preparação. A recomendação não cria exigência documental adicional |

Na folha 24 do recorte local (p. 45 da NDU), a Tabela 5 explicita as duas faixas trifásicas. O teste de contrato lê as duas linhas e confere o hash do recorte contra o manifesto ESS. A norma integral tem SHA-256 registrado na auditoria `ed15ddaa396f4e469f37974ca8d689cee192d858ca9da927f1015daeb5363b38`. O portal retornou HTTP 403 na tentativa de revalidação. A planilha, o Anexo III e as listas têm hashes no [manifesto de arquivos](../backend/assets/modelos_oficiais/energisa/ndu013-v9_ndu015-v8/manifesto.json). Atualize a revisão da política quando mudar um critério. O sistema detecta mudanças nos insumos versionados localmente, sem monitoramento automático do portal.

A revisão final e o manifesto avaliam os mesmos itens de `ess_review.py`. O registro fica no JSON protegido do projeto e na trilha de auditoria, com item, texto, decisão, conta, data UTC, revisão e impressão dos dados. A referência do aceite gov.br fica apenas no projeto. O bloco ESS do manifesto não exporta conta nem referência. O aceite é uma declaração humana e não autentica assinatura, conteúdo externo ou protocolo. Uma pendência da revisão permite estudo quando os demais controles permitirem. A revisão não remove bloqueios independentes de aptidão, segurança, artefatos desatualizados, ART ou conferência cruzada.

## Revisão ESS-2 · 26/12/2026

**Somente estudo e revisão.** A conferência interna registra o que foi conferido e mantém os bloqueios independentes. Faltam entregáveis integralmente validados e uma verificação real de assinatura e aptidão. O ZIP, o PDF unificado e a revisão usam esse recorte. Qualquer campo enviado na configuração de uma exportação pronta, inclusive nulo, exige salvar e revisar o projeto antes de tentar novamente.

| Tema | Evidência e grau de confiança | Decisão vigente sobre a matriz ESS-1 |
| --- | --- | --- |
| Vigência | NDU 013 v9.0, arquivo integral conferido pelo SHA-256 acima. Há divergência entre a data de 01/04/2026 e o histórico de 26/10/2026 na p. 69 | Revalidação pendente mesmo após refazer os aceites do projeto. Mudança de hash ou versão invalida os recibos afetados. |
| Documentos | NDU 013 v9.0, desenhos e assinatura nas pp. 39–40, acreditação dos laboratórios na p. 49. A exigência geral de idioma não foi comprovada na camada textual do PDF fornecido | Separar o ensaio em português como critério de conferência do produto e a comprovação INMETRO ou ILAC MRA. Acima de 10 kW pedir também a prancha A1 com UTM e vista e o PDF assinado. |
| Assinatura | ICP-Brasil do RT acima de 10 kW. Exceção gov.br sujeita a aceite específico | PDF vinculado e declaração humana. O aceite excepcional requer referência. O sistema não autentica a assinatura ou a autorização. |
| Proteções | Critério técnico do produto e prática relatada, sem atribuir os fatores à NDU | Abaixo de 1,4 × Isc, redimensionar. Só a partir de 1,4 e abaixo de 1,5 cabe confirmação. O teto mais restritivo continua obrigatório. Para o DPS CC, In abaixo de 10 kA ou Imáx abaixo de 20 kA aciona conferência por comparação com a sugestão CA. O RT deve dimensionar a variante. |

O administrador da integradora registra as declarações. Não existe vínculo de conta que comprove a habilitação profissional do RT. As evidências ficam no cofre do projeto, em categorias de PDF distintas, com limite de 15 páginas e verificação de integridade por SHA-256. A categoria é informada por quem anexa. A correspondência do conteúdo com o projeto e a autenticidade exigem conferência humana. A substituição exige o hash anterior e invalida as declarações. O ZIP de estudo leva o tipo e o estado das evidências no manifesto. Os hashes desses PDFs privados, a impressão das entradas do projeto, os valores das divergências, o autor e a referência do aceite ficam fora do manifesto público. Os arquivos efetivamente incluídos no pacote continuam com SHA-256 para conferência.

A consulta e o aceite usam os metadados protegidos das evidências ESS. A montagem do manifesto do ZIP relê os arquivos e marca a declaração para revisão se a integridade falhar. Os downloads individuais ESS usam somente a configuração salva. Para mudar um dado, salvar e revisar antes de gerar novamente.

O upload faz a inspeção e a gravação no cofre antes de travar a linha do projeto. A troca compara versão, impressão do projeto, chave e hash sob a trava. O registro da substituição inclui a pendência de exclusão da chave anterior no JSON privado do projeto. Os eventos `ESS_DELETE_PENDING` e `ESS_DELETE_DONE` usam o mesmo identificador de operação. Em caso de falha do cofre, recarregar a revisão para conferir o anexo atual. O próximo envio ESS tenta limpar a pendência antes de gravar outro arquivo. A exclusão e a anonimização do projeto também tratam a fila. Não há tarefa periódica de limpeza.

Anexe os documentos aplicáveis antes de confirmar. Mudanças no perfil técnico, formulário, solicitante, rateio, vistoria, documentos e fontes versionadas exigem nova conferência. Não há migração. Os recibos anteriores ficam sujeitos à revisão ESS-2.
