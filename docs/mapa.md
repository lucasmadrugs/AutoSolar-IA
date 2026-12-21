# Mapa residencial e SIRGAS 2000

## Piloto sem cobrança por consulta

O piloto funciona sem cartão, chave de mapa, conta de geocodificação ou assinatura. A leitura da fatura usa o servidor do AutoSolar. A busca de CEP, a verificação municipal e os cálculos usam arquivos locais. Não há troca automática para uma API paga quando um serviço falha.

Para testar em máquina própria, mantenha a configuração local do aplicativo com SQLite ou PostgreSQL local e `STORAGE_BACKEND=local_private`. Os dois índices ocupam cerca de 21 MiB juntos e já acompanham o código. Não é necessário importar dados no Supabase nem rodar uma migration. Em uma instalação hospedada, CPU, armazenamento privado das faturas, tráfego e banco continuam sujeitos às condições da infraestrutura contratada. O mapa offline ainda requer acesso à aplicação e ao seu backend.

## Como conferir uma instalação

1. Em **Novo Projeto**, autorize a leitura e carregue a fatura. Um PDF com texto é lido com pypdf. Fotos usam Tesseract quando disponível. Se o arquivo for ilegível ou um PDF digitalizado sem texto, preencha manualmente. A rota de leitura força processamento local mesmo que exista uma chave de IA configurada.
2. A instalação e a correspondência ficam ligadas por padrão. Se os dois endereços estiverem identificados e forem diferentes, confira os campos separados. Para mudar só a instalação, desmarque **Mesmo endereço de correspondência** antes de editar. O campo de correspondência preserva o endereço anterior.
3. A busca tenta o CEP e, quando possível, o logradouro com município e UF. Um CEP identifica uma área. O número do imóvel não é interpolado. Uma rua pode ter vários resultados. Em áreas rurais, condomínios, bairros novos ou sem numeração, use o GPS no local, posicione o pino ou informe coordenadas levantadas em SIRGAS 2000.
4. Confira o **Padrão de entrada** e confirme. O orçamento pode ser criado sem esta etapa. No projeto salvo, abra **Cliente e UC** ou clique no endereço do cabeçalho. Ali é possível ler outra fatura, anexá-la ao salvar, revisar a UC, retirar a confirmação e marcar o **Centroide da geração** separadamente.
5. Ao mudar endereço da instalação ou número da UC, confirme novamente os pontos. Mudar somente a correspondência preserva a localização. A referência municipal sozinha é insuficiente. A precisão numérica do GPS só aparece quando o aparelho a fornece.

## Serviços e licenças

