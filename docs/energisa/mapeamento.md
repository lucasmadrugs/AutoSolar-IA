# Mapa de preenchimento dos modelos Energisa

O [inventário](inventario.md) é do par de arquivos recebidos. A referência executável está em [mapping.py](../../backend/app/services/utility_modules/energisa_anexos/mapping.py), com a lista fechada de endereços em [workbook.py](../../backend/app/services/utility_modules/energisa_anexos/workbook.py). A ordem dos valores nas colunas abaixo é a ordem dos endereços. Os valores de lista, inclusive espaços, estão em `listas.json.gz` junto ao manifesto do modelo.

O integrador pode salvar rascunhos. A ausência de dado obrigatório vira pendência na avaliação e bloqueia a geração oficial com HTTP 422. O preenchimento só usa as linhas existentes, sem inserir colunas, desenhos ou fórmulas. Valores opcionais ficam vazios quando ausentes. Não há substituição automática de equipamento.

## SOLICITACAO

| Célula | Rótulo | Origem e formato | Critério de preenchimento |
|---|---|---|---|
| C7 | Código do cliente | UC do dossiê como texto | Código numérico sem prefixo e dígito conforme ajuda do Excel, ou opção literal UC NOVA. Rateio exige UC numérica. |
| I7 | Classe | Classe do dossiê | B1 residencial, B2 rural, B3 comercial ou industrial, B4 poder público ou serviço público. Conferir a classe com a fatura. |
| C8, C13 | Titular, CNPJ/CPF | Nome e documento do cliente no projeto | Obrigatórios. Documento numérico com dígitos verificadores, incluindo zeros iniciais. |
| C9, C10, E10 | Logradouro, número, bairro | Endereço estruturado da UC | Obrigatórios. O modelo exige número inteiro. Conferir com o endereço livre do projeto. |
| I10, I11 | UF, cidade | UF e município do padrão | Lista interna da UF e verificação da sigla resultante de CONFIG K20, inclusive exceções. |
| K10 | CEP | CEP sem pontuação | Oito dígitos. |
| C11, C12, I12 | E-mail, telefone, celular | Contatos do titular | E-mail e DDD obrigatórios. |
| D15 | Potência instalada | Soma de quantidade × W por carga, dividida por 1.000 | kW de carga, conforme o quadro de vistoria. |
| J15, D16, D17 | Tensão, conexão, ramal | Rede do dossiê, conexão do projeto e ramal vistoriado | Lista da sigla, número de fases e AÉREO ou SUBTERRÂNEO. |
| D20, H20 | Fonte e tipo | Fotovoltaica com inversor | Somente projeto fotovoltaico compatível. Usar os literais da lista, inclusive espaço final de H20. |
| D26, C27, G27 | Cliente/procurador legal, telefone, e-mail | Identificação explícita do solicitante | A ajuda de D26 distingue documentos de cliente e de procurador. Não assumir automaticamente que é o RT. |
| E19, D22, D23, G23, D24, G24 | Potência e contatos da Energisa | Fórmulas originais | Somente leitura. E19 consulta CONFIG U34. |
| B29 | Assinatura | Nenhum dado digital | Deixar para assinatura. |

## RELACAO DE CARGA e FORMULARIO

| Intervalo | Rótulo | Origem | Critério |
|---|---|---|---|
| B16:B35, C16:C35, F16:F35, H16:H35 | Quantidade, equipamento, W unitários, fator de demanda | Cargas levantadas pelo integrador | Uma a vinte linhas, quantidade inteira e potência positivas, fator de 0 a 1. |
| G16:G36, J16:K36 | Potência total, demanda | Fórmulas do arquivo | Não preencher. A prancha usa as mesmas quantidades, potências e fatores. |
| K6:K15, K17:K27 | Documentação pessoal e técnica | Marcação do integrador, identificada pelo número da linha | X apenas quando confirmado. O texto integral de cada item aparece na interface. |
| K29 | Vistoria após aprovação | Escolha explícita | SIM ou NÃO com a grafia e os espaços do arquivo. |
| K30, K31 | Renúncia e entrega de contratos/pagamento | Opção do solicitante | X somente se escolhido. |
| K32 | Declaração de atendimento | Confirmação expressa | Obrigatória. Nenhuma assinatura é simulada. |

A validação do produto pede confirmação de K6, K7 ou K8 conforme o documento, K9, K10, K17, K19, K20, K21 e K32. A inclusão de beneficiárias pede K22. A geração compartilhada e as múltiplas unidades pedem K23. Essa política de conferência não comprova que os anexos citados foram enviados à Energisa. A linha K22 é classificada como opcional na planilha.

