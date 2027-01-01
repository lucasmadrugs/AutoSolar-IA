# Performance da landing (item 63) — medição 2027-01-01

Base: main `9e11e75`. Sem ferramenta externa: pesos reais dos arquivos
no repo e do que a primeira pintura pede.

## Antes
- Logo: par claro+escuro 62.598 + 22.117 = 84.715 B, sem width/height
  (CLS), e o cabeçalho renderizava uma terceira img duplicada.
- Fontes pré-carregadas: Inter 48.368 + Jakarta 36.328 + JetBrains
  43.692 = 128.388 B disputando a primeira pintura.
- FAQ (cliente) e busca de concessionárias (catálogo de 12.312 B)
  no JS inicial.
- `/brand/*` sem Cache-Control próprio.

## Depois
- Logo com width/height reais (840×135; mark 512×512), decoding
  async, prioridade alta no cabeçalho, lazy no rodapé, duplicada fora.
- JetBrains sem preload: pré-carga de fontes cai para 84.696 B
  (−43.692 B, −34%); a fonte carrega quando um rótulo mono aparece.
- FAQ e UtilitySearch em chunks separados via next/dynamic, SSR
  mantido: HTML completo, Genie Scroll e prancha SVG intactos.
- `/brand/*` com cache de 1 dia + stale-while-revalidate de 7 dias
  (sem immutable: o nome não tem hash e troca de logo precisa propagar).

## Limites honestos
- O par de logos continua baixando as duas variantes (tema é atributo
  manual, não media query); otimizar o PNG em si (840px para exibir
  ~174px) fica para quando houver pipeline de imagem — `images.
  unoptimized` segue ligado para não exigir sharp no Render free.
- Ganho de chunk é de JS inicial; o HTML/SSR não muda.
