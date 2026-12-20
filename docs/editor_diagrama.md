# Prancheta modular de diagramas

Na aba **Diagramas**, escolha o modelo, a folha e o modo. Clique em **Editar Diagrama** na barra do visualizador. Selecione uma região pelo desenho ou pela lista. Os sinais de adição indicam as inserções disponíveis. O controle **Inserções** oculta esses sinais. Para mover uma prancha ampliada, arraste o desenho.

**Salvar revisão** grava os ajustes da variante exibida. **Restaurar modelo** prepara uma revisão sem ajustes. A partir da segunda revisão, use **Histórico** para carregar uma versão anterior como rascunho. Fechar sem salvar descarta o rascunho após confirmação.

## Escopo e regras

- Os ajustes gráficos pertencem ao projeto, à empresa e à variante de desenho. A variante distingue o modelo, a folha, a orientação, o carimbo, a origem, a ligação e a configuração de blocos. A mudança de variante preserva as revisões da anterior.
- Os campos textuais alteram a representação no desenho. Os valores de cálculo e os equipamentos continuam vinculados ao projeto. Com a BOM aplicada, a configuração da string box CC e da seccionadora CA continua na aba **Equipamentos**.
- A origem informa a evidência do modelo de partida. Uma personalização requer revisão do responsável técnico, especialmente ao desbloquear textos normativos. O croqui é esquemático.
- O download e o dossiê consultam a revisão da variante que geram. O dossiê usa o modo completo, a concessionária do projeto e sua folha padrão. O SVG é renderizado das mesmas entidades que o DXF.
- A orientação retrato gira a prancha inteira, incluindo textos e carimbo. É uma rotação do layout existente.

## Contrato de edição

Use a autenticação da API do projeto. O caminho base é `/api/projetos/{projeto_id}/diagrama/editor`.

| Método | Caminho relativo | Resultado |
| --- | --- | --- |
| GET | raiz | Manifesto do modelo selecionado e última revisão |
| POST | `/preview` | Novo manifesto e SVG sem persistir |
| PUT | raiz | Validação, gravação e retorno da nova revisão |
| GET | `/revisoes/{revisao}?variante=…` | Ajustes anteriores dessa variante |

O GET aceita os parâmetros CAD como query. No POST e PUT, envie os mesmos parâmetros no corpo JSON, junto com `schema_version`, `variante`, `revisao` e o mapa completo `overrides_ativos`. Copie os identificadores do manifesto. Uma revisão ou variante desatualizada retorna HTTP 409. Campos desconhecidos, posições inválidas e alterações normativas sem confirmação retornam HTTP 422.

No mapa, cada chave de região ativa é um `zone_id`. Os campos em `values` usam as chaves de `fields_schema`. Para inserir, use o `zone_type` do slot com `ativo` verdadeiro. Ao remover uma inserção, retire sua chave. Para ocultar um bloco opcional presente por padrão, envie `ativo` falso. O mapa vazio restaura o desenho original. O campo `desbloqueado` registra a confirmação explícita de conteúdo normativo.

## Adicionar um modelo

1. Mantenha a seleção de evidência em `engine/unifilar`. No renderizador Python, reutilize os blocos de moldura, carimbo e símbolos quando aplicável.
2. Antes de desenhar a região, chame `d.zone(id, label, group=..., locked=...)`. Sem rótulo, o registro usa o primeiro texto da região. Reabrir o mesmo identificador agrega entidades. Use `d.zone()` para encerrar a captura antes de uma conexão externa.
3. Após desenhar um texto, `d.field(rotulo)` fornece seu nome no formulário. Use `d.field(False)` para uma legenda fixa. Preserve a ordem dos campos em versões compatíveis do modelo.
4. Delimite a área útil com `d.workspace` depois do carimbo. Use `d.wire` para declarar uma posição de inserção sobre o próprio condutor. O argumento `at` é uma fração do segmento, medida da primeira extremidade para a segunda. Para um bloco já paramétrico do gerador, registre a opção e a âncora com `registry.option` e `d.slot`.
5. O registro calcula as extensões finais e aplica a matriz do SVGBackend e o viewBox. Nenhum ponto precisa ser cadastrado no React.

O SQLite local cria a tabela na inicialização. Para PostgreSQL, a inicialização aplica `backend/migrations/add_projeto_diagrama_overrides.sql` após a política base. O conteúdo das revisões usa `EncryptedJSON` e é removido durante a anonimização. Os testes do editor ficam em `backend/tests/test_diagram_editor.py`, com integração adicional nas suítes de BOM e RLS.
