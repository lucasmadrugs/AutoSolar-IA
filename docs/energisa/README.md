# AutoSolar IA | Anexos Energisa

**Entrega para revisão técnica · 21/12/2026**

A plataforma já monta o pacote de orçamento e compensação para projetos compatíveis. A prancha continua como estudo. Não há autorização automática para protocolo, assinatura, registro de ART ou envio à distribuidora.

[Revisão dos bloqueios e instruções de levantamento](revisao-bloqueios.md) · NDU 013 v9.0 e NDU 001 v7.0. A vigência dessas cópias requer confirmação.

## Como usar

1. Em Homologação, abra **Anexos da Energisa** e selecione **Modelos oficiais para revisão**. Projetos sem UC cadastrada entram nessa opção. A exportação genérica de estudo continua disponível.
2. Confira a UC e o titular. Preencha os campos do padrão, a relação de carga e as declarações. Se houver rateio, complete os dados das beneficiárias e o tipo de solicitação. Salve para reutilizar o levantamento.
3. Confira as pendências. O projeto precisa de equipamentos identificados na biblioteca e nas listas do XLSM, além de dimensionamento com as proteções correspondentes. Um equipamento ausente do catálogo bloqueia o preenchimento. Não selecione outro apenas para liberar o arquivo.
4. Na Sul-Sudeste monofásica, confirme a ficha de 127 V, refaça o dimensionamento de projetos antigos e confira a ligação 1P com neutro contínuo. Acima de 10 kW CA, confirme a entrada e o centroide em Cliente e UC, confira a coordenada da entrada no memorial e preencha o levantamento da UC em Homologação. Para o trifilar opcional, confirme com o RT o lado do disjuntor FV onde o DPS CA está ligado.
5. Baixe os itens em Arquivos ou o ZIP. Revise o PDF calculado e abra o Excel **com as macros desabilitadas**. O PDF consolidado inclui as folhas impressas. O arquivo Excel editável segue no ZIP e no download individual.

## Resultados e evidências

**325 testes aprovados** na execução final de `pytest`, incluindo os testes de regressão do backend e de auditoria unifilar. O lint e o build do frontend passaram. Os quatro DXFs da revisão e os quatro estudos anteriores reabriram sem erros no `ezdxf.audit()`. Esse resultado verifica os arquivos e os cenários testados. A aprovação técnica continua pendente.

| Prova sintética | Resultado observado |
|---|---|
| [Planilha em branco](abas-em-branco.pdf) | Dez páginas de conferência das nove abas técnicas, inclusive as duas FSA históricas e GD EXISTENTE. |
| [4,44 kWp e 4 kW](provas/bt-4kw.pdf) | Sete páginas. Solicitação, relação de carga, declarações, duas páginas do memorial, oito UCs e DU-SOLAR. |
| [13,32 kWp e 12 kW](provas/bt-12kw.pdf) | Ensaio isolado da planilha, seis páginas, sem beneficiárias. O teste integrado dessa potência é descrito abaixo. |
| [Anexo III](provas/anexo-iii.pdf) | Oito UCs de 7,25%, total de 58%. Restam 42% na geradora. Tabela em duas folhas e assinatura vazia na terceira. |
| [Prancha ESS integrada](provas/ess-projeto.pdf) e [DXF](provas/ess-projeto.dxf) | Projeto bifásico fictício do teste da API. Oito módulos, dois MPPTs, 5,40 kW de carga e 5,32 kW de demanda. Auditoria DXF sem erro. |
| [Monofásico ETO](provas/mono.pdf), [bifásico ESS](provas/bi.pdf) e [trifásico ESS](provas/tri.pdf) | Estudos A1 de referência da biblioteca. Os três DXFs reabrem com blocos por módulo, sem erros de auditoria e sem interseção dos blocos com textos. |
| [Sul-Sudeste monofásica](provas/mono-ess.pdf) e [DXF](provas/mono-ess.dxf) | Ensaio com ficha de 127 V e DPS CA no lado da rede. |
| [Unifilar de 12 kW](provas/12kw.pdf) e [DXF](provas/12kw.dxf) | Pacote integrado com 18 páginas de PDF. As três pranchas A1 ocupam as páginas 9 a 11. |
| [Planta e vista frontal](provas/entrada.pdf) e [DXF](provas/entrada.dxf) | Folha 03B com coordenadas e medidas simuladas da entrada aérea em poste auxiliar metálico. |
| [Trifilar de 12 kW](provas/trifilar.pdf) e [DXF](provas/trifilar.dxf) | Folha 03C com o DPS CA do lado do inversor, como no unifilar do mesmo projeto. |

