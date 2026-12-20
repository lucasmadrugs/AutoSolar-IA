# Conferência das correções · 18/12/2026

Foram reabertos os PDFs originais e conferidos os hashes. O relatório anterior está arquivado abaixo. Cada par simula duas UCs. Correntes gerais e fases de ensaio não comprovam as condições de uma instalação real. O disjuntor FV, a corrente por fase e o dimensionamento do circuito vêm da engine. A comparação usa a corrente sem arredondamento.

| Distribuidora | Prova | Rede FN/FF | Fases | Categoria de ensaio | Corrente e proteção geral |
|---|---|---|---|---|---|
| CPFL Paulista | [individual-bi](previews/cpfl-paulista/individual-bi.pdf) | 127/220 V | L1-L2 | B1 | I por fase 18.37 A ≤ 63 A do DJ geral |
| CPFL Paulista | [individual-tri](previews/cpfl-paulista/individual-tri.pdf) | 127/220 V | L1-L2-L3 | C1 | I por fase 26.51 A ≤ 63 A do DJ geral |
| CPFL Piratininga | [individual-bi](previews/cpfl-piratininga/individual-bi.pdf) | 127/220 V | L1-L2 | B1 | I por fase 18.37 A ≤ 63 A do DJ geral |
| CPFL Piratininga | [individual-tri](previews/cpfl-piratininga/individual-tri.pdf) | 127/220 V | L1-L2-L3 | C1 | I por fase 26.51 A ≤ 63 A do DJ geral |
| CPFL Santa Cruz | [individual-bi](previews/cpfl-santa-cruz/individual-bi.pdf) | 127/220 V | L1-L2 | B1 | I por fase 18.37 A ≤ 63 A do DJ geral |
| CPFL Santa Cruz | [individual-tri](previews/cpfl-santa-cruz/individual-tri.pdf) | 127/220 V | L1-L2-L3 | C1 | I por fase 26.51 A ≤ 63 A do DJ geral |
| RGE Sul | [individual-bi](previews/rge-sul/individual-bi.pdf) | 127/220 V | L1-L2 | B1 | I por fase 18.37 A ≤ 63 A do DJ geral |
| RGE Sul | [individual-tri](previews/rge-sul/individual-tri.pdf) | 220/380 V | L1-L2-L3 | C7 | I por fase 23.02 A ≤ 40 A do DJ geral |
| Neoenergia Coelba | [individual-bi](previews/neoenergia-coelba/individual-bi.pdf) | 127/220 V | L1-L2 | B0 | I por fase 18.37 A ≤ 50 A do DJ geral |
| Neoenergia Coelba | [individual-tri](previews/neoenergia-coelba/individual-tri.pdf) | 127/220 V | L1-L2-L3 | T0 | I por fase 26.51 A ≤ 50 A do DJ geral |
| Neoenergia Celpe | [individual-mono](previews/neoenergia-celpe/individual-mono.pdf) | 220/380 V | L1-N | M2 | I por fase 18.37 A ≤ 40 A do DJ geral |
| Neoenergia Celpe | [individual-tri](previews/neoenergia-celpe/individual-tri.pdf) | 220/380 V | L1-L2-L3 | T7 | I por fase 23.02 A ≤ 40 A do DJ geral |

## Grupo CPFL

GED 13 v44.0 §§6.12.1–2 pp. 31–33, desenho 14 p. 70 e tabelas 1B/1C pp. 83–84. DPS de entrada tipo II, 275 V, em compartimento de proteção separado da medição, com ligação ao BEP/PE. A nota da p. 32 permite 275 V nas duas classes de rede. Conferir proteção interna, indicador, coordenação, condutores e distância no local. O DPS do inversor continua independente. GED 15303 v13.0 §6.14 p. 30 e Anexo C p. 50 exigem no mínimo duas placas de 130 × 130 mm, com gravação indelével. Uma na tampa com rebites e outra no ponto de entrega, observando locais adicionais. Verificar categoria e fases conforme Anexo H pp. 56–57.

RGE, GED 13 §6.3 p. 12. O caso bifásico só simula rede 127/220 V em área de exceção de Canoas, General Câmara, Nova Santa Rita ou São Leopoldo. Confirmar a tensão com a RGE. Não aplicar o caso bifásico de 220 V entre fases à rede 220/380 V.

## Neoenergia

DIS-NOR-030 rev. 07, §6.12.16 p. 35. Caixa própria do DPS CA após medição e proteção do alimentador. Tabelas 1–2 pp. 61–62 para as entradas de teste. A placa da DIS-NOR-031 §7.11.1 p. 27 mede 250 × 180 mm. Conferir a corrente de cada fase com a proteção geral (§§7.6.3–6 pp. 16–17) e a coordenação entre proteções. As provas têm um inversor usando todas as fases disponíveis, com geração equilibrada no caso trifásico.

Pernambuco. Na simulação monofásica a caixa é polifásica (§6.2.11.2 p. 14), o DJ geral é unipolar e o neutro contínuo (§§6.12.5 e 6.12.12 p. 35). A escolha de 1P para o circuito FV é hipótese de projeto da prova, distinta da regra do DJ geral. Em projeto real requer definição do RT conforme equipamento e instalação.

