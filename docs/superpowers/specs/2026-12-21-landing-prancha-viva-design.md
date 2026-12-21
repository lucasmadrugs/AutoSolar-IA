# Landing "prancha viva" — desenho (fase 1)

Aprovado por Lucas em 21/12/2026: caminho B em fases. A fase 1 é a fundação
(tokens oficiais + motion + cortes de template + copy específica) já com a
primeira recomposição estrutural; fases seguintes trocam ilustração por
artefato real (capturas da plataforma, prancha exportada) quando existirem.

## Intenção

Remover o visual genérico de SaaS/IA assumindo a linguagem que o produto já
tem: folha de projeto técnico — carimbo, revisão, malha de desenho, tabela de
dados, índice de normas. Credibilidade por especificidade, não por efeito.

## Decisões

- Paleta oficial da marca (`#11182B` + `#F5A114`) em toda a landing; fora o
  slate/amber padrão do Tailwind. Superfícies em papel quente, não cinza-azulado.
- Tipografia: Inter nos títulos (tracking fechado), mono só para dado técnico
  (valores, códigos de norma, carimbo). Sem kicker em caixa-alta, sem 01/02/03
  decorativo, sem seta em todo botão, sem ícone de biblioteca onde um desenho
  próprio ou nenhum ícone resolve.
- Estrutura enxuta: hero → diferenciais → comparação → entregáveis → passos →
  cobertura → FAQ → fechamento. Audience e Access saem da página (repetiam o
  fechamento); os componentes permanecem exportados para reuso futuro.
- Entregáveis como dossiê aberto (folhas pautadas), não grade de cards iguais.
- Motion com escala única (tokens transitions.dev): entrada do hero com
  stagger curto, botão com press, dialog abre em 250ms e fecha em 150ms,
  acordeão em 250ms, resultados da busca entram em cascata curta. Tudo sob
  `prefers-reduced-motion`.
- Recusado: backgrounds animados, tilt/glare, texto embaralhado (React Bits
  como espetáculo) e animação de "IA gerando a UI" — ambos reforçam o visual
  que se quer remover. Nenhuma dependência nova.
- Nenhum fato inventado: sem preço, depoimento, CNPJ ou contato até existirem
  dados oficiais (`landingConfig` continua a fonte única disso).

## Fora da fase 1

Capturas reais, prancha .DXF real renderizada, preço/contato oficiais,
página de planos, analytics. Dependem de material do Lucas/lançamento.
