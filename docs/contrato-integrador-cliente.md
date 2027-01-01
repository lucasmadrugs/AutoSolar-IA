# Contrato entre integradora e cliente · modelo v1

**PENDENTE_ADVOGADO** em todo o modelo e em cada anexo. Antes de usar a minuta, o advogado da integradora ou de Lucas deve conferir a qualificação dos signatários e seus poderes, o escopo, o pagamento, as garantias, a rescisão, o tratamento de dados e o foro aplicável. A assinatura e a guarda da via assinada ficam com as partes.

## Emissão na proposta

Em **Proposta comercial → Contrato e anexos**, escolha o documento e a modalidade negociada. A tela salva a proposta antes de solicitar o PDF. Corrija no cadastro de origem qualquer pendência indicada. Revise a prévia e baixe a mesma via que conferiu.

O editor A4 e o painel de contratos compartilham o cadastro e as condições da proposta. Ao gerar uma minuta, a tela aguarda a gravação do cliente, salva a proposta e solicita a via com a revisão retornada pelo servidor. Se uma gravação falhar ou houver conflito de versão, resolva a pendência antes de emitir.

| Fonte | O que conferir |
| --- | --- |
| Perfil da integradora | Razão social, CNPJ, sede, telefone e logotipo, se habilitado. O responsável técnico não assume automaticamente a representação legal. |
| Cliente e UC | Nome, CPF ou CNPJ, endereço de instalação, endereço de correspondência quando diferente, UC e distribuidora. O CNPJ exige identificação do representante do cliente. |
| Equipamentos | Fabricante, modelo, quantidade, potência e garantias das fichas liberadas. Com bateria, vincule o modelo exato na lista e registre na proposta a garantia e os limites de operação. O backup depende de quadro EPS no projeto. |
| Proposta | Condições comerciais, serviços incluídos, exclusões, prazo, garantia de instalação, representantes, compartilhamento com fornecedores e foro. O cálculo solar acompanha as premissas e tem caráter estimativo. |

| Modalidade | Base da minuta |
| --- | --- |
| À vista | Oferta habilitada e preço após o desconto da proposta. |
| Parcelamento direto | Total confirmado, parcelas mensais sem acréscimo e primeiro vencimento. Os centavos restantes entram nas primeiras parcelas. Meses curtos usam o último dia e os demais retomam o dia combinado. |
| Banco | Total da proposta e data prevista do repasse. Taxas, CET, aprovação e vencimentos do crédito dependem da instituição indicada e do instrumento entre cliente e banco. |
| Somente serviços | Honorários definidos na proposta, com pagamento único. O cliente recebe a fatura do kit diretamente do fornecedor. |

A procuração vale pelo prazo declarado a partir da assinatura e limita os atos à UC e à distribuidora indicadas. O termo de entrega começa com todas as opções desmarcadas. O aditivo identifica a revisão da via original e exige uma mudança específica. Se preço ou prazo mudarem, preencha os novos valores. Anexe a comparação técnica se houver troca de equipamento.

Alienação fiduciária, locação de telhado, O&M de longo prazo e representação comercial ficam fora do modelo. Condições especiais, inclusive juros, entrada e multas, exigem avaliação própria. O sistema não determina a adequação jurídica do texto livre.

## Rastreabilidade e proteção de dados

A rota `POST /api/v1/projects/{id}/proposal/{kind}/pdf` aceita `contract`, `mandate`, `delivery` ou `amendment`. O corpo contém apenas `project_versao` e a opção booleana `remove_warning`. Uma revisão desatualizada retorna 409. Dados obrigatórios ausentes retornam 422. O servidor usa a proposta salva e o perfil da empresa autenticada.

O aviso volta a cada emissão. A retirada vale para uma via e deixa o marcador **PENDENTE_ADVOGADO** em todas as páginas. A auditoria vincula usuário, projeto, código, revisão, tipo de documento, versão do modelo, opção de retirada e SHA-256 do PDF emitido. O registro de emissão não comprova assinatura nem revisão jurídica. Preserve a via conferida, pois uma nova emissão pode refletir alterações no cadastro ou no catálogo.

As condições ficam no JSON cifrado do projeto e da proposta. A anonimização do cliente remove o bloco contratual das duas cópias. A rota de emissão não armazena o PDF. Cópias já baixadas devem ser administradas pela integradora.

## Padrão visual inspirado na ABNT

Contrato, procuração, termo de entrega e aditivo usam papel A4 branco nos dois temas. As margens superior e esquerda medem 3 cm e as demais, 2 cm. O corpo usa 12 pt, entrelinha 1,5 e recuo inicial de 1,25 cm em texto corrido. As notas usam 10 pt. Os títulos de seção são numerados e destacados. A primeira folha entra na contagem e a numeração aparece no alto à direita a partir da segunda.

O CSS solicita Times New Roman primeiro. No ambiente de geração do exemplo, o WeasyPrint incorporou **Liberation Serif** regular e negrito, como confirma `pdffonts`. A referência é visual e não atesta conformidade integral com a NBR 14724. Essa folha de estilo se aplica apenas às quatro minutas.

O contrato e o termo de entrega são documentos independentes. Em cada um, o texto chama a **Tabela 1 — Equipamentos do sistema** antes dos dados. O título fica acima e a fonte, em 10 pt, abaixo. A tabela usa três linhas horizontais, no topo, sob o cabeçalho e na base, com as laterais abertas. A fonte identifica o projeto e as fichas técnicas do catálogo. Quando há bateria, inclui também a proposta comercial, que informa o prazo de garantia. A procuração e o aditivo não têm tabelas, quadros ou figuras.

## Exemplo fictício

[Contrato](evidencias/contrato/contrato-ficticio.pdf) · [Termo de entrega](evidencias/contrato/entrega-ficticia.pdf) · [Tema claro](evidencias/contrato/light.png) · [Tema escuro](evidencias/contrato/dark.png)

O exemplo usa dados sintéticos do teste de PDF. As capturas usam o componente real da proposta em Chromium local com respostas simuladas. O teste visual de papel renderiza todas as páginas com Poppler. A extração automática confere os textos e a estrutura marcada do arquivo.
