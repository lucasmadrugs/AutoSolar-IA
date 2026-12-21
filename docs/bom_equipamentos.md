# Equipamentos e lista de materiais do AutoSolar IA

## Fluxo de trabalho

Ao abrir Equipamentos, o sistema lê a configuração aplicada ou monta uma sugestão a partir do dimensionamento anterior. Simular e restaurar uma seção só alteram o rascunho. **Aplicar no Projeto & Dossiê** recalcula no servidor, recusa erros críticos e salva a configuração, os detalhes de cálculo, os itens com preço e os totais em `projects.sizing_details.bom` (versão 1). Os campos de dimensionamento antigos continuam disponíveis. A proposta, a ART/TRT, o unifilar, o memorial e o ZIP usam esse registro. O ZIP inclui `bom_materiais.csv` em UTF-8, separado por ponto e vírgula, e os PDFs disponíveis em `datasheets/`.

**Modo rápido** mostra as principais escolhas de cada grupo. **Modo completo** permite preencher dados da ficha, métodos, correntes, distâncias e premissas. Use **Restaurar recomendação normativa** para retirar as seleções manuais da seção.

## Configurações salvas

Em **Equipamentos → Configurações salvas**, escolha o que deseja reutilizar.

- **Kits** guardam o conjunto de módulos, inversores, quantidades, ajustes, materiais e preços. Use **Salvar como kit** para registrar a seleção atual. Resolva os erros críticos antes de salvar.
- **Padrões da empresa** aplicam preferências de estrutura, proteção, materiais e serviços sobre o rascunho atual. Os modelos de geração, quantidades de módulos e inversores, metragens de cabos e condições específicas da obra são preservados. Escolha **Salvar como Padrão da Empresa** para guardar as preferências. Um nome já cadastrado permite substituir o padrão.
- **Carregar na prévia** permite conferir as mudanças. Um kit substitui as alterações pendentes. Revise os trechos, as proteções e os alertas e use **Aplicar no Projeto & Dossiê** para salvar.

## Escolha do kit em um novo projeto

Depois de informar o cliente e o consumo, escolha **Automático**, **Kits da empresa** ou **Manual**. Em **Kits da empresa**, a potência de referência vem do dimensionamento pelo consumo. Pesquise por nome, modelo ou potência e filtre por tensão e estrutura. A indicação de potência mais próxima considera a lista filtrada e prioriza kits sem conflito de fase conhecido. Confira a tensão disponível na unidade e os avisos da prévia.

Ao escolher o kit, decida entre manter os preços salvos e usar a tabela atual da empresa. Valores ausentes ficam pendentes. O resumo identifica preços parciais e só exibe retorno estimado com o orçamento completo. **Criar projeto com kit** salva os dados do cliente e a lista de materiais juntos. Se a versão, os preços ou o resultado técnico mudarem durante a revisão, confira a prévia atualizada antes de tentar novamente.

## Catálogo de kits do integrador

Em **Biblioteca → Catálogo de kits**, marque favoritos, edite ou exclua kits. **Novo kit** usa a lista de materiais do projeto selecionado ou a recomendação calculada para projetos antigos. O lápis permite substituir a composição a partir de outro projeto. Os projetos que receberam o kit conservam a versão aplicada. **Usar kit** abre a prévia em um projeto existente ou seleciona o kit no assistente de criação.

**Mais usados** ordena pelo número de projetos da empresa que guardam a referência ao kit. Simulações, reaplicações no mesmo projeto e registros anonimizados não aumentam a contagem. Projetos antigos sem referência ficam fora da contagem até que um kit seja aplicado. A troca do módulo ou inversor principal desfaz o vínculo.

O kit fixa os modelos de geração e suas quantidades, inclusive quando a seleção de origem foi automática. O motor recalcula os resultados técnicos e comerciais. O destino fornece a concessionária, as temperaturas locais, a latitude, as condições do SPDA, o curto-circuito presumido e as confirmações de segurança. Nomes, dados cadastrais, anexos e vínculos com o projeto de origem ficam fora do registro. Evite dados pessoais em campos livres.

A tabela `bom_kits` é privada por empresa, com controle de versão contra alterações concorrentes. O servidor expõe `GET` e `POST /api/v1/bom/kits`, `PATCH` e `DELETE /api/v1/bom/kits/{id}`, `GET /api/v1/bom/kits/projetos` e `POST /api/v1/bom/kits/{id}/simular`. A lista aceita `alvo_kwp` e `ligacao`. Para uma obra nova, envie os dados do local e `kit` com `id`, `versao` e `precos` a `POST /api/v1/bom/kits/prever`. Inclua a `revisao` retornada em `kit` ao chamar `POST /api/v1/projects`. Edição, exclusão e simulação exigem a versão visualizada. Em caso de conflito, a API responde com HTTP 409. Para instalações que já aplicaram a primeira versão da migration de materiais, execute o mesmo arquivo novamente para criar o catálogo de kits com RLS.

## Tabela de preços

O preço inicial é nulo. Preencha os unitários em **Materiais e preços**. O botão **Salvar preços da seção na empresa** grava as referências no catálogo da empresa. **+ Novo** permite cadastrar um componente e anexar uma ficha PDF. **Sincronizar** atualiza as referências disponíveis para a simulação. Não há cotação em tempo real. Atualizações de catálogo não reescrevem os preços aplicados nos projetos existentes.

### Importação por distribuidor ou ERP

A integração usa a sessão autenticada da empresa no FastAPI. O servidor determina o `tenant_id` pelo login. A API não aceita o identificador da empresa no corpo. Para importar preços de uma planilha ou API, o conector deve converter os registros em JSON e enviá-los para `PUT /api/v1/bom/catalogo`, em lotes de 1 a 1.000 itens por requisição.

