"""Guia de exigências de campo validado na norma oficial da Enel SP (GRI-0005 v05 / GRI-0017 v02)."""
from __future__ import annotations

from ..manifest import (
    FonteOficialNorma,
    GuiaExigenciasConcessionaria,
    ItemExigenciaConcessionaria,
    PlacaAdvertenciaGuia,
    PontoAusenteNaNorma,
    build_pending_requirements_guide,
    default_email_channel_status,
)

_NORMA_GRI_0005 = "GRI-EDBR-CNC-GRI-0005 (CNC-NDBR-DBR-18-0122-EDBR)"
_VERSAO_GRI_0005 = "Versão 05 · 30/07/2024"
_URL_GRI_0005 = (
    "https://www.enel.com.br/content/dam/enel-br/megamenu/normas-tecnicas/normas-sp/2023/"
    "especificacao-tenica-de-conexao/"
    "Conexao%20de%20Micro%20e%20Minigeracao%20Distribuida%20ao%20Sistema%20Eletrico%20da%20Enel%20Grids%20Brasil.pdf"
)

_NORMA_GRI_0017 = "GRI-EDBR-CNC-GRI-0017 (CNC-NDBR-DBR-24-1569-EDBR)"
_VERSAO_GRI_0017 = "Versão 02 · 06/03/2025"
_URL_ENEL_NORMAS = "https://www.enel.com.br/pt-saopaulo/normas-tecnicas.html"

_URL_VISTORIA_VIRTUAL = "https://www.enel.com.br/pt-saopaulo/Para_Voce/vistoria-virtual.html"

_NORMA_INMETRO_515 = "Portarias INMETRO nº 140/2022 e nº 515/2023"
_VERSAO_INMETRO_515 = "DOU 16/11/2023 · Seção 1"
_URL_INMETRO = (
    "https://www.gov.br/inmetro/pt-br/acesso-a-informacao/perguntas-frequentes/"
    "avaliacao-da-conformidade/sistemas-e-equipamentos-para-energia-fotovoltaica/"
    "quais-portarias-e-documentos-devem-ser-observados-para-a-regularizacao-desses-equipamentos"
)