## MD-SOLAR

| Célula | Rótulo | Origem e formato | Critério |
|---|---|---|---|
| B15, D15 | Disjuntor geral, fator de potência | Entrada declarada em A e FP da instalação | Disjuntor informado e FP positivo até 1. |
| G15, G17 | Demanda contratada da carga e da geração | Contratos em kW, se existentes | Opcionais em BT. A ajuda aceita vazio ou zero na ausência de demanda contratada. Não usar a demanda calculada das cargas como contratada. |
| B17 | Modalidade | Compensação local, autoconsumo remoto, múltiplas UCs ou geração compartilhada | Lista exata. A opção remota tem espaço inicial. EMUC continua sujeita ao bloqueio do módulo. |
| E17 | Número de hastes | Lista de materiais dimensionada | Conferir o aterramento. |
| I16, K16 | DPS CA e CC | Correntes de descarga da lista de materiais em kA | O RT indica se deve ser usado In ou Imax. Não inferir pelo rótulo. |
| J16, L16 | Disjuntor CA, CC | Correntes da engine e da lista de materiais | Bloquear ausência, sem criar equipamento fictício. |
| F19, H19, J19 | Fuso, X e Y | Coordenadas medidas do padrão, WGS 84 para SIRGAS 2000 UTM Sul | Fuso e faixa conforme a lista 18K a 25K, metros arredondados. Só aceitar coordenadas representáveis. Não usar centroide municipal. |
| B22, C22 | Tensão e cabos por fase | BT do projeto e condutores levantados | BAIXA e 1 ou 2 cabos. |
| E22, F22, G22 | Fase, neutro, terra | Bitolas medidas do padrão em mm² | Inteiros positivos. Não reutilizar a bitola do circuito FV como padrão de entrada. |
| H22, I22, J22, K22 | GD já instalada, mês, ano, zona | Informação do dossiê, previsão e ambiente da entrada | Listas originais, anos de 2023 a 2027. |
| C31, D31, G31 | Quantidade, fabricante e modelo de módulo | Projeto e ficha vinculada | Correspondência única com a lista da sigla, mantendo códigos do catálogo. |
| J31, K31 | Área total e potência unitária | Dimensões do módulo × quantidade ou área declarada se faltam dimensões, e Wp / 1.000 | m² e kW por módulo. Conferir total CC. |
| C46, D46, G46 | Quantidade, fabricante e modelo de inversor | Dimensionamento e ficha vinculada | Um inversor string do catálogo. |
| J46, L46 | Potência e tensão nominais | Projeto e dimensionamento | kW e V. |
| J58, J61 | Acoplamento e transformador exclusivo | Declarações sobre a instalação | Aceitar NÃO apenas no escopo sem transformador. |
| J59, J62, D17 | Potências de transformadores | Fora do escopo | Não preencher. Casos aplicáveis bloqueados. |

## UCs e Anexo III

| Campo | Origem | Validação e destino |
|---|---|---|
| Beneficiárias | Rateio do projeto | UC em B, titular em C, documento em F, endereço em H e percentual em K nas linhas 15 a 24 da planilha. |
| Solicitação e geradora | Tipo de pedido e UC | Um X na opção escolhida e código na linha da primeira página. |
| Tabela | Mesmos dados de rateio | Seis linhas úteis. Bordas verticais em 48, 114, 238,61, 336,43, 512,86 e 554,86 pt. As coordenadas completas estão em [compensation.py](../../backend/app/services/utility_modules/energisa_anexos/compensation.py). |
| Titular, CPF ou CNPJ | Cadastro do projeto | Tabela da página final. Preencher apenas a coluna correspondente. |
| Telefones | Residencial e comercial do titular | Residencial obrigatório, comercial quando disponível. Celular permanece no Excel. |
| Cidade, dia, mês e ano | Local e data declarados | Mês por extenso. Linha de assinatura vazia. |

A validação usa soma decimal de até 100%, com até duas casas por beneficiária. O resíduo fica na UC geradora. UC repetida ou igual à geradora é recusada. Autoconsumo remoto exige CPF idêntico ou a mesma raiz de CNPJ. Na geração compartilhada e em múltiplas UCs, exigir a confirmação do instrumento jurídico. A área comum de concessão depende da declaração do integrador.

A aba DU-SOLAR é calculada. GD EXISTENTE, as duas FSA antigas, as listas, a configuração e os textos normativos não recebem entradas. Ampliações com geração anterior permanecem bloqueadas.