| Função | Fonte e termos | Uso e limites |
| --- | --- | --- |
| Mapa interativo | [Leaflet](https://github.com/Leaflet/Leaflet/blob/main/LICENSE) · BSD-2-Clause | Biblioteca instalada no frontend, sem cobrança ou cota por abertura. |
| Endereços | [IBGE/CNEFE](https://www.ibge.gov.br/estatisticas/sociais/populacao/38734-cadastro-nacional-de-enderecos-para-fins-estatisticos.html) e [CEP Aberto](https://www.cepaberto.com/) · base derivada [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1.0/) | Busca local sem API externa. Os 931.499 registros são agregados por CEP. Os centros calculados não representam a posição oficial do medidor. |
| Mapa offline e croqui | [geodata-br](https://github.com/tbrugz/geodata-br) · CC0 e [municipios-brasileiros](https://github.com/kelvins/municipios-brasileiros) · MIT | 5.571 referências municipais, 5.564 com contorno simplificado. Atualizações e divisas requerem verificação. Os pontos rotulados no mapa são centros de CEP, sem traçado viário. |
| Ruas | [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) · [política de mosaicos](https://operations.osmfoundation.org/policies/tiles/) | Navegação interativa de baixo volume. Atribuição visível, origem HTTP e cache normal do navegador. Sem coleta em massa, pré-carregamento de regiões ou inclusão de imagens em PDF. A disponibilidade é comunitária. Reavaliar a hospedagem dos mosaicos antes de ampliar o volume. |
| Satélite regional | [ESA WorldCover / Terrascope](https://esa-worldcover.org/en/data-access) · [CC BY 4.0](https://github.com/awslabs/open-data-registry/blob/main/datasets/esa-worldcover-vito.yaml) | [Sentinel-2 em cores naturais de 2021](https://github.com/ESA-APEx/apex_geospatial_explorer_configs/blob/main/weed/config.json), 10 m por pixel. Serve para orientar a busca. Não permite identificar com segurança o medidor ou os limites de um telhado. |
| Detalhes aéreos | [Mosaico OpenAerialMap / HOT](https://github.com/hotosm/openaerialmap/blob/main/docs/usage/using-imagery.md) · [Open Imagery Network](https://github.com/hotosm/openaerialmap.org/blob/master/app/about/index.html#L123-L124) · CC BY 4.0 | Sobreposição a partir do zoom 14. A data e a resolução variam e o mosaico não as identifica por cena. Confira a posição em campo. |
| Imagem própria | [GeoTIFF.js](https://github.com/geotiffjs/geotiff.js) · MIT | Processamento no navegador. O integrador precisa ter direito de usar a imagem. O arquivo não é enviado, persistido ou incorporado ao dossiê. |

Os avisos das bibliotecas e bases estão em [mapa-licencas.txt](../frontend/public/mapa-licencas.txt). Os mapas online podem revelar o IP do navegador e a região exibida. As ruas carregam na abertura do mapa. Ao escolher **Satélite e aéreas**, o navegador solicita somente mosaicos da área exibida. As requisições não incluem a fatura, o nome, o CPF, a UC ou o texto do endereço. O [Nominatim público](https://operations.osmfoundation.org/policies/nominatim/) não recebe consultas residenciais. O botão opcional de [Google Maps](https://developers.google.com/maps/documentation/urls/get-started) abre uma página externa de satélite centralizada nas coordenadas do pino. Essas coordenadas são compartilhadas com o Google ao abrir o link. Não há integração com uma API paga nem incorporação dessas imagens nos documentos.

### Diagnóstico das imagens

- A aba usa o [WMS Terrascope](https://services.terrascope.be/wms/v2?SERVICE=WMS&REQUEST=GetCapabilities) com a camada de cores naturais `WORLDCOVER_2021_S2_TCC` em EPSG 3857 e o mosaico XYZ `global.imagery.hotosm.org`, que pode redirecionar para `tiles.imagery.hotosm.org`. Os dois serviços são públicos, sem chave no aplicativo, sem garantia de cobertura ou disponibilidade. A licença dos dados não garante acesso ilimitado à infraestrutura.
- A [documentação do HOT](https://github.com/hotosm/openaerialmap/blob/main/docs/usage/using-imagery.md) indica que `tiles.openaerialmap.org` está obsoleto e aponta um problema de CORS nos redirecionamentos. O mapa deixou de depender do catálogo legado `/meta`. Nos níveis 0–13 o HOT mostra uma grade de contagem, portanto o aplicativo solicita apenas a camada regional nesses níveis.
- Se o centro do mosaico aéreo estiver transparente ou falhar, a referência regional continua visível. Se nenhuma fonte atender ao centro da tela, o mapa tenta voltar às ruas e, em seguida, à base local. O pino e o status de confirmação permanecem inalterados. Uma nova seleção de **Satélite e aéreas** tenta novamente. Se houver bloqueio de rede, verifique os domínios de imagens no navegador do integrador.
- Para testar a troca de camadas sem acessar provedores, inicie o frontend em modo de produção local e rode `python scripts/verificar_satelite.py 3000` com a porta correspondente, Playwright, Chromium e Pillow. A simulação cobre imagens opacas, transparência, perda de cada serviço, zoom e fallback em duas larguras. A confirmação da cobertura real exige um teste online.

Quando faltam imagens, o integrador pode abrir um recorte GeoTIFF RGB de 8 bits, orientado ao norte, EPSG 4326 ou 4674, de até 64 MiB, 25 megapixels e 0,2° por eixo. A resolução de exibição é limitada a 2.048 pixels no lado maior. Uma fonte de contexto é o [CBERS-4A WPM do INPE](https://github.com/brazil-data-cube/metadata/blob/master/cbers/cb4a/cb4a-wpm-pca-fused.json#L2-L33) com 2 m por pixel, sob CC BY 4.0. Essa resolução é insuficiente para inferir a posição do medidor. Para uso técnico, confira o levantamento de campo e o alinhamento.

## Coordenadas e documentos

- `app/services/location.py` recebe WGS 84 do mapa/GPS ou SIRGAS 2000 digitado. O backend usa pyproj com longitude primeiro e sem transformação genérica aproximada, de EPSG 4326 para 4674. A projeção Web Mercator é usada para exibição. As casas decimais impressas não medem a precisão em campo.
- O fuso é `floor((longitude + 180) / 6) + 1`. A tabela EPSG usa 31978–31985 no Sul e 31972–31976 no Norte, considerando a linha do Equador como Norte. A saída inclui graus decimais, graus/minutos/segundos e UTM com seis casas em metros. A conversão cobre território brasileiro ao norte do Equador. A exigência de revisão da Energisa nesses casos fica ativa.
- As distâncias usam a geodésica GRS80. Uma diferença superior a 1 km do centro do CEP gera um aviso de triagem. Divergências de município, UF ou malha exigem justificativa e mantêm a revisão pendente. O limite de 100 m da Cemig depende de referência cadastral válida, ainda indisponível. O sistema deixa a checagem pendente. A máscara específica do portal Elektro/Neoenergia também requer validação.
- O registro `localizacao_v1` fica no JSON criptografado de homologação do próprio projeto, sujeito às regras de integrador e RLS existentes. Inclui versão, endereço, UC, origem, precisão disponível, confirmação, usuário e data UTC por finalidade. A API rejeita versões antigas e a anonimização elimina as posições. As buscas usam POST autenticado sem cache e sem coordenadas na URL.
- ART, memorial e formulários usam o padrão confirmado. A estimativa antiga de cidade permanece restrita à prévia. O unifilar DXF recebe metadados por ponto. O ZIP pode incluir `Localizacao_SIRGAS2000_Estudo.dxf`, auditado com ezdxf. O croqui municipal do memorial usa o contorno local com norte e escala. Não há ruas, lotes ou ramais fictícios nem cópia dos mosaicos online.
- Na Energisa acima de 10 kW, o centroide precisa de confirmação própria. A planta UTM 013.11, o levantamento dos limites e do ramal, a vista 013.13, a revisão da prancha A1 e a assinatura do RT continuam pendentes quando aplicáveis. O croqui municipal serve para estudo.

## Atualização e distribuição das bases

O download público em `/api/v1/extraction/reference/ceps.zip` oferece exclusivamente o índice derivado sob ODbL 1.0 com o aviso de origem. Mantenha essa oferta, o crédito e o compartilhamento sob a mesma licença ao publicar uma versão derivada. Não acrescente dados de projetos ao índice.

- IBGE. Censo Demográfico 2022: Cadastro Nacional de Endereços para Fins Estatísticos (CNEFE). Rio de Janeiro: IBGE, 2024.
- Mucelli Rezende Oliveira, Eduardo. CEP Aberto. 2014. https://www.cepaberto.com/. Dump de 17/11/2026, segundo o aviso da fonte.
- IBGE / geodata-br, limites simplificados. Kelvin S. do Prado, municípios e coordenadas de referência.

Para reconstruir os arquivos, faça checkout das versões de [geodata-br](https://github.com/tbrugz/geodata-br/tree/56dca53e56a8082a2d388c9b7f0464c708f6e5d9), [municipios-brasileiros](https://github.com/kelvins/municipios-brasileiros/tree/503e2f70bbf1b4b7ec0b1f68b09086ccc38fe861) e [cep-geodata-br](https://github.com/edumartinsrib/cep-geodata-br/tree/0eb492b5c1211d1f5a0595d3e32ae95115a73387). Passe os diretórios nessa ordem ao gerador na raiz do projeto.

```sh
python backend/scripts/build_geo.py ../geodata-br ../municipios-brasileiros ../cep-geodata-br
sha256sum backend/assets/geo/*.zip
```

O script filtra os CEPs com precisão `cnefe_cep` e código municipal, agrupa por prefixo e arredonda os vértices da malha a cinco casas. Reinicie a API para recarregar índices após uma troca. Em atualizações, confira o aviso de licença, totais, integridade dos ZIPs e casos de regressão.

| Arquivo distribuído | SHA-256 |
| --- | --- |
| ceps.zip | `d98a73601208f31c32630e402db47ee5f2697061c20732ae5c0d4724fb3132ed` |
| municipios.zip | `dc9c4a66a7400973b15c27563ccd374c54bf9166f82110ed5ccf7af756dc7203` |

## Verificação local

Em `backend`, execute `python -m pytest tests/test_location.py -q` e a suíte completa com PostgreSQL descartável para os testes de RLS. Em `frontend`, rode `npm ci`, `npm run build`, `npx tsc --noEmit` e `npm run lint`.

No navegador, confira o PDF residencial de demonstração, endereço ambíguo sem CEP, correção do pino, persistência após recarregar e invalidação por endereço ou UC. Bloqueie as imagens externas para verificar a camada offline. Use uma imagem de teste georreferenciada e resposta simulada do acervo aéreo para uma verificação reproduzível sem depender dos provedores.

## Irradiação no orçamento

Em **Resumo → Histórico solar**, consulte as médias mensais de irradiação diária em kWh/m²/dia. O projeto começa com a estimativa regional existente. O botão **Aplicar ao projeto** salva a fonte escolhida, recalcula a geração e a economia e mantém os equipamentos e preços. O plano inclinado da visualização usa a inclinação e o azimute cadastrados em **Equipamentos → Estrutura**. Alternar o gráfico para horizontal não altera o telhado.

A localização segue esta ordem de preferência.

1. Centroide confirmado da geração ou, na ausência dele, padrão de entrada confirmado.
2. Coordenadas aproximadas do CEP na base local.
3. Referência municipal, quando o município for inequívoco. Sem coordenadas, usa-se apenas a estimativa estadual.

A estimativa regional distribui a média histórica cadastrada para a cidade ou UF pelos 12 meses com os fatores sazonais do sistema. A normalização considera a duração de cada mês em um ano de 365 dias. Um CEP pode cobrir uma área extensa. Antes da proposta definitiva, confira divergências entre o CEP e a cidade e confirme a instalação no mapa.

O bloco **Fontes dos dados** distingue a localização da origem da irradiação. Em Rosana/SP, por exemplo, o CEP 19273-000 localiza o ponto. A estimativa interna usa a referência estadual de São Paulo de 4,96 kWh/m²/dia e o perfil do Sudeste. Em Campinas/SP, a base tem uma referência municipal de 5,04 kWh/m²/dia. Os valores e os fatores mensais estão em `STATE_SOLAR_DATA`, `CITY_SOLAR_OVERRIDES` e `REGIONAL_SEASONALITY` do [serviço de irradiação](../backend/app/services/irradiation.py). A base interna não documenta a publicação de origem nem o período das médias. Não as atribua ao CRESESB, à NASA ou a uma medição no imóvel.

A consulta externa usa a [API de climatologia mensal do NASA POWER](https://power.larc.nasa.gov/docs/services/api/temporal/climatology/point/) com a comunidade RE. O backend envia somente latitude e longitude arredondadas a três casas decimais e parâmetros públicos. A integração não exige chave. Para a consulta ao vivo, o servidor precisa de saída HTTPS para `power.larc.nasa.gov`. A resposta é uma climatologia em grade. A resolução espacial é a da fonte, independentemente da precisão do pino.

- A série `ALLSKY_SFC_SW_DWN` é horizontal e precisa conter os 12 meses válidos na unidade esperada. Temperaturas do ar `T2M` são opcionais. Elas não substituem as temperaturas de projeto para verificação elétrica.
- O gráfico inclinado é uma estimativa geométrica mensal de incidência direta. Não separa componentes difusa e refletida. O cálculo aplica a inclinação uma vez, seguida de sombreamento, ganho bifacial e desempenho.
- A API aceita energia diária em kWh, Wh ou MJ por m² e converte para kWh/m²/dia. Descarta séries incompletas, valores inválidos ou unidades desconhecidas. Em caso de timeout ou HTTP 422, 502, 503 ou 504 sem `Retry-After`, tenta uma vez sem a temperatura. O bloqueio pelo proxy, a falta de coordenadas, a limitação de requisições e os erros de formato têm mensagens distintas.
- O cache em memória mantém até 512 pontos por processo. A primeira consulta de cada dia UTC atualiza a série. Em caso de falha, uma consulta anterior com até 30 dias pode ser exibida com data e aviso para o mesmo ponto. **Tentar novamente** refaz a consulta. O link **NASA POWER** abre o JSON oficial para as coordenadas arredondadas e compartilha também o IP do navegador com o provedor. O período da série, quando informado no cabeçalho da API, é independente da data da consulta.
- Ao aplicar a série, os 12 meses ficam em `homologation_config.irradiacao_v1` do projeto, com a criptografia e o isolamento já existentes. O histórico identifica a série salva e a usa sem nova consulta. Uma mudança de coordenadas invalida o uso da série anterior. Não é necessária migração.
- Em Grid Zero, só entra na economia a parcela simultânea limitada ao consumo. Não são presumidos créditos, injeção nem despacho de bateria. O cálculo de rentabilidade fica pendente enquanto houver itens incluídos sem preço ou o investimento for nulo.

### API autenticada

Use `POST /api/v1/sizing/irradiation` com um único identificador. Para consultar o CEP de Rosana/SP, envie `{"cep":"19273-000"}`. Para comparar as bases com a orientação de um projeto, envie `{"project_id":"<id>"}`. A consulta retorna `regional`, `nasa` (opcional), `origin`, `active`, `warnings` e a revisão de cada série. O cliente não envia valores de irradiação.

Os campos `regional_scope`, `regional_area` e `region` descrevem a base da estimativa. A resposta separa `nasa_status` (`fetched`, `cached`, `previous`, `saved`, `no_point`, `error`), `nasa_issue`, `nasa_period`, `nasa_queried_on` e `nasa_url`. Um HTTP 200 do histórico pode conter apenas a estimativa interna. Para validar uma consulta externa, confira se os 12 valores e a unidade são válidos no JSON do provedor e se o histórico retorna a série com `nasa_status=fetched` em um processo novo.

Aplique a revisão da consulta do projeto com `PATCH /api/v1/projects/<id>` e `{"irradiation":{"source":"nasa","revision":"<revisão recebida>"}}`. Use `regional` para voltar à estimativa local. Uma divergência de série ou de ponto entre prévia e aplicação retorna HTTP 409. Consulte novamente antes de aplicar.
