# Unifilares de microgeração em BT

## Fechamento dos seis lotes

[Resumo das 66 empresas](12_fechamento_66.md) · [Matriz](00_matriz_66_concessionarias.md) · [Pendências](fila_download_manual.md)

Os quatro cadernos adicionados ao grupo CPFL complementam os estudos existentes. Regerar com `backend/.venv/bin/python scripts/recortar_modelos_cpfl.py` a partir do cache validado. [Mapa dos recortes](modelo_norma_cpfl.json).

## Lote 6 · Cooperativas e permissionárias

[Resultados](11_lote_6_cooperativas.md) · [Acervo](download_lote_6.json) · [Recortes](modelo_norma_lote_6.json) · [Fila](fila_download_manual.md)

Com o cache local identificado pelos hashes, executar em ambiente de teste. O parâmetro opcional `--triar` refaz a triagem das seis fontes com as páginas de alta resolução indicadas no manifesto.

```bash
backend/.venv/bin/python scripts/recortar_modelos_cooperativas.py --triar
backend/.venv/bin/python scripts/preview_unifilar.py --lote 6A --dpi 150
backend/.venv/bin/python scripts/preview_unifilar.py --lote 6B --dpi 150
backend/.venv/bin/python scripts/preview_unifilar.py --lote 6C --dpi 150
```

## Lote 5 · Estaduais e regionais

[Resultados](10_lote_5_regionais.md) · [Acervo](download_lote_5.json) · [Mapa de recortes](modelo_norma_lote_5.json) · [Pendências](fila_download_manual.md)

As figuras da ELFSM, Hidropan e DCELT e os requisitos da Nova Palma estão em cadernos separados. Regerar com os PDFs locais dos hashes indicados e o backend em ambiente de teste.

```bash
backend/.venv/bin/python scripts/recortar_modelos_regionais.py
backend/.venv/bin/python scripts/preview_unifilar.py --lote 5A --dpi 150
backend/.venv/bin/python scripts/preview_unifilar.py --lote 5B --dpi 150
backend/.venv/bin/python scripts/preview_unifilar.py --lote 5C --dpi 150
```

## Lote 4 · Equatorial

[Resultados](09_lote_4_equatorial.md) · [Acervo](download_lote_4.json) · [Cadernos](modelo_norma_lote_4.json) · [Pendências](fila_download_manual.md)

Gerar na raiz, com os originais locais identificados pelos hashes, em ambiente de teste. O formato CAD AC1021 aplica-se às pranchas Equatorial do estudo com inversor, conforme NT.00020 §5.14.1.

```bash
backend/.venv/bin/python scripts/recortar_modelos_equatorial.py
backend/.venv/bin/python scripts/preview_unifilar.py --lote 4A --dpi 150
backend/.venv/bin/python scripts/preview_unifilar.py --lote 4B --dpi 150
```

## Lote 3 · Enel, Light e EDP

[Relatório](08_lote_3.md) · [Fontes](download_lote_3.json) · [Cadernos](modelo_norma_lote_3.json) · [Fila manual](fila_download_manual.md)

As seis distribuidoras têm um caderno de consulta e duas provas de BT. O gerador mantém o Universal nas configurações fora do escopo. Os PDFs de referência permanecem no cache local ignorado pelo Git. Para regenerar com as dependências de auditoria na raiz do projeto, usar os arquivos nomeados por SHA-256 do manifesto.

```bash
backend/.venv/bin/python scripts/recortar_modelos_lote_3.py
backend/.venv/bin/python scripts/preview_unifilar.py --lote LOTE-3 --dpi 150
```

## NEOENERGIA-B

[Relatório regional](07_neoenergia_b.md) · [Fontes](download_neoenergia_b.json) · [Recortes](modelo_norma_neoenergia_b.json) · [Pendências](fila_download_manual.md)

Ao fim da Neoenergia B havia 14 cadernos, cinco da Neoenergia. Os três novos cadernos usam sete fontes no conjunto. Os desenhos de AT e MT são recortes para consulta. Os seis DXFs adaptam a microgeração em BT com a ordem de medição e proteção pendente de confirmação.

Para reconstruir o lote B com os hashes do cache do grupo e as dependências de auditoria, execute na raiz do projeto.