O ensaio integrado usa uma beneficiária. A prova de oito UCs exercita separadamente a continuação do Anexo III. Os dados e as fichas de ensaio são fictícios. Os estudos de referência usam o catálogo interno da plataforma e não representam o mesmo levantamento do teste da API. Os modelos e correntes de ensaio não constituem recomendação de equipamentos.

## Conferência documental

Os hashes dos dois originais coincidem com os informados pelo integrador. A listagem de 25/04/2026 para NDU 013 v9 e NDU 015 v8 é a informada no roteiro. Não houve nova certificação online de vigência. O PDF recebido começa por “Formulario” sem acento. A entrega conserva o nome real.

O XLSM tem 117 partes, 16 abas, 7.239 fórmulas e 155 nomes definidos. O inventário indexa 286 entradas com referências diretas A1. Nomes definidos e referências dinâmicas exigem leitura das expressões e das listas em conjunto. O arquivo registra referências internas de 2022, modificação em 2023 e valor 6 em SAIDA DS2. As impressões mostram V6. Esses dados não foram corrigidos.

A análise estática do caminho iniciado pelo botão leva a SOLICITACAO. As duas FSA antigas continuam presentes. O modelo agrega dados via CONFIG e o preenchimento simultâneo duplicaria entradas. Os ensaios nas duas faixas de microgeração usaram a solicitação atual. O integrador deve confirmar se a distribuidora ainda pede alguma FSA histórica em procedimento específico.

**Conferir a potência em E19.** A solicitação usa o rótulo kWp, mas CONFIG U34 seleciona a menor potência entre módulos e inversor no caso testado. Por isso aparecem 4,00 na solicitação, 4,44 kWp nos módulos e 4 kW no inversor. O software mantém a fórmula e exibe aviso. DU-SOLAR também usa “A” em rótulos de DPS enquanto MD-SOLAR pede kA. O RT precisa confirmar a interpretação de In ou Imax. Há referências antigas de normas e páginas, inclusive a indicação de placa na página 65 do modelo. O módulo mantém o alerta sobre a sinalização na página 66 da NDU 013 v9.

## Integridade, segurança e impressão

O servidor confere os hashes antes da leitura. O preenchimento é um patch direto no ZIP OOXML. Só aceita a lista de células de entrada, rejeita fórmulas e escreve texto escapado como texto literal. A cópia mostra as folhas úteis sem exigir VBA, pede recálculo completo e desabilita a atualização ao abrir e os vínculos automáticos. Os testes comparam todas as outras partes byte a byte, inclusive o VBA, e as árvores XML das abas editadas excluindo apenas os valores das entradas permitidas.

O VBA original contém uma chamada RefreshAll. Preservar esse binário impede garantir o comportamento de uma execução voluntária posterior. O servidor não executou o VBA. A impressão usa uma cópia XLSX temporária sem VBA, conexões, consultas ou relações externas, com perfil exclusivo do LibreOffice. Os testes de conversão rodaram em contêiner sem rede. A imagem de produção precisa ser reconstruída para incluir Calc e Carlito. O comando de produção usa o conversor local. O isolamento de rede do contêiner de teste não é imposto ao servidor da aplicação.

A conversão inicial revelou resultados de fórmulas em cache e abas ocultas indevidas. Na cópia de impressão, o conversor elimina esses caches e limita as áreas de impressão às folhas aplicáveis. Conferimos os dois PDFs impressos, a continuação, o lugar da assinatura e os estudos CAD. A legenda do DPS foi deslocada para liberar o aterramento. Não foi realizado teste no Excel desktop nem comparação certificada com a impressão nativa do Excel.

## Escopo e limites