def build_requirements_guide(code: str, utility_key: str) -> GuiaExigenciasConcessionaria:
    """Retorna o guia validado exclusivamente para ENEL-SP; demais distribuidoras seguem pendentes."""
    if code != "ENEL-SP":
        return build_pending_requirements_guide(
            utility_key=utility_key,
            code=code,
            display_name=utility_key,
            modulo_id=f"enel/{code.lower()}",
            aviso_custom=(
                "As exigências de campo desta distribuidora estadual ainda não foram validadas "
                "item a item na norma oficial e nas orientações locais. Nenhum requisito foi "
                "copiado de outra área de concessão."
            ),
        )

    return GuiaExigenciasConcessionaria(
        status="validado_norma_oficial",
        modulo_id="enel/gri-edbr-cnc-gri-0005-v05",
        distribuidora_chave=utility_key,
        distribuidora_codigo=code,
        distribuidora_nome="Enel SP",
        escopo_validado="Microgeração fotovoltaica BT ≤ 75 kW (rede aérea/radial, sem secundário reticulado)",
        aviso_honesto=(
            "Conteúdo extraído da GRI-EDBR-CNC-GRI-0005 Versão 05 (30/07/2024, 52 págs.), "
            "GRI-EDBR-CNC-GRI-0017 Versão 02 (06/03/2025, 207 págs.) e página oficial de Vistoria Virtual. "
            "Confirme eventuais revisões posteriores no portal oficial antes do protocolo."
        ),
        data_validacao="2027-01-01",
        normas_base=[
            FonteOficialNorma(
                norma=_NORMA_GRI_0005,
                versao=_VERSAO_GRI_0005,
                item="Texto integral (SHA-256 aa2bbd9d…742b9)",
                pagina="52 págs.",
                url_oficial=_URL_GRI_0005,
            ),
            FonteOficialNorma(
                norma=_NORMA_GRI_0017,
                versao=_VERSAO_GRI_0017,
                item="Fornecimento BT individual",
                pagina="207 págs.",
                url_oficial=_URL_ENEL_NORMAS,
            ),
            FonteOficialNorma(
                norma="Portal Oficial Enel SP — Vistoria Virtual",
                versao="Consultado em 2027-01-01",
                item="Orientações de Visita Virtual (§7.3.10.1)",
                pagina="Página oficial",
                url_oficial=_URL_VISTORIA_VIRTUAL,
            ),
            FonteOficialNorma(
                norma=_NORMA_INMETRO_515,
                versao=_VERSAO_INMETRO_515,
                item="Art. 2º, inciso I (AFCI / IEC 63027)",
                pagina="pp. 26–27",
                url_oficial=_URL_INMETRO,
            ),
        ],
        placa_advertencia=PlacaAdvertenciaGuia(
            titulo="Adesivo Interno (Preferencial) ou Placa de Sinalização Externa",
            modelo_visual="enel_adesivo_ou_retangular",
            texto_linhas=["CUIDADO", "RISCO DE CHOQUE ELÉTRICO", "GERAÇÃO PRÓPRIA"],
            dimensoes=(
                "Prioridade: adesivo interno na caixa de medição (sem cota fixa no texto; Desenho 03 Fig. 5 "
                "ilustra 'CUIDADO GERAÇÃO'). Alternativa externa se inviável o adesivo: Figura 3 (p. 39) cota "
                "25 × 18 cm (250 × 180 mm); o texto da p. 40 cita 140 × 270 mm."
            ),
            material=(
                "Preferencial: adesivo na parte interna da caixa de medição. Alternativa externa (pp. 39–40): "
                "chapa galvalume nº 22 USG (0,79 mm) / espessura 2 mm com fundo anticorrosivo ≥ 30 µm (p. 39) "
                "ou chapa de fibra de vidro resistente a intempéries e corrosão (p. 40); fundo amarelo em epóxi, "
                "letras pretas em tinta eletrostática em pó e cantos arredondados."
            ),
            quantidade_minima=1,
            fixacao=(
                "Instalar adesivo na parte interna da caixa de medição em local visível que não prejudique leitura "
                "nem inspeção (Desenho 03 Fig. 5, p. 48). Somente quando não for possível aplicar o adesivo, "
                "instalar placa externa conforme Figura 3 / Nota 1 do Desenho 03 (p. 49)."
            ),
            proibicoes=[
                "É expressamente PROIBIDA a perfuração da caixa de medição para fixação da sinalização (§7.7.1, p. 39).",
                "A sinalização não pode prejudicar a leitura da medição nem a realização da inspeção (§7.7.1, p. 39).",
            ],
            observacao_divergencia=(
                "Divergência interna registrada na própria GRI-EDBR-CNC-GRI-0005 Versão 05 (§7.7.1, pp. 39–40): "
                "a Figura 3 (p. 39) apresenta cotas 25 × 18 cm com especificação em chapa galvalume, enquanto a "
                "continuação na p. 40 especifica fibra de vidro 140 × 270 mm. Priorize o adesivo interno sem perfurar "
                "a caixa e confirme o padrão da placa alternativa com a distribuidora antes de fabricar."
            ),
            fontes=[
                FonteOficialNorma(
                    norma=_NORMA_GRI_0005,
                    versao=_VERSAO_GRI_0005,
                    item="§7.7, §7.7.1, Figura 3 e Anexo F Desenho 03",
                    pagina="pp. 39–40 e 48–49",
                    url_oficial=_URL_GRI_0005,
                ),
                FonteOficialNorma(
                    norma=_NORMA_GRI_0017,
                    versao=_VERSAO_GRI_0017,
                    item="§7.4.6.1",
                    pagina="p. 29",
                    url_oficial=_URL_ENEL_NORMAS,
                ),
            ],
        ),
        itens=[
            # Fase 1 — Antes de comprar / instalar
            ItemExigenciaConcessionaria(
                id="enelsp-pre-tensao-reticulado",
                fase="antes_comprar_instalar",
                titulo="Conferir tensão BT, limite ≤ 75 kW e restrição de rede reticulada",
                resumo=(
                    "Verifique a tensão nominal da unidade (220/127 V, 240/120 V ou 120/208 V) e se o imóvel "
                    "está na área do Sistema Subterrâneo Reticulado, onde a injeção pode ser impedida ou limitada "
                    "(exigindo controle de exportação sem injeção e relé ANSI 32). É vedada a divisão da central em unidades menores."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todas as microgerações BT até 75 kW.",
                categoria="padrao_entrada",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="Tabela 1, Tabela 2, Tabela 5 Nota 2, §7.2.6.8 e §7.4.2.1",
                        pagina="pp. 13–15, 18–19 e 27",
                        url_oficial=_URL_GRI_0005,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="enelsp-pre-inversor-inmetro",
                fase="antes_comprar_instalar",
                titulo="Inversor certificado pela Portaria INMETRO nº 140/2022",
                resumo=(
                    "Para potência nominal do inversor ≤ 75 kW, é obrigatória conformidade com a Portaria INMETRO "
                    "nº 140/2022. Apresente o número de registro de concessão do INMETRO ou relatório de ensaio "
                    "em língua portuguesa correspondente ao modelo e à tensão nominal de conexão."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todos os inversores até 75 kW.",
                categoria="equipamento",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="Tabela 10 Nota 4, §7.4.3.1 Tabela 11, §7.6.1.4 e Anexo A item 3.4",
                        pagina="pp. 26–28, 33 e 43",
                        url_oficial=_URL_GRI_0005,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="enelsp-pre-afci-recomendado",
                fase="antes_comprar_instalar",
                titulo="Proteção contra arco elétrico (AFCI) no circuito CC",
                resumo=(
                    "A norma técnica da distribuidora recomenda expressamente prever proteção AFCI contra arcos "
                    "em série no circuito CC (integrada ao inversor ou por dispositivo específico, conforme ABNT NBR 16690). "
                    "Como a Portaria INMETRO nº 515/2023 incorporou o ensaio IEC 63027:2023 à Portaria 140/2022, "
                    "confira a presença do recurso no modelo adquirido."
                ),
                obrigatoriedade="recomendado",
                quando_aplica="Recomendado na GRI-0005 v05 para sistemas fotovoltaicos CC.",
                categoria="equipamento",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="§7.6.1.6 Nota 2",
                        pagina="p. 33",
                        url_oficial=_URL_GRI_0005,
                    ),
                    FonteOficialNorma(
                        norma=_NORMA_INMETRO_515,
                        versao=_VERSAO_INMETRO_515,
                        item="Art. 2º, inciso I (IEC 63027:2023)",
                        pagina="pp. 26–27",
                        url_oficial=_URL_INMETRO,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="enelsp-pre-materiais-homologados",
                fase="antes_comprar_instalar",
                titulo="Materiais homologados e liberação prévia quando aplicável",
                resumo=(
                    "Todos os materiais e equipamentos do padrão de entrada (caixa de medição e caixa de proteção/disjuntor) "
                    "devem ser de fornecedores homologados. Quando houver ligação nova ou acréscimo de carga > 38 kW, "
                    "recomenda-se comprar e executar adequações do padrão somente após a liberação do projeto."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Sempre que houver fornecimento ou adequação do padrão de entrada.",
                categoria="padrao_entrada",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="§§7.3.7.4–7.3.7.5",
                        pagina="p. 24",
                        url_oficial=_URL_GRI_0005,
                    ),
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0017,
                        versao=_VERSAO_GRI_0017,
                        item="§7.8.1 Tabela 4 e §7.10.3",
                        pagina="pp. 35 e 38",
                        url_oficial=_URL_ENEL_NORMAS,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="enelsp-pre-documentacao-anexo-a",
                fase="antes_comprar_instalar",
                titulo="Documentação obrigatória para solicitação de conexão",
                resumo=(
                    "Prepare: Anexo A preenchido, ART/TRT (projeto e execução), Diagrama Unifilar e de Blocos "
                    "com Memorial Descritivo, certificado ou registro INMETRO do inversor, dados de registro ANEEL, "
                    "lista de UCs beneficiárias/rateio (quando aplicável) e aprovação prévia de projeto para potência > 10 kW."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todas as solicitações de microgeração; aprovação prévia indicada na Tabela 10 para > 10 kW.",
                categoria="documentacao",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="§7.3.12 Tabela 10 e Anexo A",
                        pagina="pp. 26–27 e 42–43",
                        url_oficial=_URL_GRI_0005,
                    ),
                ],
            ),
            # Fase 2 — Na instalação
            ItemExigenciaConcessionaria(
                id="enelsp-inst-sinalizacao-sem-perfurar",
                fase="instalacao",
                titulo="Aplicar adesivo interno sem perfurar a caixa de medição",
                resumo=(
                    "Instale o adesivo de sinalização na parte interna da caixa de medição sem prejudicar a "
                    "leitura nem a inspeção. Somente quando inviável o adesivo, use a placa externa (ver quadro "
                    "de sinalização e nota de divergência entre pp. 39 e 40). Nunca perfure a caixa."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todas as unidades com microgeração distribuída BT.",
                categoria="sinalizacao",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="§7.7, §7.7.1, Figura 3 e Anexo F Desenho 03",
                        pagina="pp. 39–40 e 48–49",
                        url_oficial=_URL_GRI_0005,
                    ),
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0017,
                        versao=_VERSAO_GRI_0017,
                        item="§7.4.6.1",
                        pagina="p. 29",
                        url_oficial=_URL_ENEL_NORMAS,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="enelsp-inst-padrao-dsv-acesso",
                fase="instalacao",
                titulo="Acesso ao inversor, leitura externa e dispensa de DSV em BT com inversor",
                resumo=(
                    "Em microgeração BT com inversor, o Dispositivo de Seccionamento Visível (DSV) externo é "
                    "dispensado (exigido apenas na forma sem inversor). Instale o inversor em local apropriado "
                    "e acessível. O padrão de entrada deve permitir leitura pela via pública; em UC existente sem "
                    "aumento de potência, adequação só é exigida por descumprimento da época, inviabilidade técnica ou risco."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Microgeração BT conectada por inversor eletrônico.",
                categoria="padrao_entrada",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="Definições, §7.4.3.1 Notas, §7.4.4.2, §7.5.3, §7.6.1.5 e Anexo F Notas 2 e 4",
                        pagina="pp. 7, 28–29, 31, 33 e 49",
                        url_oficial=_URL_GRI_0005,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="enelsp-inst-dps-aterramento",
                fase="instalacao",
                titulo="DPS interno e sistema de aterramento do padrão individual",
                resumo=(
                    "Preveja DPS nas instalações internas conforme ABNT NBR 5410 e NBR 5419. No padrão individual, "
                    "instale haste de aterramento (NBR 13571) a até 0,50 m da projeção da caixa de medição, "
                    "com condutor de cobre nu classe 2 sem emendas, conector protegido por massa calafetadora e caixa de inspeção."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Instalações internas (sempre) e padrão individual quando executado/adequado.",
                categoria="protecao",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="§7.6.1.6 e Nota 1",
                        pagina="p. 33",
                        url_oficial=_URL_GRI_0005,
                    ),
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0017,
                        versao=_VERSAO_GRI_0017,
                        item="§7.17.1 e §7.18",
                        pagina="pp. 69–70",
                        url_oficial=_URL_ENEL_NORMAS,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="enelsp-inst-protecoes-anti-ilhamento",
                fase="instalacao",
                titulo="Proteções da Tabela 13, anti-ilhamento (≤ 2 s) e reconexão (≥ 180 s)",
                resumo=(
                    "Atenda os requisitos mínimos da Tabela 13 para ≤ 75 kW (funções podem ficar integradas no "
                    "inversor, dispensando redundância externa). É proibido usar salto de vetor em inversores. "
                    "Anti-ilhamento em até 2 s (NBR IEC 62116 / NBR 16149), corte de injeção CC > 0,5% In em 1 s, "
                    "reconexão apenas após 180 s de rede normal e suportabilidade a religamento fora de fase."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Microgeração BT conectada via conversor eletrônico (≤ 75 kW).",
                categoria="protecao",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="Tabela 13, §7.6.1.5 e §§7.6.3.1–7.6.3.8",
                        pagina="pp. 32–33 e 36–39",
                        url_oficial=_URL_GRI_0005,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="enelsp-inst-proibicao-injecao-sem-autorizacao",
                fase="instalacao",
                titulo="Proibido gerar ou injetar antes da autorização prévia",
                resumo=(
                    "Não é permitida a instalação/injeção de geração distribuída sem prévia autorização da "
                    "distribuidora. Em caso de deficiência técnica ou risco iminente à segurança, o fornecimento "
                    "pode ser interrompido preventivamente de imediato."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todas as unidades consumidoras com geração distribuída.",
                categoria="seguranca",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0017,
                        versao=_VERSAO_GRI_0017,
                        item="§7.4.6.1",
                        pagina="p. 29",
                        url_oficial=_URL_ENEL_NORMAS,
                    ),
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="§7.7.2",
                        pagina="p. 40",
                        url_oficial=_URL_GRI_0005,
                    ),
                ],
            ),
            # Fase 3 — Para vistoria
            ItemExigenciaConcessionaria(
                id="enelsp-vist-presencial-ou-virtual",
                fase="vistoria",
                titulo="Vistoria presencial ou Visita Virtual (prazo BT: 5 dias úteis)",
                resumo=(
                    "O prazo de vistoria e ligação em BT é de 5 dias úteis, podendo ocorrer presencialmente ou "
                    "por Visita Virtual. Quando agendada na modalidade virtual: esteja no imóvel com celular "
                    "Android 6.0+ ou iOS 11+ com internet, abra o link recebido por SMS, autorize câmera e localização "
                    "e mostre a instalação ao técnico para captura das imagens e emissão do relatório."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todas as solicitações de vistoria BT.",
                categoria="vistoria",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="Definições, §7.3.10 Tabela 8 e §7.3.10.1",
                        pagina="pp. 12 e 25",
                        url_oficial=_URL_GRI_0005,
                    ),
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0017,
                        versao=_VERSAO_GRI_0017,
                        item="§7.10.4",
                        pagina="p. 38",
                        url_oficial=_URL_ENEL_NORMAS,
                    ),
                    FonteOficialNorma(
                        norma="Portal Oficial Enel SP — Vistoria Virtual",
                        versao="Consultado em 2027-01-01",
                        item="Passo a passo da chamada de vídeo",
                        pagina="Página oficial",
                        url_oficial=_URL_VISTORIA_VIRTUAL,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="enelsp-vist-aterramento-sinalizacao",
                fase="vistoria",
                titulo="Haste de aterramento acessível e sinalização instalada sem perfuração",
                resumo=(
                    "O ponto de conexão do condutor à haste de aterramento deve permanecer acessível durante a "
                    "vistoria do padrão (só cubra/recomponha o piso após liberação). Confirme o adesivo interno "
                    "(ou placa alternativa) aplicado sem perfurar a caixa de medição."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Durante a vistoria presencial ou por vídeo.",
                categoria="vistoria",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0017,
                        versao=_VERSAO_GRI_0017,
                        item="§7.18",
                        pagina="p. 70",
                        url_oficial=_URL_ENEL_NORMAS,
                    ),
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="§7.7.1 e Anexo F",
                        pagina="pp. 39–40 e 48–49",
                        url_oficial=_URL_GRI_0005,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="enelsp-vist-ajustes-inspecao",
                fase="vistoria",
                titulo="Envio prévio de ajustes de proteção e direito de inspeção",
                resumo=(
                    "Quando aplicáveis ajustes de proteção, apresente-os até o dia anterior à vistoria (sem obras) "
                    "ou com pelo menos 30 dias de antecedência (com obras). A distribuidora pode verificar a "
                    "calibração, operação e registro de eventos dos dispositivos de proteção."
                ),
                obrigatoriedade="condicional",
                quando_aplica="Quando o projeto exigir estudo/ajustes de proteção específicos.",
                categoria="protecao",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="§7.6.3 e §7.7.2",
                        pagina="pp. 34 e 40",
                        url_oficial=_URL_GRI_0005,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="enelsp-vist-medidor-bidirecional",
                fase="vistoria",
                titulo="Troca pelo medidor bidirecional sem custo na microgeração",
                resumo=(
                    "Na microgeração distribuída, a distribuidora é responsável por adquirir, instalar e operar "
                    "o medidor bidirecional sem custos ao acessante, adequando a medição e iniciando a compensação "
                    "no prazo de aprovação do ponto de conexão."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Microgeração distribuída (≤ 75 kW).",
                categoria="vistoria",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GRI_0005,
                        versao=_VERSAO_GRI_0005,
                        item="§7.5.1, §7.5.3 e §7.5.5",
                        pagina="pp. 30–31",
                        url_oficial=_URL_GRI_0005,
                    ),
                ],
            ),
        ],
        pontos_nao_previstos_na_norma=[
            PontoAusenteNaNorma(
                topico="Foto prévia do disjuntor",
                constatacao=(
                    "Não consta como anexo prévio obrigatório na Tabela 10 (p. 26) nem no Anexo A (pp. 42–43) "
                    "da GRI-EDBR-CNC-GRI-0005 Versão 05. Na Visita Virtual (§7.3.10.1, p. 25), o próprio técnico "
                    "registra as imagens ao vivo por chamada de vídeo."
                ),
                normas_verificadas=[f"{_NORMA_GRI_0005} {_VERSAO_GRI_0005}"],
            ),
            PontoAusenteNaNorma(
                topico="Relatório fotográfico formal",
                constatacao=(
                    "Não há previsão de envio de relatório fotográfico formal na GRI-EDBR-CNC-GRI-0005 Versão 05 "
                    "(52 págs.) nem na GRI-EDBR-CNC-GRI-0017 Versão 02 (207 págs.)."
                ),
                normas_verificadas=[f"{_NORMA_GRI_0005} {_VERSAO_GRI_0005}", f"{_NORMA_GRI_0017} {_VERSAO_GRI_0017}"],
            ),
            PontoAusenteNaNorma(
                topico="Vídeo de ensaio anti-ilhamento",
                constatacao=(
                    "Não há exigência de envio de vídeo de ensaio anti-ilhamento na GRI-EDBR-CNC-GRI-0005 Versão 05 "
                    "(a única ocorrência da palavra 'vídeo' está na definição LGPD de dado biométrico, p. 7). "
                    "O anti-ilhamento (≤ 2 s, NBR IEC 62116 / NBR 16149) é comprovado pelo registro INMETRO ou relatório "
                    "de ensaio em língua portuguesa (§7.6.1.4 p. 33, §7.6.3.5 p. 38 e Anexo A item 3.4 p. 43)."
                ),
                normas_verificadas=[f"{_NORMA_GRI_0005} {_VERSAO_GRI_0005}"],
            ),
        ],
        envio_email=default_email_channel_status(),
    )