1. Consulte `GET /api/v1/bom` para obter `categories`, `fields`, `catalog` e `presets`. Para identificar componentes calculados, use `POST /api/v1/bom/{project_id}/preview` sem corpo e leia `bom.items`.
2. Relacione a linha real do distribuidor com a especificação, a unidade e a `chave` do componente. A chave é interna. Guarde o SKU fornecido pelo distribuidor em `codigo_sku` e mantenha-o nulo se desconhecido. O nome da categoria e a subcategoria devem coincidir com a função orçada. Para insumos adicionais, use uma chave estável própria e `subcategoria` igual a `extra`.
3. Envie o registro completo. Uma chave existente na mesma empresa é atualizada. Não envie totais, URLs ou quantidades no catálogo. Use `POST /api/v1/bom/catalogo/{chave}/pdf` com o campo multipart `file` para anexar um PDF privado. O sistema não baixa URLs arbitrárias de fornecedores.

Exemplo em Python com um cliente HTTP já autenticado, uma BOM obtida na prévia e um mapa de preços unitários reais em reais por chave. Chaves ausentes no mapa permanecem inalteradas. Um valor explícito `None` remove o preço.

```python
def atualizar_precos(cliente, bom, precos_por_chave):
    campos = ("chave", "categoria", "subcategoria", "fabricante", "modelo",
              "codigo_sku", "unidade", "especificacoes_json", "certificacao_ref")
    itens = []
    for linha in bom["items"]:
        chave = linha["chave"]
        if chave not in precos_por_chave:
            continue
        item = {campo: linha[campo] for campo in campos}
        item["preco_unitario"] = precos_por_chave[chave]
        itens.append(item)
    for inicio in range(0, len(itens), 1000):
        resposta = cliente.put("/api/v1/bom/catalogo", json=itens[inicio:inicio + 1000])
        resposta.raise_for_status()
```

O contrato está em `backend/app/schemas/bom.py` e as rotas em `backend/app/api/v1/bom.py`. O catálogo admite quatro casas decimais no preço. Valores nulos são pendências e o orçamento fica parcial. Zero é um preço informado. Itens desmarcados ficam fora do custo e aparecem nas exclusões da proposta. O CSV mantém todas as linhas.

## Cálculo e limites de uso

- A soma dos subtotais incluídos usa `Decimal` e arredondamento de cada linha para centavos, com empates para cima. R$/Wp divide esse custo pela potência CC em watts. O delta compara o custo da prévia com o último custo aplicado. Sem BOM anterior não há delta.
- A margem é um acréscimo sobre o custo com BDI. Com taxas representadas como frações, o preço final é `custo × (1 + BDI) × (1 + margem) × (1 − desconto) / (1 − impostos)`. O desconto à vista da aba Proposta é uma condição de pagamento adicional.
- A distância CC é ida e volta por string. As distâncias CA são físicas, uma por trecho. A queda usa resistência e corrente de trabalho. A ampacidade considera temperatura e agrupamento. Sem ficha, a prévia de cobre usa a referência conservadora de PVC 70 °C com três condutores carregados. Isso não autoriza o uso de PVC comum em CC. Para E/F, alumínio, multiplexado ou circuitos enterrados agrupados, informe seção e Iz de referência. TCCA requer também a resistência de serviço. Confira as condições de instalação e tabelas aplicáveis com o responsável técnico.
- O plano distribui módulos por MPPT e verifica séries iguais nos paralelos, tensão a frio e corrente. Para inversores diferentes, informe o número de módulos destinado a cada modelo adicional. As saídas devem ser compatíveis. O cálculo considera fator de potência 0,99, corrente de projeto de 125%, proteção por ramal e saída comum. A mesma bitola CA é usada nos dois trechos. Coordenação, seletividade, corrente de curto e dados de placa precisam de verificação em campo.
- Inclinação e azimute afetam a estimativa pela incidência geométrica direta em dias representativos do ano. Informe latitude e perda de sombra para o local. Os quantitativos de fixação usam dimensão, vão, fileiras e comprimento comercial. O peso por área contempla os módulos. São estimativas de orçamento, sujeitas a levantamento, estudo de sombreamento e cálculo estrutural.
- O motor verifica condições específicas das normas e os requisitos cadastrados da concessionária. Alertas sobre AFCI, desligamento rápido, SPDA, DR, conectores e acesso dos bombeiros exigem revisão. A indicação de conformidade depende das informações fornecidas. A aplicação não consulta o INMETRO ao vivo nem certifica o projeto. Confira a documentação oficial, as normas vigentes e as regras locais antes de assinar.

## Banco e verificação

SQLite usa os modelos locais. Para PostgreSQL/Supabase, aplique a base `backend/migrations/sql/rls_autosolar.sql` e depois `backend/migrations/add_projeto_bom_detalhado.sql`. A segunda migration é idempotente. `bom_catalogo_itens` admite referências globais somente para leitura pelo papel da aplicação e substituições por empresa. `bom_presets` guarda padrões privados. A BOM acompanha as políticas de `projects`. Nenhuma alteração em lote de projetos antigos é necessária.

Em `backend`, execute `python -m pytest -q`. Para incluir o ensaio das políticas, defina `AUTOSOLAR_TEST_POSTGRES_URL` apontando apenas para um PostgreSQL descartável. O teste usa duas empresas e inicializa o banco duas vezes. Em `frontend`, execute `npx tsc --noEmit` e `npm run build`.