- **CAD.** A NDU 013 v9.0, §7.2.6, aceita unifilar ou trifilar. O trifilar de estudo atende à configuração de medição direta, 3F+N+PE, um inversor string, uma string por MPPT e proteções compatíveis. O RT precisa revisar circuitos, interligações de terra, proteção, cotas e selo. Não há validação geométrica universal nem emissão A3.
- **Entrada.** A exigência adicional de localização e vista frontal é aplicada acima de 10 kW CA. O estudo automático depende de levantamento válido e do padrão aéreo do desenho 18 da NDU 001. Mureta, ramal subterrâneo ou poste diferente exigem desenho específico.
- **Topologias.** A Sul-Sudeste monofásica a 127 V requer compatibilidade com a UC e a categoria. O limite de 8,8 kW pode ser reduzido pela potência disponível. Permanecem fora do fluxo automático os casos de 254 V, MT, minigeração, ampliação, transformação, EMUC, medição indireta, múltiplos inversores, microinversores, armazenamento e controle de injeção.
- **Rateio.** O PDF tem seis linhas úteis, apesar das sete informadas no roteiro. A continuação começa na sétima UC. A aceitação dessa extensão depende da Energisa. O XLSM admite dez linhas. Com mais de dez UCs, o dossiê é bloqueado sem truncar a lista. Sem rateio, o Anexo III é marcado como não aplicável. O rodapé “Página 1 de 2” foi preservado nas duas folhas originais.
- **Conferência humana.** Confirmar classe da UC, endereço estruturado e livre, dados de campo, titularidade, documentos efetivamente anexados, vigência, interpretação das correntes de DPS e assinatura ICP-Brasil. Marcar uma declaração não confirma a validade de um certificado.

## Arquivos da implementação

| Arquivos | Mudança |
|---|---|
| `backend/assets/modelos_oficiais/energisa/ndu013-v9_ndu015-v8/` | Originais imutáveis, manifesto, hashes e listas literais. |
| `scripts/energisa/inventario.py` e `provas.py` | Inspeção estática e reprodução dos ensaios de impressão e CAD. |
| `utility_modules/energisa.py` e `energisa_anexos/__init__.py` | Ligação com o módulo existente, nomes e verificação dos modelos. |
| `energisa_anexos/inputs.py` e `mapping.py` | Dados condicionais e mapa de validações por célula. |
| `energisa_anexos/workbook.py` e `printing.py` | Preenchimento OOXML e projeção para impressão. |
| `energisa_anexos/compensation.py` e `service.py` | Overlay do Anexo III, titularidade, consistência do projeto, índice e pacote. |
| `backend/app/schemas/homologation.py` e `backend/app/api/v1/homologation.py` | Tipos, armazenamento em JSON já criptografado e downloads autorizados pelo proprietário. |
| `backend/app/api/v1/projects.py` | Na troca de concessionária, desvincula declarações e documentos das beneficiárias da área anterior. |
| `backend/app/services/homologation_service.py` e `cad_service.py` | Uso do módulo na avaliação, ZIP, PDF unificado e passagem dos dados ao CAD. |
| `backend/engine/unifilar/blocks/microgeracao.py` e `overrides/energisa.py` | Extensão do quadro de strings, blocos editáveis por módulo, carga, demanda, ramal e DPS. |
| `energisa_anexos/survey.py` e `board.py` | Verificação do levantamento, planta e vista frontal da entrada. |
| `backend/engine/unifilar/overrides/energisa_trifilar.py` | Circuitos e proteções da folha 03C. |
| `frontend/src/components/homologation/EnergisaSurvey.tsx` | Levantamento de campo e vínculo com a UC. |
| `frontend/src/components/homologation/EnergisaForms.tsx` e `HomologationDossierTab.tsx` | Coleta, pendências, rateio, avisos, posição do DPS CA e seleção do trifilar e do modo de exportação. |
| `frontend/src/lib/api.ts` e `types.ts` | Tipos de arquivos e nomes originais com acentos. |
| `Dockerfile` | Dependências de impressão do LibreOffice. |
| `backend/tests/test_energisa_forms.py`, `test_energisa_boards.py` e `test_energisa_official_api.py` | Preservação, validação, PDF, isolamento do fluxo, dossiê e CAD. |

Os caminhos curtos do módulo partem de `backend/app/services/utility_modules/`. O [mapa de campos](mapeamento.md) e o [inventário](inventario.md) detalham as regras. Os ensaios de integração usam SQLite isolado, PostgreSQL de testes e projetos sintéticos. Nenhum banco de produção foi alterado.
