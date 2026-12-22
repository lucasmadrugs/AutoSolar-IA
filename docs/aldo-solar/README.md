# Conferência documental da Aldo Solar

**Dois novos modelos GoodWe atendem aos três critérios.** Os cinco SKUs correspondentes usam a mesma ficha técnica e dois registros ativos. O catálogo local passou de 55 para 57 modelos, mantendo os 55 anteriores. Nenhum dos SKUs identificou de forma inequívoca uma atualização de equipamento existente. As datas são as do ambiente de coleta em UTC, em 22/12/2026.

| Categoria | SKUs analisados | SKUs liberados | Novos modelos | Atualizados | Com divergência | Sem prova suficiente | Total pendente |
|---|---:|---:|---:|---:|---:|---:|---:|
| Módulo | 10 | 0 | 0 | 0 | 2 | 8 | 10 |
| Inversor string | 69 | 0 | 0 | 0 | 48 | 21 | 69 |
| Microinversor | 4 | 0 | 0 | 0 | 2 | 2 | 4 |
| Inversor híbrido | 15 | 5 | 2 | 0 | 8 | 2 | 10 |
| **Total** | **98** | **5** | **2** | **0** | **60** | **33** | **93** |

A coleta original tem 176 SKUs. Os 78 fora das categorias atuais permanecem fora do catálogo. Dos 89 antes incompletos, cinco foram liberados, 51 apresentaram divergências e 33 seguem sem prova suficiente. Os nove apontados anteriormente como divergentes continuam bloqueados após a revisão.

## Modelos liberados

| Modelo | SKUs | Potência CA | MPPTs × strings | Tensão CC máxima | Potência FV máxima | Consulta oficial do registro |
|---|---|---:|---:|---:|---:|---|
| GoodWe GW12KL-ET | 364994, 444185, 449458 | 12 kW | 2 × 2 | 800 V | 24 kWp | [018781/2024](../../backend/assets/equipamentos/inmetro_consulta_018781_2024_gw12kl_et.pdf) |
| GoodWe GW18KL-ET | 444186, 448791 | 18 kW | 3 × 2 | 800 V | 36 kWp | [018707/2024](../../backend/assets/equipamentos/inmetro_consulta_018707_2024_gw18kl_et.pdf) |

A [ficha original da GoodWe](../../backend/assets/equipamentos/official_goodwe_et_12_30kw.pdf), revisão 20250909-PT-V2.1, traz na página 2 as colunas de 12 e 18 kW. Ambos são híbridos trifásicos de 127/220 V, MPPT de 200 a 650 V, corrente de 30 A por MPPT, eficiência máxima de 98% e IP66. A tensão nominal da bateria é 500 V. A ficha não informa prazo de garantia. Cada consulta exibe o código completo na página 2. A consulta registra a situação na data da verificação e não substitui um certificado.

## Como conferir os documentos

O [manifesto por SKU](../../backend/assets/equipamentos/manifest.json) preserva origem, data, linha do registro, número de páginas, SHA-256 e campos lidos nas fichas. Os dados de uma linha pendente servem apenas para revisão. Um arquivo pode ser candidato a uma variante e não comprovar a identidade do SKU. A coluna de consulta na tabela de pendências indica o número examinado. Campos nulos indicam ausência de comprovação. Valores assimétricos por MPPT ficam descritos no motivo quando não cabem no campo numérico do catálogo.

Foram baixadas 33 fichas originais distintas. Das 33, 21 têm colunas relevantes para os SKUs e foram versionadas. As outras 12 foram descartadas como prova por cobrirem variantes ou séries diferentes. O Chrome, operado via agent-browser 0.45.1, imprimiu 49 consultas completas do INMETRO. São 46 consultas principais e três alternativas de Chint e Solplanet. Os 70 PDFs do manifesto foram abertos e validados. Não foram recriados, recortados nem carimbados.

As pesquisas por modelo foram complementadas pela consulta por marca, família e números conhecidos. Para módulos sem código só foi possível investigar candidatos. Em consultas adicionais de registros anteriores a 2022 e de módulos LONGi, o portal passou a retornar uma página genérica. A varredura complementar foi interrompida. Ausência de correspondência nesta rodada não comprova inexistência de registro. Houve também erros HTTP 403 em páginas de Chint Power, Astronergy e Leapton, 500 na Unipower e 503 em páginas regionais. A ficha internacional da SOFAR foi considerada separadamente da versão brasileira.

## Decisões para revisão do Lucas

