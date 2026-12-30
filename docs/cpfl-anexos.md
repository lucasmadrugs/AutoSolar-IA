# Anexos CPFL no estudo de microgeração em BT

Os arquivos são gerados no servidor com o mesmo código para o download e o ZIP. O recorte abrange Paulista, Piratininga e Santa Cruz, UC existente com medição direta, nova UFV e um inversor string. Aceita autoconsumo local e remoto. RGE Sul continua em estudo separado. A emissão de protocolo, a assinatura humana e a confirmação de vigência do G.2 permanecem pendentes. Nenhum anexo libera a condição de apto para protocolo.

## Documentos complementares no recorte SP

Fonte conferida no [GED 15303](../backend/assets/modelos_oficiais/cpfl/ged15303-v13/GED-15303.pdf), ENER-15303-2025-RE-NOR v13.0, publicado em 22/12/2025. SHA-256 `f73816e28d8e39b06b1b6d2d7fc306c5b7a676e17178d71754a47fd50703c21f`.

- O §6.8.6, p. 12, pede certificado do fabricante do inversor com os ensaios executados. Não foi confirmada dispensa até 10 kW. O anexo segue pendente até o envio em toda a faixa. A antiga confirmação de NBR não substitui o arquivo. O envio comprova a presença do anexo e a conferência do conteúdo cabe ao responsável técnico.
- A tabela da p. 20 exige contrato ou estatuto social e ata para PJ no autoconsumo local e remoto. CPF válido dispensa esse anexo. Sem CPF/CNPJ válido, a revisão pede a identificação do titular em Cliente/UC. A procuração segue a relação entre solicitante e titular.

## Originais

Diretório [GED 15303 v13](../backend/assets/modelos_oficiais/cpfl/ged15303-v13/). A leitura compara os bytes com o SHA-256 do registro versionado antes de abrir o pacote Office. A divergência ou ausência retorna HTTP 422 com `CPFL_MODELO_INVALIDO`. Os arquivos originais não são alterados. A plataforma não executa macros.

| Anexo | Arquivo | SHA-256 |
|---|---|---|
| E | Formul_rio__Anexo_E_-_GED_15303.docx | `0d1f814c18c5cbb15d695d14b8d9b0b2679b46470e4115bb1b42285ba397a9f5` |
| F | Formul_rio_Anexo_F_-_GED_15303.xlsx | `87a64e7fd3bf00c23eee86f6bf89ae37f8554eb06d025efcdb0d87d0bf83fb32` |
| G.1 | Anexo_G.1_-_Formulário_de_Cadastro_de_Beneficiárias_participantes_do_SCEE.xlsx | `4e32a575a57cab60327560f8b84d65cd8943dfc61d65bd74c6aa87d6b43a5377` |
| G.2 | GED15303_Anexo_G.2.docx | `eb00515c7703c01d0786b3eea20cd77412982f5fe8fe5512ee23d6f5d7648767` |

## Mapa das caixas

Campos específicos de Documentos ficam em `guided_flow.module_fields["cpfl/ged-15303-v13"]`, dentro da configuração criptografada do projeto. As lacunas aparecem na lista de conferência e em `00_Pendencias.txt`. Uma resposta inválida ou ausente fica em branco ou impede o anexo quando a estrutura não permite representar os dados.

