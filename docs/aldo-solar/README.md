# Catálogo Aldo Solar — conferência documental

**23 modelos liberados** a partir de 33 SKUs, com datasheet oficial do fabricante e consulta oficial do INMETRO com registro ativo e modelo exato. O catálogo local passa de 55 para 78 modelos. Dos 98 SKUs analisados, 44 seguem divergentes e 21 pendentes por falta de prova suficiente. A coleta original tinha 176 SKUs; 78 ficaram fora das categorias atuais da biblioteca.

## Critério de liberação

- Marca e modelo exatos, com normalização apenas de hífen/espaço quando ela leva a um único modelo.
- Datasheet oficial do fabricante com a variante/potência exata e especificações elétricas completas.
- Inversor · Registro INMETRO ativo, com o modelo nominalmente listado na linha vigente. Para conexão, conferir certificado ou registro segundo a concessionária.
- Módulo · A decisão de produto de Lucas em 31/12/2026 mantém fabricante, código exato, origem e datasheet oficial conferido por hash. INMETRO ausente, inativo ou sem prova gera um aviso sobre comercialização na ficha e na revisão final. A proposta e o dossiê não dependem desse registro. O sistema só identifica um registro como ativo quando a consulta exata é comprovada.
- Divergência só de peso ou erro descritivo da Aldo vira alerta registrado, não veto, quando identidade e dados elétricos fecham.
- Sufixo ou variante ambígua, tensão, fase ou potência incompatível, ficha de outra variante ou especificação obrigatória faltante continuam bloqueando. Para inversores, continuam bloqueando também registro inativo e modelo ausente no INMETRO.

**Escopo da decisão.** A Portaria Inmetro 140/2022 trata da conformidade dos equipamentos para comercialização. A revisão dos requisitos de conexão informada por Lucas não identificou obrigação de anexar a consulta do módulo no recorte pesquisado. Isso não atesta a regularidade comercial do produto. Para os requisitos do inversor, consultar a [revisão ESS](../../backend/app/services/ess_review.py) (NDU 013 v9.0), o [perfil CPFL](../../backend/app/services/utility_modules/cpfl.py) (GED 15303 v13.0 §6.8.6) e as [fontes Neoenergia](../../backend/app/services/utility_modules/neo_gd/profiles.py) (DIS-NOR-031 e cartilha Elektro). A conferência manual da Elektro preserva as duas fichas e o comprovante do inversor no pacote.

## Modelos liberados

| Modelo | SKUs Aldo | Potência | INMETRO |
|---|---|---:|---|
| GoodWe GW10K-ES-LD-G10 | 444200, 486799 | 10 kW | 013391/2025 |
| GoodWe GW10K-MS-G40 | 481115, 486774 | 10 kW | 003290/2025 |
| GoodWe GW12KL-ET | 364994, 444185, 449458 | 12 kW | 018781/2024 |
| GoodWe GW15K-SDT-30 | 482531, 486792 | 15 kW | 011312/2023 |
| GoodWe GW18KL-ET | 444186, 448791 | 18 kW | 018707/2024 |
| GoodWe GW20K-ET | 343784 | 20 kW | 015583/2024 |
| GoodWe GW20K-SDT-31 | 482532, 486793 | 20 kW | 001803/2025 |
| GoodWe GW50K-SDT-C30 | 443961 | 50 kW | 004139/2025 |
| GoodWe GW5K-DNS-G40 | 448781, 481103 | 5 kW | 003256/2025 |
| GoodWe GW5K-ES-LD-G10 | 444198, 486770 | 5 kW | 013390/2025 |
| GoodWe GW6000-ES-BR20 | 306162 | 6 kW | 001427/2023 |
| GoodWe GW6K-DNS-G40 | 479485 | 6 kW | 003261/2025 |
| GoodWe GW7.5K-MS-G41 | 481106 | 7.5 kW | 003289/2025 |
| GoodWe GW75K-GT-LV-G10 | 486698 | 75 kW | 018199/2024 |
| GoodWe GW75K-SMT | 472023 | 75 kW | 015489/2024 |
| GoodWe GW8.5K-MS-G40 | 481114, 483233 | 8.5 kW | 003265/2025 |
| Growatt MIC 3000TL-X2 | 481054 | 3 kW | 004395/2024 |
| Growatt MIN 10500TL-X2 | 486046 | 10.5 kW | 008172/2026 |
| Growatt MIN 5000TL-X2 | 479532 | 5 kW | 003570/2024 |
| Growatt MIN 6000TL-X2 | 479531 | 6 kW | 004048/2024 |
| Growatt MIN 8000TL-X2 | 481055 | 8 kW | 004375/2024 |
| Growatt MIN7500TL-X2 | 448759 | 7.5 kW | 018116/2024 |
| SOFAR SOFAR 75KTLX-G3 | 486761 | 75 kW | 008608/2023 |