- Pedir à Aldo etiquetas com os códigos e sufixos completos para os dez módulos e para as variantes descritas abaixo. Os pares GW3300-XS e GW5K-DNS-G40 diferem em peso. Os GW37K5-SDT-BR e MID 25KTL3-X têm conflitos de tensão. Não há prova para cadastrar variantes separadas.
- Confirmar se cada peso publicado pela Aldo inclui embalagem e qual revisão do produto foi fornecida. Mesmo quando o código fecha, diferenças de peso permaneceram bloqueadas por precaução. Não se atribuiu peso bruto a um valor sem identificação.
- Manter separados MIN5000TL-X2 e MIN 5000TL-X. O registro ativo do X2 não autoriza alterar o X do catálogo. Confirmar a grafia de MIN 73OOTL-X2 junto ao detentor.
- **Revisar com prioridade o LONGi de 610 W preexistente.** O número [007104/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=007104/2024) leva a canetas esferográficas. Não deve ser usado para comprovar o módulo. A entrada legada ficou preservada por estar fora dos SKUs identificados. Falta comprovação para corrigir o número. O SKU 466614, de 620 W, também não corresponde à ficha LR7-72HGD em células e peso.

## Lotes e validação

| Etapa | SKUs acumulados | Verificação |
|---|---:|---|
| Growatt MIN X2 | 6 | 60 testes, busca da variante anterior e bloqueio do X2 |
| GoodWe ET | 12 | 62 testes, cinco SKUs liberados, biblioteca e prévias locais |
| Demais Growatt | 32 | 62 testes |
| GoodWe MS, DNS, MIS, XS e ES | 52 | 62 testes |
| GoodWe MT, SDT, SMT e GT | 69 | 62 testes |
| Solplanet | 79 | 62 testes |
| SOFAR, Chint, Leapton e Unipower | 88 | 62 testes |
| Módulos | 98 | 62 testes |

A suíte final cobre catálogo, biblioteca, BOM, dossiê, Energisa v9, localização, dimensionamento e fluxo guiado. Houve 163 aprovações no pytest e nenhuma falha. O TypeScript passou com `tsc --noEmit`. A verificação do dossiê compara os fluxos de conteúdo das páginas do módulo Jinko de 585 W, da ficha GoodWe e da consulta de cada inversor com os arquivos de origem. A seleção manual de ambos foi verificada num projeto local de teste. Não houve módulo, string ou equipamento legado aprovado para as demais verificações visuais. Não houve alteração em produção.

| Modelo | Busca e detalhe | Prévia da ficha | Linha da consulta |
|---|---|---|---|
| GW12KL-ET | [Biblioteca](03-busca-et.png) | [Ficha](04-ficha-et.png) | [Modelo](12-registro-et.png) |
| GW18KL-ET | [Biblioteca](07-busca-18.png) | [Ficha](08-ficha-18.png) | [Modelo](13-registro-18.png) |

## Implementação

- `backend/app/services/equipment_catalog.py` importa as decisões de liberação do manifesto e reúne SKUs do mesmo modelo. A procedência fica versionada sem migração de banco.
- `backend/app/services/equipment_library.py` confere os arquivos locais antes da sincronização e inclui a consulta oficial no dossiê, inclusive com BOM. O guia genérico permanece disponível onde não há consulta. A verificação de certificado do integrador continua independente.
- `backend/assets/equipamentos/` contém o manifesto e os arquivos declarados. O arquivo `.gitattributes` preserva os PDFs como binários, inclusive no Windows. Em instalação com diretório personalizado, os PDFs precisam estar disponíveis no diretório configurado. Uma falta ou um hash diferente impede a nova sincronização do item.
- `frontend/src/lib/inmetro.ts`, `frontend/src/app/biblioteca/page.tsx`, `frontend/src/components/sizing/CompleteSizingTab.tsx` e `DatasheetPreviewModal.tsx` identificam as consultas e as referências.
- `backend/tests/test_equipment_catalog.py` cobre integridade, identificação, bloqueio de documentos inválidos, deduplicação, sincronização repetida e dossiê. As evidências visuais desta rodada estão neste diretório.

## Pendências por SKU


### Módulo

