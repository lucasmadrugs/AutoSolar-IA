# Neoenergia Pernambuco (Celpe)

**DIS-NOR-031** rev. 02, aprovada em 16/05/2025. [URL do cadastro](https://www.neoenergia.com/documents/d/sp/dis-nor-031-pdf?download=true). SHA-256 `2c6a55ee6737ec1ef2b43d45a28beafa75719e7614402584e430a55b35ab218c`.

**DIS-NOR-030** rev. 07, aprovada em 17/04/2026. [URL do cadastro](https://www.neoenergia.com/documents/d/sp/dis-nor-030-rev07?download=true). SHA-256 `45eaeea05addc18024c53088fc41c7a6b1f3580f96af9ae7f671d753c5e0cc3e`.

Origem `supabase` em 2026-12-18. A data e a versão são as dos PDFs. A vigência atual depende de confirmação nos portais. [Pendências](../fila_download_manual.md).

**Resultado** · `conforme_texto_norma`. O desenho funcional adapta as exigências de BT. O carimbo, quadros e folha A3 são escolhas do AutoSolar. A ficha de projeto é [específica para este ID](../../../specs/unifilar/neoenergia-celpe.json).

## Comparação com o gerador anterior

A coluna de status avalia o Universal antes das alterações. As seções sem outro código referem-se a DIS-NOR-031.

| Requisito | Exigência da norma (código, seção, página) | Modelo atual | Status | Ajuste |
|---|---|---|---|---|
| Abrangência | §4 p. 3 e definições p. 5. UC de microgeração em BT até 75 kW | Regra geral do grupo | Divergente | Arranjo para uma UC com carga local e conversor eletrônico. |
| Entrada | §7.5 p. 16 e DIS-NOR-030, Anexo I, tabela 2, p. 62 | Ligações genéricas | Divergente | Pernambuco   /   DIS-NOR-030, tabela 2, p. 62. Confirmar entrada 380/220 V. Prova menor monofásica, sem categoria bifásica na tabela. |
| Proteção geral | §7.8.3 p. 19, disjuntor antes da medição, vertical, entrada pelos bornes superiores | Disposição compartilhada | Divergente | Disjuntor a montante. Comparar corrente por fase com a proteção cadastrada, §§7.6.4–5 p. 17. |
| Interface e proteção | §7.7.3 p. 17 e tabelas 1–2 pp. 20–21, desconexão física dos ativos, interrupção automática e anti-ilhamento | Sem interrupção funcional individualizada | Ausente | Disjuntor FV e bloco INT comandado pela proteção. Validar ensaios e ajustes do inversor. |
| Central geradora | §7.8.4 p. 19 e §7.9.3 tabela 5 p. 25. Chave visível e transformador conforme enquadramento | Sem estudo de enquadramento | N/A | Não estender a prancha a uma central geradora. Reavaliar antes de aplicar a tabela 5. |
| Medição | §7.10.1 p. 25, energia ativa bidirecional | Medidor bidirecional | OK | Medição direta após o disjuntor como hipótese da 031, pendente de confirmação frente à 030. Duas unidades de medição da figura 2 fora do recorte. |
| Sinalização | §7.11.1 figura 1 p. 27, 25 × 18 cm no ponto de conexão, em PVC, inox ou alumínio | Texto geral de advertência | Ausente | Detalhe indicativo com proporções, inscrição, material e local. |
| Figuras e termos | §7.12.8 figuras 3–5 pp. 32–34, §7.13 figura 6 p. 35, termos pp. 37–41 | Sem controle de exportação | N/A | Não reutilizar SCRPI, BESS, Zero Grid ou LPI como modelo convencional. |

## Inspeção e provas

A placa da figura 1 foi lida em recorte de 300 DPI. As figuras 3 a 6 e os termos finais foram conferidos no PDF. Não há prancha genérica de BT nessas figuras. A aprovação de 16/05 está na capa. A marca de cópia de 27/05 não indica nova revisão.

O script classificou os PDFs por SHA-256, com PNGs de triagem a 150 DPI e páginas selecionadas a 300 DPI. O desenho usa grandezas da engine existente e dados de entrada simulados. A conferência dos campos do DXF considera dados de referência em memória, sem CPF, RT, ART ou endereço fictícios. O cadastro do padrão real, a coordenação das proteções e a documentação de responsabilidade técnica precisam de revisão antes de uso em obra.

| Potência | Ligação | Provas | [Erros / reparos](../previews/neoenergia-celpe/audit.json) |
|---|---|---|---|
| 4.44 kWp | Monofásico | [DXF](../previews/neoenergia-celpe/individual-mono.dxf) · [PDF](../previews/neoenergia-celpe/individual-mono.pdf) · [PNG](../previews/neoenergia-celpe/individual-mono.png) | 0 / 0 |
| 11.70 kWp | Trifásico | [DXF](../previews/neoenergia-celpe/individual-tri.dxf) · [PDF](../previews/neoenergia-celpe/individual-tri.pdf) · [PNG](../previews/neoenergia-celpe/individual-tri.png) | 0 / 0 |

Nenhum marcador proibido, texto sobreposto ou estouro das colunas do carimbo foi detectado nas duas provas. O resultado de CAD não substitui a validação pelo responsável técnico.

## Correções verificadas em 18/12/2026

DIS-NOR-030 rev. 07, §6.12.16 p. 35. Caixa própria do DPS CA após medição e proteção do alimentador. Tabelas 1–2 pp. 61–62 para as entradas de teste. A placa da DIS-NOR-031 §7.11.1 p. 27 mede 250 × 180 mm. Conferir a corrente de cada fase com a proteção geral (§§7.6.3–6 pp. 16–17) e a coordenação entre proteções. As provas têm um inversor usando todas as fases disponíveis, com geração equilibrada no caso trifásico.

DIS-NOR-031 rev. 02, §7.8.3 p. 19, descreve disjuntor antes da medição. A DIS-NOR-030 rev. 07, §6.12.1.1 p. 34, determina proteção geral após a medição. A §6.2.11.1 p. 14 remete à 031 para microgeração. A prova conserva a hipótese da 031 e mostra a ressalva. Não foram presumidos dois disjuntores gerais ou uma revogação. Solicitar desenho regional vigente ou esclarecimento formal sobre a posição e a função de cada dispositivo antes de executar.

Pernambuco. Na simulação monofásica a caixa é polifásica (§6.2.11.2 p. 14), o DJ geral é unipolar e o neutro contínuo (§§6.12.5 e 6.12.12 p. 35). A escolha de 1P para o circuito FV é hipótese de projeto da prova, distinta da regra do DJ geral. Em projeto real requer definição do RT conforme equipamento e instalação.

[Placa para impressão em tamanho real](../previews/neoenergia-celpe/placa.pdf) · A4 paisagem, escala 100%.

| Ensaio | Categoria | Rede FN/FF | Fases | Comparação | DJ FV |
|---|---|---|---|---|---|
| Monofásico | M2 | 220/380 V | L1-N | I por fase 18.37 A ≤ 40 A do DJ geral | Disjuntor DIN 25A — Curva C — Unipolar (1P) (6 kA) |
| Trifásico | T7 | 220/380 V | L1-L2-L3 | I por fase 23.02 A ≤ 40 A do DJ geral | Disjuntor DIN 32A — Curva C — Tripolar (3P) (6 kA) |


## Modelo Norma

[Caderno regional](../../../backend/assets/modelos_norma/modelo_diagrama_norma_neoenergia_pernambuco.pdf) · [Conferência documental](../04_conferencia_neoenergia.pdf). A tabela de entrada específica está na p. 18 do caderno. Os novos anexos de MT, AT e armazenamento não resolvem a sequência medidor e proteção geral na microgeração em BT. A nota 12 da DIS-NOR-030, p. 60, reforça a ligação da saída do medidor à entrada do disjuntor. Manter a ressalva até esclarecimento da distribuidora.