DIS-NOR-031 rev. 02, §7.8.3 p. 19, descreve disjuntor antes da medição. A DIS-NOR-030 rev. 07, §6.12.1.1 p. 34, determina proteção geral após a medição. A §6.2.11.1 p. 14 remete à 031 para microgeração. A prova conserva a hipótese da 031 e mostra a ressalva. Não foram presumidos dois disjuntores gerais ou uma revogação. Solicitar desenho regional vigente ou esclarecimento formal sobre a posição e a função de cada dispositivo antes de executar.

## Limites da conferência

O status de preview descreve a integridade gráfica. A classificação conforme texto indica a fonte da adaptação. Nenhuma prancha está liberada para execução ou protocolo. A consulta aos portais permaneceu bloqueada por 403. Confirmar a vigência antes de usar em projeto real.

## Histórico anterior às correções

As observações abaixo eram do primeiro conjunto de provas. Os links apontam agora para a nova versão.

### Segunda conferência documental do lote CPFL e Neoenergia

Parecer parcial. As 12 pranchas são estudos. Não liberar para protocolo sem resolver os itens abaixo. Conferência local dos 32 vínculos por SHA-256, com 10 PDFs distintos. Vigência externa não reconfirmada.

| Distribuidora | Prova | Fases individualizadas | Corrente da proteção geral | Pendência específica |
|---|---|---|---|---|
| cpfl-paulista | [individual-bi](previews/cpfl-paulista/individual-bi.dxf) | Sem identificação nominal | Sem valor | DPS do padrão de entrada não identificado |
| cpfl-paulista | [individual-tri](previews/cpfl-paulista/individual-tri.dxf) | Sem identificação nominal | Sem valor | DPS do padrão de entrada não identificado |
| cpfl-piratininga | [individual-bi](previews/cpfl-piratininga/individual-bi.dxf) | Sem identificação nominal | Sem valor | DPS do padrão de entrada não identificado |
| cpfl-piratininga | [individual-tri](previews/cpfl-piratininga/individual-tri.dxf) | Sem identificação nominal | Sem valor | DPS do padrão de entrada não identificado |
| cpfl-santa-cruz | [individual-bi](previews/cpfl-santa-cruz/individual-bi.dxf) | Sem identificação nominal | Sem valor | DPS do padrão de entrada não identificado |
| cpfl-santa-cruz | [individual-tri](previews/cpfl-santa-cruz/individual-tri.dxf) | Sem identificação nominal | Sem valor | DPS do padrão de entrada não identificado |
| rge-sul | [individual-bi](previews/rge-sul/individual-bi.dxf) | Sem identificação nominal | Sem valor | DPS do padrão de entrada não identificado e confirmar 220 V entre fases no local |
| rge-sul | [individual-tri](previews/rge-sul/individual-tri.dxf) | Sem identificação nominal | Sem valor | DPS do padrão de entrada não identificado |
| neoenergia-coelba | [individual-bi](previews/neoenergia-coelba/individual-bi.dxf) | Sem identificação nominal | Sem valor | Verificar categoria e caixa do DPS |
| neoenergia-coelba | [individual-tri](previews/neoenergia-coelba/individual-tri.dxf) | Sem identificação nominal | Sem valor | Verificar categoria e caixa do DPS |
| neoenergia-celpe | [individual-mono](previews/neoenergia-celpe/individual-mono.dxf) | Sem identificação nominal | Sem valor | Verificar categoria e caixa do DPS e definir polaridade do disjuntor FV (1P/2P) |
| neoenergia-celpe | [individual-tri](previews/neoenergia-celpe/individual-tri.dxf) | Sem identificação nominal | Sem valor | Verificar categoria e caixa do DPS |

## CPFL e RGE

ENER-15303-2025-RE-NOR v13.0, B.1 e B.3, pp. 47 e 49. A ordem medição, proteção geral, cargas e geração está coerente. A placa indica 13 × 13 cm como no Anexo C, p. 50. O Anexo H, nota 4, p. 57 pede informar as fases de conexão no projeto. Conferir também a categoria da UC na p. 56.

DIST-13-2025-RE-NOR v44.0, §6.12.2 pp. 31–32 e desenho 14 p. 70. O DPS na saída CA do inversor não demonstra o DPS exigido no padrão de entrada. Confirmar a instalação existente e documentar a posição, a ligação ao PE/BEP e as características do dispositivo. O valor 440 V do circuito FV da RGE trifásica não pode ser transposto para o DPS de entrada especificado em 275 V para 220/380 V. Conferir a tensão municipal pelo §6.3 p. 12.

## Neoenergia

DIS-NOR-031 rev. 02, §§7.6.3–5 pp. 16–17, §7.8.3 p. 19, tabela 1 p. 20 e figura 1 p. 27. Disjuntor geral antes da medição e placa de 25 × 18 cm coerentes. Identificar fases, comparar correntes com o disjuntor geral, conferir a atuação física da interrupção automática e os ensaios do equipamento.

DIS-NOR-030 rev. 07, §6.12.16 p. 35. Confirmar o local do DPS em caixa apropriada ou quadro principal. Tabelas 1 e 2 pp. 61–62. As combinações de ligação são previstas, mas a categoria depende da carga ou demanda da UC.

## Limite do parecer

As exigências de informação no projeto podem ser satisfeitas em peças complementares. Não foram fornecidos dados de campo ou um dossiê de UC real. A ausência na prova não demonstra irregularidade em uma instalação existente.