| SKU Aldo | Marca e modelo ou nome comercial | Consulta examinada | Motivo do bloqueio |
|---|---|---|---|
| [466837](https://www.aldo.com.br/produto/466837/painel-n-type-bifacial-575-w) | Astronergy Painel N-Type bifacial 575 W | — | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. Os dados da listagem (575 W, 32,9 kg, 144, 22,1%) não distinguem a série Astronergy. |
| [466840](https://www.aldo.com.br/produto/466840/painel-n-type-bifacial-580-w) | Astronergy Painel N-Type bifacial 580 W | — | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. Os dados da listagem (580 W, 32,9 kg, 144, 22,3%) não distinguem a série Astronergy. |
| [484073](https://www.aldo.com.br/produto/484073/painel-n-type-bifacial-620-w) | Astronergy Painel N-Type bifacial 620 W | — | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. Os dados da listagem (620 W, 32,9 kg, 132) não distinguem a série Astronergy. |
| [484761](https://www.aldo.com.br/produto/484761/painel-n-type-bifacial-610-w) | BYD Painel N-Type bifacial 610 W | — | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. Os dados da listagem (610 W, 32,5 kg, 66) não distinguem a série BYD. |
| [484762](https://www.aldo.com.br/produto/484762/painel-n-type-bifacial-615-w) | BYD Painel N-Type bifacial 615 W | — | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. Os dados da listagem (615 W, 32,5 kg, 66, 23,4%) não distinguem a série BYD. |
| [385064](https://www.aldo.com.br/produto/385064/painel-flexivel-335-w) | GoodWe Painel flexível 335 W | — | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. O nome flexível de 335 W, 88 células e 20,4% não identifica a referência GoodWe. |
| [466614](https://www.aldo.com.br/produto/466614/painel-n-type-bifacial-620-w) | LONGi Painel N-Type bifacial 620 W | — | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. LR7-72HGD-620M tem 144 células e 33,5 kg. A Aldo indica 132 e 33 kg. Detalhes complementares do INMETRO indisponíveis. |
| [484322](https://www.aldo.com.br/produto/484322/painel-n-type-bifacial-600-w) | Leapton Painel N-Type bifacial 600 W | — | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. Módulo de 600 W com 132 células e 22,93%. A combinação não identifica o modelo Leapton. |
| [482023](https://www.aldo.com.br/produto/482023/painel-n-type-bifacial-630-w) | Leapton Painel N-Type bifacial 630 W | — | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. 012171/2026 lista LP182*210-M-66-NB-630W com 23,3%. A Aldo traz 22,93%. |
| [471400](https://www.aldo.com.br/produto/471400/painel-bifacial-620-w) | Ronma Painel bifacial 620 W | — | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. A potência de 620 W, 132 células e 32,5 kg não identificam a série Ronma. |

### Inversor

| SKU Aldo | Marca e modelo ou nome comercial | Consulta examinada | Motivo do bloqueio |
|---|---|---|---|
| [389591](https://www.aldo.com.br/produto/389591/cps-sca10ktl-psm-eu) | Chint Power CPS SCA10KTL-PSM/EU | [006746/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=006746/2023) | Falta a ficha PSM/EU. Acesso aos sites da Chint Power retornou HTTP 403. Confirmar detentor do SKU, pois também aparece em 012278/2023. |
| [389590](https://www.aldo.com.br/produto/389590/cps-sca8ktl-psm-eu) | Chint Power CPS SCA8KTL-PSM/EU | [006746/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=006746/2023) | Falta a ficha PSM/EU. Acesso aos sites da Chint Power retornou HTTP 403. Confirmar detentor do SKU, pois também aparece em 010525/2023. |
| [343770](https://www.aldo.com.br/produto/343770/gw-35kls-mt) | GoodWe GW 35KLS-MT | — | Peso Aldo 126,5 kg, ficha 55 kg. Confirmar a revisão e a base de pesagem. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [481115](https://www.aldo.com.br/produto/481115/gw10k-ms-g40) | GoodWe GW10K-MS-G40 | [003290/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=003290/2025) | Peso Aldo 23,26 kg, ficha 16 kg. Confirmar a revisão e a base de pesagem. |
| [486774](https://www.aldo.com.br/produto/486774/gw10k-ms-g40) | GoodWe GW10K-MS-G40 | [003290/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=003290/2025) | Peso Aldo 23,26 kg, ficha 16 kg. Confirmar a revisão e a base de pesagem. |
| [482531](https://www.aldo.com.br/produto/482531/gw15k-sdt-30) | GoodWe GW15K-SDT-30 | [011312/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=011312/2023) | Peso Aldo 21,11 kg, ficha 16,6 kg. Confirmar a revisão e a base de pesagem. Aldo descreve uma entrada. A ficha indica duas. |
| [486792](https://www.aldo.com.br/produto/486792/gw15k-sdt-30) | GoodWe GW15K-SDT-30 | [011312/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=011312/2023) | Peso Aldo 21,11 kg, ficha 16,6 kg. Confirmar a revisão e a base de pesagem. Aldo descreve uma entrada. A ficha indica duas. |
| [343765](https://www.aldo.com.br/produto/343765/gw17klv-sdt-c30) | GoodWe GW17KLV-SDT-C30 | [000805/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=000805/2024) | Peso Aldo 26,9 kg, ficha 21,1 kg. Confirmar a revisão e a base de pesagem. Correntes distintas por MPPT (42/32 A), sem representação escalar. |
| [486775](https://www.aldo.com.br/produto/486775/gw17klv-sdt-c30) | GoodWe GW17KLV-SDT-C30 | [000805/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=000805/2024) | Peso Aldo 26,9 kg, ficha 21,1 kg. Confirmar a revisão e a base de pesagem. Correntes distintas por MPPT (42/32 A), sem representação escalar. |
| [486793](https://www.aldo.com.br/produto/486793/gw20k-sdt-31) | GoodWe GW20K-SDT-31 | [001803/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=001803/2025) | Peso Aldo 23,64 kg, ficha 16,6 kg. Confirmar a revisão e a base de pesagem. Registro inclui e exclui descrições no histórico. Usada a linha incluída de 19/02/2026. |
| [481120](https://www.aldo.com.br/produto/481120/gw23klvsdt-br30) | GoodWe GW23KLVSDT-BR30 | [016994/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=016994/2024) | Peso Aldo 34 kg, ficha 28 kg. Confirmar a revisão e a base de pesagem. Aldo omite o hífen após KLV. Correntes distintas por MPPT (42/42/32 A). |
| [482534](https://www.aldo.com.br/produto/482534/gw23klvsdt-br30) | GoodWe GW23KLVSDT-BR30 | [016994/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=016994/2024) | Peso Aldo 34 kg, ficha 28 kg. Confirmar a revisão e a base de pesagem. Aldo omite o hífen após KLV. Correntes distintas por MPPT (42/42/32 A). |
| [486776](https://www.aldo.com.br/produto/486776/gw23klvsdt-br30) | GoodWe GW23KLVSDT-BR30 | [016994/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=016994/2024) | Peso Aldo 34 kg, ficha 28 kg. Confirmar a revisão e a base de pesagem. Aldo omite o hífen após KLV. Correntes distintas por MPPT (42/42/32 A). |
| [481117](https://www.aldo.com.br/produto/481117/gw25k-sdt-c30) | GoodWe GW25K-SDT-C30 | — | Modelo não localizado em registro INMETRO ativo. A ficha de 25 kW traz SDT-P31, não SDT-C30. Confirmar também o peso de 126,5 kg. |
| [331580](https://www.aldo.com.br/produto/331580/gw3300-xs) | GoodWe GW3300-XS | — | Os SKUs pesam 7,21 e 6,88 kg. A ficha XS e o registro 011052/2023 trazem sufixos -30 e -B30. Falta identificar a variante de cada SKU. |
| [448779](https://www.aldo.com.br/produto/448779/gw3300-xs) | GoodWe GW3300-XS | — | Os SKUs pesam 7,21 e 6,88 kg. A ficha XS e o registro 011052/2023 trazem sufixos -30 e -B30. Falta identificar a variante de cada SKU. |
| [486772](https://www.aldo.com.br/produto/486772/gw37-5k-smt-lg20) | GoodWe GW37.5K-SMT-LG20 | [008858/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=008858/2025) | Peso Aldo 34 kg, ficha 42 kg. Confirmar a revisão e a base de pesagem. 37 kW e seis entradas na Aldo. Ficha com 37,5 kW e oito entradas. Confirmar sufixo L-G20. |
| [444184](https://www.aldo.com.br/produto/444184/gw37k5-sdt-br) | GoodWe GW37K5-SDT-BR | — | SKUs com mesmo código BR e tensões de 380 e 220 V. Só BR30 consta na ficha encontrada e na consulta 016995/2024. Falta identificar cada variante por etiqueta. |
| [453934](https://www.aldo.com.br/produto/453934/gw37k5-sdt-br) | GoodWe GW37K5-SDT-BR | — | SKUs com mesmo código BR e tensões de 380 e 220 V. Só BR30 consta na ficha encontrada e na consulta 016995/2024. Falta identificar cada variante por etiqueta. |
| [486771](https://www.aldo.com.br/produto/486771/gw37k5-sdt-br30) | GoodWe GW37K5-SDT-BR30 | [016995/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=016995/2024) | Peso Aldo 94,9 kg, ficha 28 kg. Confirmar a revisão e a base de pesagem. 37 kW na Aldo e 37,5 kW na ficha. Correntes 42/42/32 A. |
| [443961](https://www.aldo.com.br/produto/443961/gw50k-sdt-c30) | GoodWe GW50K-SDT-C30 | [004139/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=004139/2025) | Peso Aldo 34 kg, ficha 33 kg. Confirmar a revisão e a base de pesagem. Aldo informa seis entradas. Ficha indica oito. |
| [448781](https://www.aldo.com.br/produto/448781/gw5k-dns-g40) | GoodWe GW5K-DNS-G40 | [003256/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=003256/2025) | Peso Aldo 16,85 kg, ficha 9,2 kg. Confirmar a revisão e a base de pesagem. Os dois SKUs declaram pesos distintos (11,93 e 16,85 kg). |
| [481103](https://www.aldo.com.br/produto/481103/gw5k-dns-g40) | GoodWe GW5K-DNS-G40 | [003256/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=003256/2025) | Peso Aldo 11,93 kg, ficha 9,2 kg. Confirmar a revisão e a base de pesagem. Os dois SKUs declaram pesos distintos (11,93 e 16,85 kg). |
| [479485](https://www.aldo.com.br/produto/479485/gw6k-dns-g40) | GoodWe GW6K-DNS-G40 | [003261/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=003261/2025) | Peso Aldo 12,06 kg, ficha 9,2 kg. Confirmar a revisão e a base de pesagem. |
| [481106](https://www.aldo.com.br/produto/481106/gw7-5k-ms-g41) | GoodWe GW7.5K-MS-G41 | [003289/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=003289/2025) | Peso Aldo 19 kg, ficha 16 kg. Confirmar a revisão e a base de pesagem. |
| [486698](https://www.aldo.com.br/produto/486698/gw75k-gt-lv-g10) | GoodWe GW75K-GT-LV-G10 | [018199/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=018199/2024) | Peso Aldo 68 kg, ficha 88 kg. Confirmar a revisão e a base de pesagem. Aldo informa 12 entradas, ficha indica 16. |
| [472023](https://www.aldo.com.br/produto/472023/gw75k-smt) | GoodWe GW75K-SMT | [015489/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=015489/2024) | Peso Aldo 68 kg, ficha 64 kg. Confirmar a revisão e a base de pesagem. |
| [448785](https://www.aldo.com.br/produto/448785/gw8-5k-ms-30) | GoodWe GW8.5K-MS-30 | — | A ficha MS e o registro 011980/2022 usam GW8500-MS-30. A Aldo usa GW8.5K-MS-30. Falta equivalência documental dos códigos. |
| [481114](https://www.aldo.com.br/produto/481114/gw8-5k-ms-g40) | GoodWe GW8.5K-MS-G40 | [003265/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=003265/2025) | Peso Aldo 19 kg, ficha 16 kg. Confirmar a revisão e a base de pesagem. |
| [483233](https://www.aldo.com.br/produto/483233/gw8-5k-ms-g40) | GoodWe GW8.5K-MS-G40 | [003265/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=003265/2025) | Peso Aldo 19 kg, ficha 16 kg. Confirmar a revisão e a base de pesagem. |
| [482532](https://www.aldo.com.br/produto/482532/gw20k-sdt-31) | Growatt GW20K-SDT-31 | — | Marca Growatt na Aldo com código da GoodWe. A consulta 001803/2025 descreve GoodWe. Confirmar a etiqueta deste SKU. |
| [287090](https://www.aldo.com.br/produto/287090/mac-30ktl3-x) | Growatt MAC 30KTL3-X | — | Ficha e registro 002914/2025 correspondem a XL2, sem equivalência documental a X. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [486785](https://www.aldo.com.br/produto/486785/mac-30ktl3-xl) | Growatt MAC 30KTL3-XL | — | A ficha XL2 e o registro 002914/2025 não comprovam XL. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [486788](https://www.aldo.com.br/produto/486788/mac-36ktl3-xl) | Growatt MAC 36KTL3-XL | — | A ficha XL2 e o registro 002921/2025 não comprovam XL. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [160159](https://www.aldo.com.br/produto/160159/mac-50ktl3-x-lv) | Growatt MAC 50KTL3-X LV | — | Falta ficha do MAC 50 X LV. Não confundir com o MAC 50 XL legado nem com MAX XL2. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [63282](https://www.aldo.com.br/produto/63282/mac60ktl3-x-lv) | Growatt MAC60KTL3-X LV | — | Ficha disponível para X2 LV. Falta a versão X LV. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [287084](https://www.aldo.com.br/produto/287084/max100ktl3-x) | Growatt MAX100KTL3-X | — | A ficha de 100 kW encontrada é X2 LV. Falta a versão X. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [287085](https://www.aldo.com.br/produto/287085/max125ktl3-x2-lv) | Growatt MAX125KTL3-X2-LV | — | Modelo não localizado em registro INMETRO ativo na consulta realizada. A ficha lista MAX 125KTL3-X2 LV. |
| [481054](https://www.aldo.com.br/produto/481054/mic3000tl-x2) | Growatt MIC3000TL-X2 | [004395/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=004395/2024) | Peso Aldo 7,53 kg e ficha 6,2 kg. Falta identificar a revisão ou confirmar o peso de transporte. |
| [479528](https://www.aldo.com.br/produto/479528/mid-15ktl3-x) | Growatt MID 15KTL3-X | — | 220 V, 8 entradas e 38 kg na Aldo. Ficha de 380 V, 4 entradas e 23 kg. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [479526](https://www.aldo.com.br/produto/479526/mid-20ktl3-x) | Growatt MID 20KTL3-X | — | 20 kW, 220 V e oito entradas. 002241/2025 e 000888/2025 citam X2 e XL2. Falta a identificação X. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [486769](https://www.aldo.com.br/produto/486769/mid-20ktl3-xl) | Growatt MID 20KTL3-XL | — | A ficha XL2 e o registro 000888/2025 não comprovam XL. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [481058](https://www.aldo.com.br/produto/481058/mid-25ktl3-x) | Growatt MID 25KTL3-X | — | 380 V, quatro entradas, 27,04 kg. X2 (002243/2025) tem quatro entradas e 22 kg. A etiqueta deve comprovar o sufixo. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [481070](https://www.aldo.com.br/produto/481070/mid-25ktl3-x) | Growatt MID 25KTL3-X | — | 220 V, oito entradas, 38 kg. XL2 (000896/2025) tem oito entradas e 37 kg. A etiqueta deve comprovar o sufixo. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [160156](https://www.aldo.com.br/produto/160156/mid-30ktl3-x-lv) | Growatt MID 30KTL3-X LV | — | A ficha X2 não identifica 30KTL3-X LV. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [486046](https://www.aldo.com.br/produto/486046/min10500tl-x2) | Growatt MIN10500TL-X2 | [008172/2026](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=008172/2026) | Peso Aldo 18,44 kg, fabricante 15,5 kg. Confirmar se a Aldo informa o peso com embalagem e qual revisão corresponde ao SKU. |
| [479532](https://www.aldo.com.br/produto/479532/min5000tl-x2) | Growatt MIN5000TL-X2 | [003570/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=003570/2024) | Peso Aldo 12,7 kg, fabricante 10,8 kg. Confirmar se a Aldo informa o peso com embalagem e qual revisão corresponde ao SKU. |
| [479531](https://www.aldo.com.br/produto/479531/min6000tl-x2) | Growatt MIN6000TL-X2 | [004048/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=004048/2024) | Peso Aldo 12,64 kg, fabricante 10,8 kg. Confirmar se a Aldo informa o peso com embalagem e qual revisão corresponde ao SKU. |
| [486045](https://www.aldo.com.br/produto/486045/min7300tl-x2) | Growatt MIN7300TL-X2 | [008166/2026](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=008166/2026) | O INMETRO registra MIN 73OOTL-X2 com duas letras O. A Aldo e a ficha usam 7300. Falta retificação ou equivalência. Peso de 17,56 kg na Aldo e 15,5 kg na ficha. |
| [448759](https://www.aldo.com.br/produto/448759/min7500tl-x2) | Growatt MIN7500TL-X2 | [018116/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=018116/2024) | Peso Aldo 19,5 kg, fabricante 15,5 kg. Confirmar se a Aldo informa o peso com embalagem e qual revisão corresponde ao SKU. A Aldo não declarou a potência nominal no detalhe. |
| [481055](https://www.aldo.com.br/produto/481055/min8000tl-x2) | Growatt MIN8000TL-X2 | [004375/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=004375/2024) | Peso Aldo 20,15 kg, fabricante 15,5 kg. Confirmar se a Aldo informa o peso com embalagem e qual revisão corresponde ao SKU. Há 2 entradas na Aldo e 3 MPPTs com 1 string cada na ficha. |
| [481056](https://www.aldo.com.br/produto/481056/mod-15ktl3-x) | Growatt MOD 15KTL3-X | — | A ficha e o registro 019299/2024 trazem X2 (Pro). Falta comprovar X. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [287092](https://www.aldo.com.br/produto/287092/max-50ktl3-xl2) | Growatt Max 50KTL3-XL2 | [002936/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=002936/2025) | Ficha sem tensão CC máxima explícita. Capa IP65 e tabela IP66. Peso de 84 kg na ficha e 94 kg na Aldo. |
| [174616](https://www.aldo.com.br/produto/174616/max-60ktl3-xl2) | Growatt Max 60KTL3-XL2 | [002938/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=002938/2025) | Ficha sem tensão CC máxima explícita. Capa IP65 e tabela IP66. Peso de 84 kg na ficha e 94,1 kg na Aldo. |
| [486733](https://www.aldo.com.br/produto/486733/s1x-7-3k1p-y) | Leapton S1X-7.3K1P-Y | [006343/2026](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=006343/2026) | A Aldo publica 7,5 kW para S1X-7.3K1P-Y. O registro indica 7.300 W. O modelo de 7.500 W (010032/2025) é S1X-7.5K1P-Y. Falta ficha e identificação da unidade vendida. |
| [486764](https://www.aldo.com.br/produto/486764/sofar-25ktlx-g3) | SOFAR SOFAR 25KTLX-G3 | — | Aldo indica 380 V, 7,21 kg e três entradas. Ficha global 400 V, 36 kg e seis entradas. 25KTLX-G3P e G3-LV não comprovam G3. Modelo exato não localizado em registro INMETRO ativo. |
| [486763](https://www.aldo.com.br/produto/486763/sofar-50ktlx-g4-lv) | SOFAR SOFAR 50KTLX-G4-LV | [009742/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=009742/2023) | Aldo indica três entradas e 7,21 kg. Fabricante informa 12 entradas e 75 kg. Eficiência mínima declarada para o máximo ≥98,5%, sem valor exato na ficha. |
| [486761](https://www.aldo.com.br/produto/486761/sofar-75ktlx-g3) | SOFAR SOFAR 75KTLX-G3 | [008608/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=008608/2023) | A ficha 60–80KTLX-G3 V6.1 só tem colunas de 60 e 80 kW. Falta a coluna de 75 kW e confirmação de três entradas e 7,21 kg. |
| [486762](https://www.aldo.com.br/produto/486762/sofar-75ktlx-g4-lv) | SOFAR SOFAR 75KTLX-G4-LV | [009744/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=009744/2023) | Aldo indica três entradas e 85 kg. Fabricante informa 16 entradas e 75 kg. Eficiência mínima declarada para o máximo ≥98,5%, sem valor exato na ficha. |
| [481795](https://www.aldo.com.br/produto/481795/asw12k-ltg2-pro) | Solplanet ASW12K-LTG2-PRO | [009066/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=009066/2024) | Ficha global de 400 V e 17 kg. Confirmar revisão brasileira para 380 V e 22,27 kg da Aldo. MPPTs assimétricos 2/1 strings e 32/20 A. |
| [481796](https://www.aldo.com.br/produto/481796/asw15k-ltg2-pro) | Solplanet ASW15K-LTG2-PRO | [009068/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=009068/2024) | Ficha global de 400 V e 17 kg. Confirmar revisão brasileira para 380 V e 22,33 kg da Aldo. MPPTs assimétricos 2/1 strings e 32/20 A. |
| [486620](https://www.aldo.com.br/produto/486620/asw15k-ut-g3) | Solplanet ASW15K-UT-G3 | [003991/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=003991/2023) | Falta ficha da potência exata. A série UT-G3 de 50–75 kW não cobre este SKU. |
| [481797](https://www.aldo.com.br/produto/481797/asw20k-ltg2-pro) | Solplanet ASW20K-LTG2-PRO | [009071/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=009071/2024) | Ficha global de 400 V e 17 kg. Confirmar revisão brasileira para 380 V e 23,34 kg da Aldo. |
| [486621](https://www.aldo.com.br/produto/486621/asw20k-ut-g3) | Solplanet ASW20K-UT-G3 | [004857/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=004857/2023) | Falta ficha da potência exata. A série UT-G3 de 50–75 kW não cobre este SKU. |
| [481798](https://www.aldo.com.br/produto/481798/asw25k-ltg2-pro) | Solplanet ASW25K-LTG2-PRO | [009074/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=009074/2024) | A ficha LT-G2 Pro encontrada termina em 20 kW. Falta ficha de 25 kW. |
| [486622](https://www.aldo.com.br/produto/486622/asw25k-ut-g3) | Solplanet ASW25K-UT-G3 | [011790/2022](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=011790/2022) | Falta ficha da potência exata. A série UT-G3 de 50–75 kW não cobre este SKU. Inclusão e exclusão no mesmo dia. Confirmar qual descrição vigora. |
| [486623](https://www.aldo.com.br/produto/486623/asw37-5k-ut-g3) | Solplanet ASW37.5K-UT-G3 | [007098/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=007098/2023) | Falta ficha da potência exata. A série UT-G3 de 50–75 kW não cobre este SKU. |
| [486625](https://www.aldo.com.br/produto/486625/asw7300-s) | Solplanet ASW7300-S | [018575/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=018575/2024) | Peso de 13 kg na ficha e 18,52 kg na Aldo. Outra consulta (000305/2024) cita 13.200 Wp contra 12.000 Wp da ficha. Confirmar a revisão. |
| [486624](https://www.aldo.com.br/produto/486624/asw9100-s) | Solplanet ASW9100-S | [012462/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=012462/2023) | Peso de 13 kg na ficha e 18,59 kg na Aldo. Correntes por MPPT 20/16/20 A. O catálogo aceita um único valor. |

### Microinversor

| SKU Aldo | Marca e modelo ou nome comercial | Consulta examinada | Motivo do bloqueio |
|---|---|---|---|
| [481099](https://www.aldo.com.br/produto/481099/gw2000-mis) | GoodWe GW2000-MIS | [011536/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=011536/2023) | Peso Aldo 6,72 kg, ficha 6 kg. Confirmar a revisão e a base de pesagem. A faixa de 400 a 670+ W por módulo não define a potência FV máxima total. |
| [486773](https://www.aldo.com.br/produto/486773/gw2000-mis) | GoodWe GW2000-MIS | [011536/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=011536/2023) | Peso Aldo 6,72 kg, ficha 6 kg. Confirmar a revisão e a base de pesagem. A faixa de 400 a 670+ W por módulo não define a potência FV máxima total. |
| [481052](https://www.aldo.com.br/produto/481052/neo-2250-m) | Growatt Neo 2250 m | — | Ficha e registro 018187/2024 trazem NEO 2250M-X2. A Aldo omite X2. Confirmar etiqueta. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| [486576](https://www.aldo.com.br/produto/486576/neo-2500-m) | Growatt Neo 2500 m | — | Ficha e registro 018185/2024 trazem NEO 2500M-X2. A Aldo omite X2. Confirmar etiqueta. Modelo não localizado em registro INMETRO ativo na consulta realizada. |

### Inversor híbrido

| SKU Aldo | Marca e modelo ou nome comercial | Consulta examinada | Motivo do bloqueio |
|---|---|---|---|
| [444200](https://www.aldo.com.br/produto/444200/gw10kes-ld-g10) | GoodWe GW10KES-LD-G10 | [013391/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=013391/2025) | Peso Aldo 48 kg, ficha 28,9 kg. Confirmar a revisão e a base de pesagem. O código Aldo omite o hífen antes de ES. Confirmar etiqueta. |
| [486799](https://www.aldo.com.br/produto/486799/gw10kes-ld-g10) | GoodWe GW10KES-LD-G10 | [013391/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=013391/2025) | Peso Aldo 48 kg, ficha 28,9 kg. Confirmar a revisão e a base de pesagem. O código Aldo omite o hífen antes de ES. Confirmar etiqueta. |
| [343784](https://www.aldo.com.br/produto/343784/gw20k-et) | GoodWe GW20K-ET | [015583/2024](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=015583/2024) | Aldo informa 35 kg e a coluna GW20K-ET indica 48 kg. Confirmar a revisão da unidade. |
| [444198](https://www.aldo.com.br/produto/444198/gw5kes-ld-g10) | GoodWe GW5KES-LD-G10 | [013390/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=013390/2025) | Peso Aldo 28,47 kg, ficha 26,4 kg. Confirmar a revisão e a base de pesagem. O código Aldo omite o hífen antes de ES. Confirmar etiqueta. |
| [486770](https://www.aldo.com.br/produto/486770/gw5kes-ld-g10) | GoodWe GW5KES-LD-G10 | [013390/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=013390/2025) | Peso Aldo 28,47 kg, ficha 26,4 kg. Confirmar a revisão e a base de pesagem. O código Aldo omite o hífen antes de ES. Confirmar etiqueta. |
| [306162](https://www.aldo.com.br/produto/306162/gw6000-esbr20) | GoodWe GW6000-ESBR20 | [001427/2023](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=001427/2023) | Peso Aldo 28,47 kg, ficha 21,5 kg. Confirmar a revisão e a base de pesagem. Aldo omite o hífen de ES-BR20. |
| [444199](https://www.aldo.com.br/produto/444199/gw7-5kes-ld-g10) | GoodWe GW7,5KES-LD-G10 | [013385/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=013385/2025) | Peso Aldo 28,47 kg, ficha 27,3 kg. Confirmar a revisão e a base de pesagem. O código Aldo omite o hífen antes de ES. Confirmar etiqueta. Entradas 2/1 e correntes 40/20 A. O catálogo aceita um valor por campo. |
| [486798](https://www.aldo.com.br/produto/486798/gw7-5kes-ld-g10) | GoodWe GW7,5KES-LD-G10 | [013385/2025](https://registro.inmetro.gov.br/consulta/detalhe.aspx?pag=1&NumeroRegistro=013385/2025) | Peso Aldo 28,47 kg, ficha 27,3 kg. Confirmar a revisão e a base de pesagem. O código Aldo omite o hífen antes de ES. Confirmar etiqueta. Entradas 2/1 e correntes 40/20 A. O catálogo aceita um valor por campo. |
| [444522](https://www.aldo.com.br/produto/444522/u-home4-5k4800) | Unipower U-HOME4.5K4800 | — | Falta ficha do conjunto U-HOME e modelo não localizado em registro INMETRO ativo. Não usar UPINV nem registro de bateria. Conferir também potência de 4,8 kW versus capacidade de 4,8 kWh. |
| [444552](https://www.aldo.com.br/produto/444552/u-home5k4800) | Unipower U-HOME5K4800 | — | Falta ficha do conjunto U-HOME e modelo não localizado em registro INMETRO ativo. Não usar UPINV nem registro de bateria. |
