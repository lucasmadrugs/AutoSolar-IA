# Neoenergia B · 18/12/2026

Passo 0 em leitura. As visões de auditoria retornaram 66 concessionárias, 673 registros de normas (338 com anexo e 335 sem anexo), 66 regras e 55 documentos de equipamentos. O bucket privado contém 118 objetos e 268.761.588 bytes.

## Resultado

Os seis DXFs são estudos A3 de microgeração em BT com um inversor string, medição direta e carga local. Os PDFs Modelo Norma preservam os desenhos e tabelas das fontes. O carimbo e o arranjo funcional dos DXFs são do AutoSolar. Nenhuma prancha foi promovida a reprodução oficial.

**Antes do protocolo**, obter confirmação da sequência entre disjuntor e medidor. A DIS-NOR-031 §7.8.3, p. 19, coloca o disjuntor antes da medição. A DIS-NOR-030 §6.12.1.1, p. 34 e nota 12 da p. 60 colocam a proteção geral depois. A prova ilustra a primeira hipótese e registra o conflito. As duas passagens estão nos três cadernos. [Fila de documentos](fila_download_manual.md).

| Distribuidora | Modelo Norma | 4,44 kWp | 11,70 kWp | Erros / reparos |
|---|---|---|---|---|
| [Neoenergia Elektro](lotes/neoenergia-elektro_audit.md) | [36 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_neoenergia_elektro.pdf) | [DXF](previews/neoenergia-elektro/individual-bi.dxf) · [PDF](previews/neoenergia-elektro/individual-bi.pdf) · [PNG](previews/neoenergia-elektro/individual-bi.png) | [DXF](previews/neoenergia-elektro/individual-tri.dxf) · [PDF](previews/neoenergia-elektro/individual-tri.pdf) · [PNG](previews/neoenergia-elektro/individual-tri.png) | [0 / 0](previews/neoenergia-elektro/audit.json) |
| [Neoenergia Cosern](lotes/neoenergia-cosern_audit.md) | [32 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_neoenergia_cosern.pdf) | [DXF](previews/neoenergia-cosern/individual-mono.dxf) · [PDF](previews/neoenergia-cosern/individual-mono.pdf) · [PNG](previews/neoenergia-cosern/individual-mono.png) | [DXF](previews/neoenergia-cosern/individual-tri.dxf) · [PDF](previews/neoenergia-cosern/individual-tri.pdf) · [PNG](previews/neoenergia-cosern/individual-tri.png) | [0 / 0](previews/neoenergia-cosern/audit.json) |
| [Neoenergia Brasília](lotes/neoenergia-brasilia_audit.md) | [32 páginas](../../backend/assets/modelos_norma/modelo_diagrama_norma_neoenergia_brasilia.pdf) | [DXF](previews/neoenergia-brasilia/individual-mono.dxf) · [PDF](previews/neoenergia-brasilia/individual-mono.pdf) · [PNG](previews/neoenergia-brasilia/individual-mono.png) | [DXF](previews/neoenergia-brasilia/individual-tri.dxf) · [PDF](previews/neoenergia-brasilia/individual-tri.pdf) · [PNG](previews/neoenergia-brasilia/individual-tri.png) | [0 / 0](previews/neoenergia-brasilia/audit.json) |

A simulação de 4,44 kWp usa 8 módulos de 555 Wp e inversor de 4 kW. A de 11,70 kWp usa 20 módulos de 585 Wp e inversor de 10 kW na Elektro ou 15 kW na Cosern e em Brasília, conforme o catálogo da engine para a respectiva tensão. Proteção geral e categoria são hipóteses de entrada. Os dados do cliente e RT não foram fornecidos. Sem autorização de execução ou protocolo.

## Fontes e limites

[Acervo e tentativas de consulta](download_neoenergia_b.json) · [Recortes e hashes](modelo_norma_neoenergia_b.json)

Dos 35 registros, 17 vínculos em PDF correspondem a seis arquivos únicos. A triagem reaproveitou 257 páginas de quatro hashes e processou seis páginas de dois PDFs adicionais da Elektro. Os quatro documentos complementares dos uploads anteriores foram conferidos pelos hashes. As consultas públicas retornaram 403 nas duas tentativas. Datas e revisões abaixo são as dos documentos, sem confirmação externa de vigência.

| Documento | Origem | Revisão e aprovação | Uso |
|---|---|---|---|
| [DIS-NOR-031](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true) | Supabase | 02 · 16/05/2025 | Microgeração e placa. As figuras 3–6 tratam de controle de exportação. |
| [DIS-NOR-030](https://www.neoenergia.com/documents/d/sp/dis-nor-030-rev07?download=true) | Supabase | 07 · 17/04/2026 | Tabelas 2, 3 e 4. Verificar as notas das pp. 59–60. |
| DIS-NOR-033 | Supabase e upload | 02 · 08/04/2024 no acervo. Capa 05 · 16/05/2025 no upload | Os recortes usam o upload. A revisão 05 do histórico diverge dos cabeçalhos 04. |
| Manual técnico de entrada em MT | Supabase | Sem revisão explícita | A p. 2 remete à DIS-NOR-036. A p. 15, Plano Piloto, aparece só no caderno de Brasília. |
| FAQ Elektro e checklist ND.65 | Supabase | Sem revisão confirmada | Referências auxiliares, sem modelo genérico de microgeração. |
| DIS-NOR-067 | Upload | 03 · 23/12/2025 | O Anexo II, p. 64, é exclusivo da Elektro conforme §5.7.4.3. |
| [DIS-NOR-082](https://www.neoenergia.com/documents/d/sp/dis-nor-082-rev00-pdf?download=true) | Upload | 00 · 30/10/2026 | Cadastro associado a XLS. Recorte do PDF enviado, p. 15. |
| DIS-PTC-077 | Upload | 05 · 13/07/2026 | Somente Cosern neste lote. Prazos conflitantes nas pp. 2 e 4. Consulta histórica. |

## Controle de qualidade

Validação estrutural e visual dos seis DXFs. Zero erros, reparos, marcadores proibidos, sobreposições de texto estimadas ou estouros de coluna detectados. Conferidas as três placas em formato de impressão e a navegação dos 100 registros de página dos três cadernos. Foram aprovados 74 testes do backend e três dos scripts. Duas verificações gerais fora deste lote seguem com falhas. O teste da Cemig busca “ND 5.30” e o CAD usa “ND-5.30”. O teste da Celesc compara 1.050,1 V com um teto fixo de 1.000 V. A engine usa o limite do inversor selecionado. Nenhum limite elétrico foi alterado.