Alertas aceitos por SKU estão no campo `alertas` do [manifesto](../../backend/assets/equipamentos/manifest.json).

## Documentos adicionados nesta rodada

- Chint Power CPS SCA8/10KTL-PSM/EU, Solplanet ASW25K-UT-G3, SOFAR 75KTLX-G3 e GoodWe GW25K-SDT-C30.
- Growatt MAC 50/60KTL3-X LV, MID 20/25KTL3-X, MOD 15KTL3-X, MID 20KTL3-XL e MAC 30/36KTL3-XL.
- O SKU 482532 foi corrigido de Growatt para GoodWe GW20K-SDT-31 e vinculado ao datasheet e ao INMETRO ativo 001803/2025 já versionados.
- GoodWe GW35KLS-MT (018713/2024) e GW25K-SDT-C30 (011308/2023) têm linha exata, mas os registros estão inativos; não foram liberados.
- Growatt X/XL/LV com datasheet novo continuam bloqueados sem registro INMETRO ativo exato; X2/XL2 não foram aceitos como equivalentes.
- Os 10 módulos continuam sem vínculo porque a Aldo não informa o código completo do fabricante; candidatos não foram atribuídos sem etiqueta.

## Pendências por SKU

| SKU | Equipamento | Resultado | Motivo |
|---|---|---|---|
| 160156 | Growatt MID 30KTL3-X LV | pendente | A ficha X2 não identifica 30KTL3-X LV. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| 160159 | Growatt MAC 50KTL3-X LV | divergente | Datasheet oficial exato localizado e vinculado. Não liberado porque não foi confirmado registro INMETRO ativo com linha nominal exata deste sufixo; registros X2/XL2 não foram aceitos como equivalentes sem declaração do fabricante ou número de registro exato. |
| 174616 | Growatt Max 60KTL3-XL2 | divergente | Ficha sem tensão CC máxima explícita. Capa IP65 e tabela IP66. Peso de 84 kg na ficha e 94,1 kg na Aldo. |
| 287084 | Growatt MAX100KTL3-X | pendente | A ficha de 100 kW encontrada é X2 LV. Falta a versão X. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| 287085 | Growatt MAX125KTL3-X2-LV | pendente | Modelo não localizado em registro INMETRO ativo na consulta realizada. A ficha lista MAX 125KTL3-X2 LV. |
| 287090 | Growatt MAC 30KTL3-X | pendente | Ficha e registro 002914/2025 correspondem a XL2, sem equivalência documental a X. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| 287092 | Growatt Max 50KTL3-XL2 | divergente | Ficha sem tensão CC máxima explícita. Capa IP65 e tabela IP66. Peso de 84 kg na ficha e 94 kg na Aldo. |
| 331580 | GoodWe GW3300-XS | divergente | Os SKUs pesam 7,21 e 6,88 kg. A ficha XS e o registro 011052/2023 trazem sufixos -30 e -B30. Falta identificar a variante de cada SKU. |
| 343765 | GoodWe GW17KLV-SDT-C30 | divergente | Peso Aldo 26,9 kg, ficha 21,1 kg. Confirmar a revisão e a base de pesagem. Correntes distintas por MPPT (42/32 A), sem representação escalar. |
| 343770 | GoodWe GW 35KLS-MT | divergente | O registro INMETRO 018713/2024 tem linha exata do GW35KLS-MT, mas está inativo desde 16/12/2026; falta registro ativo substituto. Peso da Aldo também diverge da ficha. |
| 385064 | GoodWe None | pendente | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. O nome flexível de 335 W, 88 células e 20,4% não identifica a referência GoodWe. |
| 389590 | Chint Power CPS SCA8KTL-PSM/EU | divergente | Datasheet oficial PSM/EU localizado e vinculado. Detentor confere nos registros ativos 006746/2023 e 010525/2023. Não liberado ainda porque as entradas são assimétricas (2/1 por MPPT e 30/20 A) e o catálogo atual só representa strings/corrente uniformes por MPPT; specs gravadas são conservadoras (1 string e 20 A por MPPT). |
| 389591 | Chint Power CPS SCA10KTL-PSM/EU | divergente | Datasheet oficial PSM/EU localizado e vinculado. Detentor confere nos registros ativos 006746/2023 e 012278/2023. Não liberado ainda porque as entradas são assimétricas (2/1 por MPPT e 30/20 A) e o catálogo atual só representa strings/corrente uniformes por MPPT; specs gravadas são conservadoras (1 string e 20 A por MPPT). |
| 444184 | GoodWe GW37K5-SDT-BR | divergente | SKUs com mesmo código BR e tensões de 380 e 220 V. Só BR30 consta na ficha encontrada e na consulta 016995/2024. Falta identificar cada variante por etiqueta. |
| 444199 | GoodWe GW7,5KES-LD-G10 | divergente | Peso Aldo 28,47 kg, ficha 27,3 kg. Confirmar a revisão e a base de pesagem. O código Aldo omite o hífen antes de ES. Confirmar etiqueta. Entradas 2/1 e correntes 40/20 A. O catálogo aceita um valor por campo. |
| 444522 | Unipower U-HOME4.5K4800 | pendente | Falta ficha do conjunto U-HOME e modelo não localizado em registro INMETRO ativo. Não usar UPINV nem registro de bateria. Conferir também potência de 4,8 kW versus capacidade de 4,8 kWh. |
| 444552 | Unipower U-HOME5K4800 | pendente | Falta ficha do conjunto U-HOME e modelo não localizado em registro INMETRO ativo. Não usar UPINV nem registro de bateria. |
| 448779 | GoodWe GW3300-XS | divergente | Os SKUs pesam 7,21 e 6,88 kg. A ficha XS e o registro 011052/2023 trazem sufixos -30 e -B30. Falta identificar a variante de cada SKU. |
| 448785 | GoodWe GW8.5K-MS-30 | pendente | A ficha MS e o registro 011980/2022 usam GW8500-MS-30. A Aldo usa GW8.5K-MS-30. Falta equivalência documental dos códigos. |
| 453934 | GoodWe GW37K5-SDT-BR | divergente | SKUs com mesmo código BR e tensões de 380 e 220 V. Só BR30 consta na ficha encontrada e na consulta 016995/2024. Falta identificar cada variante por etiqueta. |
| 466614 | LONGi None | divergente | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. LR7-72HGD-620M tem 144 células e 33,5 kg. A Aldo indica 132 e 33 kg. Detalhes complementares do INMETRO indisponíveis. |
| 466837 | Astronergy None | pendente | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. Os dados da listagem (575 W, 32,9 kg, 144, 22,1%) não distinguem a série Astronergy. |
| 466840 | Astronergy None | pendente | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. Os dados da listagem (580 W, 32,9 kg, 144, 22,3%) não distinguem a série Astronergy. |
| 471400 | Ronma None | pendente | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. A potência de 620 W, 132 células e 32,5 kg não identificam a série Ronma. |
| 479526 | Growatt MID 20KTL3-X | divergente | Datasheet oficial exato localizado e vinculado. Não liberado porque não foi confirmado registro INMETRO ativo com linha nominal exata deste sufixo; registros X2/XL2 não foram aceitos como equivalentes sem declaração do fabricante ou número de registro exato. A ficha MID 20KTL3-X indica 2 MPPTs/2 strings e 23 kg, divergente das 8 entradas informadas pela Aldo. |
| 479528 | Growatt MID 15KTL3-X | divergente | 220 V, 8 entradas e 38 kg na Aldo. Ficha de 380 V, 4 entradas e 23 kg. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| 481052 | Growatt Neo 2250 m | pendente | Ficha e registro 018187/2024 trazem NEO 2250M-X2. A Aldo omite X2. Confirmar etiqueta. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| 481056 | Growatt MOD 15KTL3-X | divergente | Datasheet oficial exato localizado e vinculado. Não liberado porque não foi confirmado registro INMETRO ativo com linha nominal exata deste sufixo; registros X2/XL2 não foram aceitos como equivalentes sem declaração do fabricante ou número de registro exato. |
| 481058 | Growatt MID 25KTL3-X | divergente | Datasheet oficial exato localizado e vinculado. Não liberado porque não foi confirmado registro INMETRO ativo com linha nominal exata deste sufixo; registros X2/XL2 não foram aceitos como equivalentes sem declaração do fabricante ou número de registro exato. A ficha MID 25KTL3-X indica 2 MPPTs/3 strings, 23 kg e saída 220/380 V, divergente de 4 entradas/27,04 kg informados pela Aldo. |
| 481070 | Growatt MID 25KTL3-X | divergente | Datasheet oficial exato localizado e vinculado. Não liberado porque não foi confirmado registro INMETRO ativo com linha nominal exata deste sufixo; registros X2/XL2 não foram aceitos como equivalentes sem declaração do fabricante ou número de registro exato. A ficha MID 25KTL3-X indica 2 MPPTs/3 strings, 23 kg e saída 220/380 V, divergente das 8 entradas/38 kg informados pela Aldo. |
| 481099 | GoodWe GW2000-MIS | divergente | Peso Aldo 6,72 kg, ficha 6 kg. Confirmar a revisão e a base de pesagem. A faixa de 400 a 670+ W por módulo não define a potência FV máxima total. |
| 481117 | GoodWe GW25K-SDT-C30 | divergente | Datasheet oficial GW25K-SDT-C30 localizado e vinculado. O registro INMETRO 011308/2023 tem linha exata, mas está inativo desde 19/11/2026; falta registro ativo substituto. Peso de 126,5 kg da Aldo é incompatível com a ficha e deve ser corrigido. |
| 481120 | GoodWe GW23KLVSDT-BR30 | divergente | Peso Aldo 34 kg, ficha 28 kg. Confirmar a revisão e a base de pesagem. Aldo omite o hífen após KLV. Correntes distintas por MPPT (42/42/32 A). |
| 481795 | Solplanet ASW12K-LTG2-PRO | divergente | Ficha global de 400 V e 17 kg. Confirmar revisão brasileira para 380 V e 22,27 kg da Aldo. MPPTs assimétricos 2/1 strings e 32/20 A. |
| 481796 | Solplanet ASW15K-LTG2-PRO | divergente | Ficha global de 400 V e 17 kg. Confirmar revisão brasileira para 380 V e 22,33 kg da Aldo. MPPTs assimétricos 2/1 strings e 32/20 A. |
| 481797 | Solplanet ASW20K-LTG2-PRO | divergente | Ficha global de 400 V e 17 kg. Confirmar revisão brasileira para 380 V e 23,34 kg da Aldo. |
| 481798 | Solplanet ASW25K-LTG2-PRO | pendente | A ficha LT-G2 Pro encontrada termina em 20 kW. Falta ficha de 25 kW. |
| 482023 | Leapton None | divergente | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. 012171/2026 lista LP182*210-M-66-NB-630W com 23,3%. A Aldo traz 22,93%. |
| 482534 | GoodWe GW23KLVSDT-BR30 | divergente | Peso Aldo 34 kg, ficha 28 kg. Confirmar a revisão e a base de pesagem. Aldo omite o hífen após KLV. Correntes distintas por MPPT (42/42/32 A). |
| 484073 | Astronergy None | pendente | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. Os dados da listagem (620 W, 32,9 kg, 132) não distinguem a série Astronergy. |
| 484322 | Leapton None | pendente | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. Módulo de 600 W com 132 células e 22,93%. A combinação não identifica o modelo Leapton. |
| 484761 | BYD None | pendente | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. Os dados da listagem (610 W, 32,5 kg, 66) não distinguem a série BYD. |
| 484762 | BYD None | pendente | Aldo sem código do fabricante. Falta etiqueta para vincular ficha e linha do registro. Os dados da listagem (615 W, 32,5 kg, 66, 23,4%) não distinguem a série BYD. |
| 486045 | Growatt MIN7300TL-X2 | divergente | O INMETRO registra MIN 73OOTL-X2 com duas letras O. A Aldo e a ficha usam 7300. Falta retificação ou equivalência. Peso de 17,56 kg na Aldo e 15,5 kg na ficha. |
| 486576 | Growatt Neo 2500 m | pendente | Ficha e registro 018185/2024 trazem NEO 2500M-X2. A Aldo omite X2. Confirmar etiqueta. Modelo não localizado em registro INMETRO ativo na consulta realizada. |
| 486620 | Solplanet ASW15K-UT-G3 | pendente | Falta ficha da potência exata. A série UT-G3 de 50–75 kW não cobre este SKU. |
| 486621 | Solplanet ASW20K-UT-G3 | pendente | Falta ficha da potência exata. A série UT-G3 de 50–75 kW não cobre este SKU. |
| 486622 | Solplanet ASW25K-UT-G3 | divergente | Datasheet oficial ASW25K-UT-G3 localizado e vinculado. Não liberado ainda: a linha vigente do INMETRO 011790/2022 informa operação CC 180–650 V e eficiência 96,5%, enquanto a ficha informa MPPT até 800 V e eficiência máxima 98,7%; confirmar revisão/descrição aplicável. |
| 486623 | Solplanet ASW37.5K-UT-G3 | pendente | Falta ficha da potência exata. A série UT-G3 de 50–75 kW não cobre este SKU. |
| 486624 | Solplanet ASW9100-S | divergente | Peso de 13 kg na ficha e 18,59 kg na Aldo. Correntes por MPPT 20/16/20 A. O catálogo aceita um único valor. |
| 486625 | Solplanet ASW7300-S | divergente | Peso de 13 kg na ficha e 18,52 kg na Aldo. Outra consulta (000305/2024) cita 13.200 Wp contra 12.000 Wp da ficha. Confirmar a revisão. |
| 486733 | Leapton S1X-7.3K1P-Y | divergente | A Aldo publica 7,5 kW para S1X-7.3K1P-Y. O registro indica 7.300 W. O modelo de 7.500 W (010032/2025) é S1X-7.5K1P-Y. Falta ficha e identificação da unidade vendida. |
| 486762 | SOFAR SOFAR 75KTLX-G4-LV | divergente | Aldo indica três entradas e 85 kg. Fabricante informa 16 entradas e 75 kg. Eficiência mínima declarada para o máximo ≥98,5%, sem valor exato na ficha. |
| 486763 | SOFAR SOFAR 50KTLX-G4-LV | divergente | Aldo indica três entradas e 7,21 kg. Fabricante informa 12 entradas e 75 kg. Eficiência mínima declarada para o máximo ≥98,5%, sem valor exato na ficha. |
| 486764 | SOFAR SOFAR 25KTLX-G3 | divergente | Aldo indica 380 V, 7,21 kg e três entradas. Ficha global 400 V, 36 kg e seis entradas. 25KTLX-G3P e G3-LV não comprovam G3. Modelo exato não localizado em registro INMETRO ativo. |
| 486769 | Growatt MID 20KTL3-XL | divergente | Datasheet oficial exato localizado e vinculado. Não liberado porque não foi confirmado registro INMETRO ativo com linha nominal exata deste sufixo; registros X2/XL2 não foram aceitos como equivalentes sem declaração do fabricante ou número de registro exato. |
| 486771 | GoodWe GW37K5-SDT-BR30 | divergente | Peso Aldo 94,9 kg, ficha 28 kg. Confirmar a revisão e a base de pesagem. 37 kW na Aldo e 37,5 kW na ficha. Correntes 42/42/32 A. |
| 486772 | GoodWe GW37.5K-SMT-LG20 | divergente | Peso Aldo 34 kg, ficha 42 kg. Confirmar a revisão e a base de pesagem. 37 kW e seis entradas na Aldo. Ficha com 37,5 kW e oito entradas. Confirmar sufixo L-G20. |
| 486773 | GoodWe GW2000-MIS | divergente | Peso Aldo 6,72 kg, ficha 6 kg. Confirmar a revisão e a base de pesagem. A faixa de 400 a 670+ W por módulo não define a potência FV máxima total. |
| 486775 | GoodWe GW17KLV-SDT-C30 | divergente | Peso Aldo 26,9 kg, ficha 21,1 kg. Confirmar a revisão e a base de pesagem. Correntes distintas por MPPT (42/32 A), sem representação escalar. |
| 486776 | GoodWe GW23KLVSDT-BR30 | divergente | Peso Aldo 34 kg, ficha 28 kg. Confirmar a revisão e a base de pesagem. Aldo omite o hífen após KLV. Correntes distintas por MPPT (42/42/32 A). |
| 486785 | Growatt MAC 30KTL3-XL | divergente | Datasheet oficial exato localizado e vinculado. Não liberado porque não foi confirmado registro INMETRO ativo com linha nominal exata deste sufixo; registros X2/XL2 não foram aceitos como equivalentes sem declaração do fabricante ou número de registro exato. |
| 486788 | Growatt MAC 36KTL3-XL | divergente | Datasheet oficial exato localizado e vinculado. Não liberado porque não foi confirmado registro INMETRO ativo com linha nominal exata deste sufixo; registros X2/XL2 não foram aceitos como equivalentes sem declaração do fabricante ou número de registro exato. |
| 486798 | GoodWe GW7,5KES-LD-G10 | divergente | Peso Aldo 28,47 kg, ficha 27,3 kg. Confirmar a revisão e a base de pesagem. O código Aldo omite o hífen antes de ES. Confirmar etiqueta. Entradas 2/1 e correntes 40/20 A. O catálogo aceita um valor por campo. |
| 63282 | Growatt MAC60KTL3-X LV | divergente | Datasheet oficial exato localizado e vinculado. Não liberado porque não foi confirmado registro INMETRO ativo com linha nominal exata deste sufixo; registros X2/XL2 não foram aceitos como equivalentes sem declaração do fabricante ou número de registro exato. |

## Validação

Esta atualização foi feita sem executar o checkout local recusado por Lucas: PDFs enviados pelo GitHub web e arquivos de texto atualizados pelo conector. A suíte local completa precisa ser rodada antes do merge; não afirmar testes aprovados sem CI ou execução registrada. PR em draft, sem merge e sem deploy.
