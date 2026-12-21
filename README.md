# AutoSolar IA

O AutoSolar IA ajuda integradores brasileiros a transformar uma fatura de energia em um projeto fotovoltaico. O dimensionamento, o orçamento e os documentos técnicos compartilham a configuração aplicada ao projeto.

[Executar localmente](#execução-local) · [Consultar a irradiação](#irradiação-solar-por-cep) · [Configurar equipamentos](docs/bom_equipamentos.md) · [Preparar o Supabase](docs/supabase_setup.md)

## Do cadastro ao dossiê

1. **Perfil técnico** — Cadastre a empresa, o responsável técnico, o registro profissional e a identidade visual das propostas.
2. **Novo projeto** — Importe a fatura em PDF, JPG ou PNG ou preencha os dados manualmente. Confira o consumo, a concessionária e o endereço de instalação. O endereço acompanha o de correspondência até que o integrador escolha editá-lo separadamente.
3. **Localização** — Revise o ponto de entrada e o centroide da geração no [mapa SIRGAS 2000](docs/mapa.md). Um CEP pode abranger vários imóveis.
4. **Equipamentos** — Use o modo rápido, reutilize um kit do catálogo da empresa ou abra o modo completo. Revise módulos, inversores, estrutura, proteções, cabos, aterramento, armazenamento, padrão de entrada, serviços e preços.
5. **Aplicar no Projeto & Dossiê** — Salve o dimensionamento e a lista de materiais (BOM). As simulações permanecem em rascunho até a aplicação. Erros críticos impedem a gravação da configuração.
6. **Documentos** — Confira a geração, o orçamento e as pendências técnicas antes de exportar.

## Irradiação solar por CEP

Em **Resumo → Histórico solar**, compare as médias diárias dos 12 meses em kWh/m²/dia. A tela identifica as fontes, mostra os meses de maior e menor irradiação e exibe temperaturas quando fornecidas pela NASA.

| Fonte | Como o AutoSolar usa os dados |
| --- | --- |
| Estimativa regional | Ponto de partida do projeto. Usa a média municipal cadastrada ou a referência estadual, com o perfil mensal da região. A base interna não registra a publicação original nem o período das médias. |
| [NASA POWER](https://power.larc.nasa.gov/docs/services/api/temporal/climatology/point/) | Consulta a climatologia pelas coordenadas arredondadas a três casas decimais. O backend precisa de acesso HTTPS a `power.larc.nasa.gov`. A consulta dispensa chave de API. |

O ponto confirmado da geração tem prioridade, seguido pelo padrão de entrada confirmado, pelo centro do CEP e pela referência municipal. O CEP localiza o projeto. A resolução dos dados solares depende da fonte.

- **Horizontal** mostra a série de referência. **Inclinado** estima a irradiação pela geometria da estrutura. Alternar o gráfico preserva a orientação cadastrada.
- **Aplicar ao projeto** recalcula a geração e a economia, preservando equipamentos e preços. A fonte aparece na proposta e no memorial.
- Se a conexão falhar, o painel indica o motivo. Uma série da NASA já aplicada continua disponível para o mesmo ponto. O cache de consultas fica em memória e pode reutilizar uma série válida de até 30 dias em caso de falha.

A [API autenticada](docs/mapa.md#api-autenticada) aceita `POST /api/v1/sizing/irradiation` com `{"cep":"19273-000"}` ou `{"project_id":"<id>"}`. Confira `nasa_status` e `nasa_issue` na resposta. O histórico pode retornar HTTP 200 com apenas a estimativa regional.

CRESESB/SunData e INPE/LABREN ainda não estão integrados.

## Dimensionamento e orçamento

O motor em Python verifica o arranjo de strings, a tensão corrigida pela temperatura, a ampacidade, a queda de tensão e a compatibilidade das proteções. Consulte as [premissas e limitações do dimensionamento](docs/bom_equipamentos.md).

O integrador pode cadastrar componentes e preços por empresa. Quando há itens incluídos sem preço ou o investimento é nulo, os indicadores de rentabilidade ficam pendentes. Em **Grid Zero**, a economia considera o autoconsumo simultâneo limitado ao consumo, sem presumir créditos de injeção ou despacho de bateria.

## Documentos e homologação

| Entrega | Conteúdo |
| --- | --- |
| Proposta comercial | PDF simples ou detalhado com consumo, geração, escopo, investimento e projeções financeiras conforme os dados disponíveis. |
| ART/TRT | Espelho em PDF e dados estruturados para conferência e transcrição no portal profissional. O espaço para assinatura digital não certifica o documento. |
| Diagrama unifilar | [Editor com prévia SVG e exportação DXF](docs/editor_diagrama.md), equipamentos, cabos e proteções. |
| Memorial e dossiê | Memória de cálculo, documentos de homologação e checklist. O ZIP inclui `bom_materiais.csv` e fichas técnicas disponíveis quando há BOM aplicada. Também há exportação em PDF unificado. |

O responsável técnico deve revisar os cálculos, os desenhos e as exigências vigentes da distribuidora antes do protocolo. Consulte a [auditoria das concessionárias](docs/auditoria_normas_concessionarias.md) e o [escopo da Energisa](docs/energisa-ndu013-v9.md).

## Execução local

Use Python 3.12 com `venv`, Node.js 22, npm e Bash. Para OCR em português, instale o Tesseract com o idioma `por`. A geração de PDF exige as bibliotecas nativas do WeasyPrint. O [script do ambiente de desenvolvimento](.devcontainer/setup.sh) contém a configuração para Ubuntu.

Na raiz do repositório, execute o comando abaixo. Na primeira execução, o script prepara o ambiente virtual do backend e instala as dependências ausentes.

```bash
bash start.sh
```

Abra o [frontend](http://localhost:3000) ou a [documentação interativa do FastAPI](http://localhost:8000/docs). Para trabalhar no navegador, use o [GitHub Codespaces](https://codespaces.new/lucasmadrugs/AutoSolar-IA) e selecione a branch desejada.

## Arquitetura e implantação

- **Frontend** — Next.js, TypeScript, Tailwind CSS e Lucide.
- **Backend** — FastAPI, Pydantic, SQLAlchemy, WeasyPrint, Matplotlib e ezdxf.
- **Persistência** — SQLite e arquivos privados locais para desenvolvimento. Para PostgreSQL, siga o [guia do Supabase](docs/supabase_setup.md) e confira as [políticas de isolamento por integrador](backend/migrations/sql/rls_autosolar.sql).
- **Segurança** — Autenticação por cookies HttpOnly, criptografia de dados pessoais, URLs temporárias de arquivos, trilha de auditoria e anonimização. Consulte o [guia de criptografia](docs/criptografia.md) antes de alterar chaves.

O [Dockerfile](Dockerfile) e o [render.yaml](render.yaml) permitem publicar frontend e backend juntos no [Render](https://render.com/deploy?repo=https://github.com/lucasmadrugs/AutoSolar-IA). Configure `DATABASE_URL`, `JWT_SECRET_KEY`, `LGPD_ENCRYPTION_KEY` e armazenamento persistente no servidor. Mantenha as chaves fora do Git e das variáveis públicas do frontend.

## Testes e build

Após a instalação, execute os comandos a partir da raiz. Os parênteses mantêm cada comando no diretório correto.

```bash
(cd backend && .venv/bin/python -m pytest -q)
(cd frontend && npm run lint)
(cd frontend && npx tsc --noEmit)
(cd frontend && npm run build)
```

Para incluir os testes de isolamento RLS, defina `AUTOSOLAR_TEST_POSTGRES_URL` apontando exclusivamente para um PostgreSQL descartável. Sem essa variável, os testes específicos de PostgreSQL são ignorados.
