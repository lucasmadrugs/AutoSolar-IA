# Energisa | Revisão dos bloqueios

**21/12/2026 · Estudos para conferência do responsável técnico**

A NDU 013 v9.0, §7.2.6, pp. 39–40, aceita **unifilar ou trifilar**. Acima de 10 kW de geração, pede também localização georreferenciada e vista frontal da entrada. O conjunto deve seguir em A1 e PDF, identificar se a geração foi instalada e receber assinatura digital ICP do responsável técnico. O AutoSolar entrega uma minuta. A decisão de protocolar cabe ao RT.

## O que mudou

| Item | Resultado e condição de uso |
| --- | --- |
| Sul-Sudeste monofásica | A tela permitia ficha de 127 V e o motor usava 220 V. O cálculo respeita a ficha de 127 V. Redimensione projetos anteriores. Para rede 220/127 V, a Tabela 5 da NDU 013, p. 45, limita a geração monofásica a 8,8 kW. A capacidade da UC pode ser menor. |
| Trifilar | Estudo A1 opcional baseado no desenho 013.04, p. 75. Três fases, N e PE, um inversor string sem transformação, medição direta e uma string por MPPT. Confira as proteções e os terminais. |
| Planta de situação | Prancha 03B com norte de quadrícula, centroide SIRGAS 2000 / UTM Sul, divisas, ruas, derivação, ramal e entrega. A referência é o desenho 013.11, p. 81. Sem centroide manual e levantamento, a prancha fica pendente. |
| Vista frontal | Na mesma 03B, o desenho utiliza as medidas do padrão no poste, o medidor, os ramais, o aterramento e a placa de 25 × 18 cm. A NDU 013.13, p. 83, é ilustrativa. A aplicação cobre o poste auxiliar metálico com entrada e saída aéreas da NDU 001, desenho 18, pp. 130–131. |
| Acima de 10 kW | O bloqueio fixo virou uma conferência de dados. O motor compara a potência CA dos inversores com 10 kW. Exatamente 10 kW não ativa a exigência adicional. Em 12 kW, o ensaio integrado gerou o ZIP e o PDF com as pranchas. Os demais controles elétricos e de documentação continuam ativos. |

## Decisão sobre o DPS CA

No sentido rede → inversor, o unifilar 013.01 da p. 72 mostra a derivação do DPS CA antes do disjuntor FV. No trifilar 013.04 da p. 75, ela aparece depois. Em **Homologação**, no projeto trifásico, escolha a posição que o RT confirmou para o circuito. Ambos os desenhos seguem essa escolha. Sem confirmação, o unifilar de estudo segue a p. 72 e o trifilar fica bloqueado. Verificar a proteção de retaguarda, a coordenação e a ligação segundo as fichas reais.

## Conferência das provas

As provas usam dados fictícios. Os quatro DXFs reabriram sem erros nem correções no ezdxf. Conferimos o espaço das legendas dos DPS. Não houve interseções entre as caixas de texto nem textos fora da folha nesses quatro arquivos. O PDF integrado de 12 kW tem 18 páginas, com as três A1 nas páginas 9 a 11. As fichas de ensaio não comprovam certificação ou compatibilidade comercial dos equipamentos.

## Como preparar o projeto

1. Confirme distribuidora, endereço, classe, tensão de placa, tensão de atendimento, ligação, fases, disjuntor geral e situação da geração. Na ESS monofásica, selecione a ficha de 127 V e confirme o circuito FV 1P com neutro contínuo. Confira carga e categoria M1, M2 ou M3 na NDU 001 v7.0, Tabela 16, pp. 73–74. Para uma UC com 50 A a 127 V, a potência disponível estimada é 6,35 kW com FP unitário. O motor usa FP 0,99 no cálculo de corrente.
2. Em **Cliente e UC**, confirme a entrada e o centroide medido da implantação. Em **Homologação**, ative o levantamento e confira o vínculo à UC. Informe de 3 a 8 vértices em sequência. Para cada um, escreva o deslocamento a leste e a norte em metros e a rua ou divisa até o próximo ponto. Oeste e sul são negativos. Não repita o primeiro vértice.
3. Identifique a derivação fora do lote, o ramal reto e a entrega na divisa. No memorial, informe a coordenada da entrada. A diferença máxima de 2 m entre essa coordenada e a entrega é uma tolerância do software. O modelo exige que o centroide fique dentro do lote e que os pontos sejam legíveis na escala.
4. Confira as medidas em mm. Pela NDU 001, p. 43, a entrada não medida fica à esquerda e a saída medida à direita. O topo da caixa fica a 1.700 ± 20 mm do piso, p. 53. A p. 54 indica resistência de terra de até 20 Ω e haste de aço cobreado com 2.400 mm e diâmetro indicado como 17,30 mm (3/4”). Confirme o material homologado com o RT. A vista é uma projeção. Revise o arranjo das hastes e a equipotencialização em campo.
5. Confira a placa junto à medição, em PVC ou acrílico de pelo menos 1 mm, tinta anticorrosiva e sem adesivo (NDU 013, p. 66). Salve a configuração e baixe os arquivos. Confira os dados da planilha com macros desabilitadas e os circuitos das pranchas antes de assinar.

## Quando é necessário trabalho manual

| Situação | Material para a revisão do RT |
| --- | --- |
| Muro, mureta, ramal subterrâneo, poste de outro tipo ou planta fora do recorte | Prancha própria com levantamento, categoria e cotas reais. Ver desenhos específicos da NDU 001. A configuração de poste aéreo não se aplica. |
| ESS 254 V e redes divergentes | Parecer da distribuidora sobre rede, fases, categoria e equipamentos. A Tabela 8, p. 46, prevê 254 V até 23 kW em condições específicas. O desenho de 127 V não é intercambiável. |
| Transformador, bateria, ampliação, vários inversores, microinversores, medição indireta ou circuitos paralelos | Fornecer esquema real, proteções, dados dos ramais e fichas dos equipamentos. Conferir 013.01, 013.05 e 013.14–24 conforme o arranjo. Para ampliação, incluir o projeto aprovado. |
| Grid Zero ou limitação | Anexo VI (SCPI, pp. 106–108) ou VII (SCLPI, pp. 109–112) da NDU 013. Conferir ajustes e assinaturas do acessante e RT. |
| Agrupamento, MT e minigeração | Para agrupamento ou EMUC, obter a NDU 003 vigente e o esquema de medição. Para MT ou minigeração, aplicar a NDU 015 e elaborar o projeto específico. |

**Vigência pendente.** A conferência usou os PDFs locais. O proxy recusou as duas tentativas de acessar o [portal da Energisa](https://www.energisa.com.br/normas-tecnicas) com CONNECT 403. As datas de início e de histórico da NDU 013 divergem. Confirmar a edição vigente antes do protocolo.