```bash
backend/.venv/bin/python scripts/recortar_modelos_neoenergia.py --lote B
backend/.venv/bin/python scripts/preview_unifilar.py --lote NEOENERGIA-B --dpi 150
```

## ENERGISA-B

[Resultados e provas](06_energisa_b.md) · [Fontes](download_energisa_b.json) · [Recortes](modelo_norma_energisa_b.json) · [Fila](fila_download_manual.md)

Ao fim do lote Energisa B havia 11 cadernos. Os três novos PDFs são de Sergipe, Rondônia e Acre. A topologia de BT segue a NDU-013. Para ERO e EAC, a confirmação da potência permitida em 220/127 V continua pendente. Borborema mantém o Universal.

A partir da raiz, com os três hashes do lote A no cache e as dependências do backend e de auditoria instaladas, execute os comandos abaixo.

```bash
backend/.venv/bin/python scripts/recortar_modelos_energisa.py --lote B
backend/.venv/bin/python scripts/preview_unifilar.py --lote ENERGISA-B --dpi 150
```

## ENERGISA-A

[Relatório e arquivos](05_energisa_a.md) · [Manifesto de fontes](download_energisa.json) · [Recortes](modelo_norma_energisa.json) · [Triagem](candidatas/energisa/manifesto.json)

Ao final do lote A havia oito cadernos, seis da Energisa. Os DXFs das seis distribuidoras compartilham a geometria de grupo da NDU-013 em A1, com entradas condicionadas à rede e sem declaração de fidelidade integral. Use `backend/.venv/bin/python scripts/recortar_modelos_energisa.py` com os três PDFs em cache e `backend/.venv/bin/python scripts/preview_unifilar.py --lote ENERGISA-A --dpi 150` para as provas. O catálogo inclui os arquivos catalog*.json para que a regeneração de um grupo preserve os outros.

## CPFL-NEO

> [Conferência das correções](03_reconferencia_documental.md) · As 12 provas de CPFL-NEO usam dados simulados. A ordem da proteção e da medição está pendente de confirmação em BA e PE. Para a RGE bifásica, confirmar disponibilidade local de 127/220 V. Nenhuma prova substitui um projeto assinado.

[Resultados e provas](00_matriz_66_concessionarias.md) · [Fontes](download_manifest.json) · [Pendências](fila_download_manual.md) · [Estado por ID](status.json)

## Recorte CPFL-NEO

A execução de 18/12/2026 usou somente leituras autenticadas das visões de auditoria do PostgreSQL e do Storage privado. A contagem de equipamentos não atesta certificação pelo INMETRO. Dos 92 registros globais selecionados, 76 apontavam para arquivos presentes. Foram lidos apenas PDFs de norma, padrão de entrada, memorial e unifilar. A validação conferiu assinatura, tamanho, abertura com PyMuPDF e SHA-256. Os 32 vínculos correspondem a 10 conteúdos. Os PDFs brutos e PNGs de páginas de normas ficam fora do Git. Nunca inserir links assinados ou chaves do Storage nestes arquivos.

As URLs públicas são as do cadastro. A única correspondência de bytes confirmada pela web neste recorte foi a cartilha da RGE. Datas e revisões dos PDFs constam no manifesto. As falhas da varredura anterior estão isoladas em `historico_urls_projeto`. Os registros antigos em `padroes/` não aprovam uma prancha nem comprovam vigência.

## Reproduzir as provas

Na raiz, com as dependências do backend e de `scripts/requirements-auditoria.txt` instaladas, execute os comandos abaixo. A geração das provas usa os parâmetros verificados em `specs/unifilar/` e não precisa de acesso à produção.

```bash
backend/.venv/bin/python scripts/preview_unifilar.py --lote CPFL-NEO
backend/.venv/bin/python scripts/preview_unifilar.py --dxf docs/auditoria_unifilar/previews/cpfl-paulista/individual-bi.dxf --dpi 300
backend/.venv/bin/python -m pytest -q scripts/test_auditoria_unifilar.py
```