| Modelo e posição | Origem e tratamento |
|---|---|
| E 1.1 | UC canônica. Os demais itens da seção 1 descrevem documentos para ligação nova ou alteração, fora do recorte. |
| E 2.1, 2.3, 2.6 | UFV, conversor e ausência de armazenamento no recorte. Outros tipos e “Outra” ficam sem seleção. |
| E 2.2 e 2.4 | Menor potência entre CC e CA, preservando milésimos de kW. Marca, modelo integral, quantidade, tensão nominal e potência CA do dimensionamento. |
| E 2.5 | Modalidade e rateio salvos. Dados incompatíveis, geração compartilhada e múltiplas UCs fora do autoconsumo interrompem a geração. |
| E 3 | Lista impressa dos documentos exigidos, sem caixas para preencher. |
| E 4.1 a 4.4 e 4.6 | Cada escolha depende de resposta afirmativa explícita. A plataforma não declara conformidade ou veracidade em nome do solicitante. |
| E 4.5 e 6 | Dispensa 4.5.3 somente por opção explícita no autoconsumo local até 7,5 kW. As outras hipóteses não são selecionadas. Local e data só passam ao termo quando aplicável. |
| E 5 e assinatura | Solicitante canônico e seus contatos. Local e data informados em Documentos. Assinaturas sempre vazias. |
| F B4–B6, B12–B13 | Titular, CPF/CNPJ, UC, telefone e e-mail do titular. |
| F B7–B9 | Escolha de endereço do titular entre instalação e correspondência. Endereço, CEP e município vêm da fonte canônica escolhida. |
| F B10–B11 | Latitude e longitude SIRGAS 2000 confirmadas. |
| F B14–B18 | Outorga ou registro por resposta expressa. Só “SIM” habilita CEG, ato, nome da usina e ano. |
| F B21–B27 | Categoria GED 13 e ramal informados, fases do projeto, seção real, caixa ou poste, carga instalada e disjuntor salvo. A carga usa a soma de quantidade × watts das cargas canônicas completas em kW. Só pergunta o total quando não calculável. |
| F B/C/D60–69 | Situação atual sem geração apenas no enquadramento confirmado. Acréscimo e total usam quantidade, fabricante e modelo dos módulos, área real informada, quantidade, fabricante e modelo do inversor, kWp, kW e data de operação. Não usa estimativa de telhado. |
| F demais seções | Novo padrão, minigeração, armazenamento, outras fontes e equipamentos fora do recorte ficam intactos. |
| G.1 B3, A/B7–50 e C/D7–50 | UC geradora e pares UC/percentual salvos, até 88 linhas, duas casas e soma exata de 100%. Fórmula D51 preservada. |
| G.2 tabelas | Alteração posterior com beneficiárias. UC geradora e até 20 pares UC/percentual, quatro casas e soma exata de 100%. A capacidade decorre das dez linhas duplas disponíveis. |
| G.2 identificação | Titular, documento e e-mail da fonte canônica. Nome e CPF do titular pessoa física ou identificação do autorizado. Pergunta apenas o que falta. Data de emissão local, assinatura e data de recebimento vazias. Modelo v1.9 de 30/06/2023 sujeito a confirmação de vigência. |

## Prova com dados sintéticos

[Os testes](../backend/tests/test_cpfl_native.py) reabrem o XML do Word e as planilhas, comparam as partes dos pacotes, controles, estilos, mesclagens, validação estendida, fórmulas e os bytes devolvidos nas rotas. [O teste de direito de acesso](../backend/tests/test_entitlement_ledger.py) cobre recusa dos quatro editáveis, aviso no ZIP grátis e liberação com concessão. [A suíte de escopo](../backend/tests/test_scope_truth.py) simula alteração dos quatro modelos.

A conferência complementar com LibreOffice usou os mesmos originais e uma amostra de estudo. A paginação observada foi igual antes e depois em cada arquivo. A impressão de planilhas no Calc divide colunas em páginas, inclusive nos originais. Esses PDFs de conferência não integram o produto nem substituem o editável.

| Arquivo | Exemplo observado | Páginas no LibreOffice |
|---|---|---|
| E | UC 000132, 4,125 kW, Marca Dupla, SOL-5 X, Limeira e 29/12/2026 | 3 |
| F | UC 000132, Nova Solar, FV-375 Y, 4,125 kWp, 01/02/2027 | 12 |
| G.1 | 000301 e 000302 com 25,25% e 74,75%, soma de 100% | 7 |
| G.2 | As mesmas UCs com 25,2500% e 74,7500%, campo de assinatura vazio | 2 |

A abertura no Microsoft Office e o aceite da concessionária não foram verificados. O ZIP grátis continua incompleto para CPFL porque os modelos só existem em formato editável.