Os dois cenários dimensionados pela engine têm 8 × 555 Wp e 20 × 585 Wp. O primeiro é bifásico, exceto em Pernambuco, onde é monofásico. As UCs são identificadores de teste, sem dados privados. O disjuntor da entrada representa a instalação existente e só recebe corrente quando cadastrada. O disjuntor FV é dimensionado pela engine. O PDF tem página A3 em paisagem. O script reabre o DXF, verifica erros, reparos, marcadores e caixas de texto e gera PDF e PNG. A inspeção de geometria não valida a instalação elétrica. A conferência visual dos PNGs foi feita com visão computacional. `revisao_visual_humana: false` nesses seis casos indica que a inspeção visual não ficou pendente por falta de imagem. Ainda cabe ao RT validar o projeto e a vigência.

## Triagem com cache local

Use `scripts/triar_paginas_unifilar.py` com o manifesto e os PDFs em `storage/normas_brutas/<slug>/`. Cada nome é o SHA-256 seguido de `.pdf`. As páginas são numeradas a partir de 1. O script seleciona as oito melhores e as ocorrências gráficas de unifilar, processando cada hash uma vez. Use `--confirmar SHA256:PAGINA` para 300 DPI. A triagem renova o manifesto de páginas e exige nova conferência visual se as fontes mudarem. O comando público `baixar_normas_publicas.py --apenas-escanear` refaz o inventário do disco e a fila do catálogo, com escopo diferente da consulta ao Supabase. O filtro histórico `--lote-1` refere-se a CPFL, Cemig, Copel e Celesc.

## Seleção de desenho

`backend/app/services/cad_service.py` consulta o ID canônico e o registro de `backend/engine/unifilar/overrides/`. Os seis IDs têm duas geometrias validadas por grupo, com a ordem da medição, proteções e sinalização específica. As fichas vinculam a fonte ao desenho por SHA-256. A evidência é `conforme_texto_norma`. A folha e o carimbo são do AutoSolar. Nenhuma ficha autoriza reprodução oficial. A3, modo completo, medição direta, geração FV em BT e um inversor string são o recorte validado. O escopo técnico e os itens de verificação estão em `lotes/`. Fora do recorte, o Universal segue identificado no selo e nos metadados.

## Modelo Norma · Coelba e Pernambuco

Em Biblioteca → Modelos de Diagramas → Modelo Norma, selecione **Ver recortes** ou **Baixar PDF**. Cada caderno tem 28 páginas com sumário e marcadores. O catálogo global de recortes usa a chave canônica de cada distribuidora, sem aliases de holding. Os PDFs exigem autenticação. O filtro contabiliza os cadernos separadamente dos 201 modos de geração CAD. A classificação das pranchas DXF permanece inalterada.

- [Neoenergia Coelba](../../backend/assets/modelos_norma/modelo_diagrama_norma_neoenergia_coelba.pdf) · DIS-NOR-030, Tabela 1, p. 61.
- [Neoenergia Pernambuco](../../backend/assets/modelos_norma/modelo_diagrama_norma_neoenergia_pernambuco.pdf) · DIS-NOR-030, Tabela 2, p. 62.
- [Conferência das divergências](04_conferencia_neoenergia.pdf) · extrações para comparação, incluindo o motivo da exclusão do Anexo II da DIS-NOR-067.
- [Manifesto dos recortes](modelo_norma.json) · fontes, páginas originais, coordenadas em pontos PDF e SHA-256.

Os cinco uploads de 18/12/2026 somam 162 páginas com repetição e 147 páginas únicas por documento. DIS-NOR-082-REV00.pdf e DIS-NOR-082_REV00.pdf têm o mesmo SHA-256. A p. 15 contém formulário e checklist. A p. 10 remete à 031. A DIS-NOR-033 enviada é diferente da revisão 02 do acervo e registra 05 na capa e 04 nas páginas internas. O DIS-PTC-077 é referência histórica, com prazos divergentes. A DIS-NOR-067 cobre alta tensão. As DIS-NOR-030 e 031 do acervo anterior complementam o recorte com a parte de entrada e microgeração. A identidade dos dois uploads da 082 foi confirmada por bytes. A origem regional dos arquivos enviados e a vigência externa não foram verificadas.

Com os seis hashes de origem no cache local, execute `backend/.venv/bin/python scripts/recortar_modelos_neoenergia.py` para reconstruir os cadernos, catálogo, relatório e manifesto. O script rejeita PDFs de outra revisão. Atualizar as referências e rever visualmente os recortes se alguma fonte mudar.
