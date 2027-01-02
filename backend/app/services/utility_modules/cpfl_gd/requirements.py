"""Guia de exigências de campo validado na norma oficial do Grupo CPFL (SP BT até 75 kW)."""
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
from . import RGE_CODE, SP_CODES
from .profiles import PROFILES

_NORMA_GED_15303 = "GED 15303 (ENER-15303-2025-RE-NOR)"
_VERSAO_GED_15303 = "v13.0 · 22/12/2025"
_URL_PORTAL_CPFL = "https://www.cpfl.com.br/mini-e-microgeracao"

_NORMA_GED_13 = "GED 13 (DIST-13-2025-RE-NOR)"
_VERSAO_GED_13 = "v44.0 · 04/08/2025"

_NORMA_INMETRO_140_515 = "Portarias INMETRO nº 140/2022 e nº 515/2023"
_VERSAO_INMETRO_515 = "DOU 16/11/2023 · Seção 1"
_URL_INMETRO = (
    "https://www.gov.br/inmetro/pt-br/acesso-a-informacao/perguntas-frequentes/"
    "avaliacao-da-conformidade/sistemas-e-equipamentos-para-energia-fotovoltaica/"
    "quais-portarias-e-documentos-devem-ser-observados-para-a-regularizacao-desses-equipamentos"
)


def build_requirements_guide(code: str, utility_key: str) -> GuiaExigenciasConcessionaria:
    """Retorna o guia validado exclusivamente para distribuidoras SP (Paulista, Piratininga e Santa Cruz)."""
    if code == RGE_CODE or code not in SP_CODES:
        profile = PROFILES.get(code)
        display_name = profile.name if profile else utility_key
        return build_pending_requirements_guide(
            utility_key=utility_key,
            code=code,
            display_name=display_name,
            modulo_id="cpfl/ged-15303-v13/rge" if code == RGE_CODE else f"cpfl/{code.lower()}",
            aviso_custom=(
                "Perfil de estudo separado. Particularidades locais desta área de concessão ainda "
                "não foram validadas item a item para o guia de campo; nenhuma regra de outra "
                "distribuidora foi importada."
            ),
        )

    profile = PROFILES[code]
    tensao_local_nota = (
        "Na área de concessão CPFL Paulista, 220/380 V aplica-se exclusivamente aos municípios "
        "de Lins e Piratininga (Tabela 1 e notas, p. 6)."
        if code == "CPFL-P"
        else "Confirmar a classe de tensão secundária local na fatura e na Tabela 1 da norma."
    )

    return GuiaExigenciasConcessionaria(
        status="validado_norma_oficial",
        modulo_id="cpfl/ged-15303-v13",
        distribuidora_chave=utility_key,
        distribuidora_codigo=code,
        distribuidora_nome=profile.name,
        escopo_validado="Microgeração fotovoltaica BT ≤ 75 kW (medição direta, unidade existente)",
        aviso_honesto=(
            "Conteúdo extraído da GED 15303 v13.0 (22/12/2025, 65 págs.) e GED 13 v44.0 (04/08/2025, 93 págs.) "
            "versionadas no acervo do projeto. Confirme eventuais revisões posteriores no portal oficial antes do protocolo."
        ),
        data_validacao="2027-01-01",
        normas_base=[
            FonteOficialNorma(
                norma=_NORMA_GED_15303,
                versao=_VERSAO_GED_15303,
                item="Texto integral (SHA-256 f73816e2…3c21f)",
                pagina="65 págs.",
                url_oficial=_URL_PORTAL_CPFL,
            ),
            FonteOficialNorma(
                norma=_NORMA_GED_13,
                versao=_VERSAO_GED_13,
                item="Fornecimento BT (SHA-256 f3f9516e…d17a)",
                pagina="93 págs.",
                url_oficial=_URL_PORTAL_CPFL,
            ),
            FonteOficialNorma(
                norma=_NORMA_INMETRO_140_515,
                versao=_VERSAO_INMETRO_515,
                item="Art. 2º, inciso I (AFCI / IEC 63027)",
                pagina="pp. 26–27",
                url_oficial=_URL_INMETRO,
            ),
        ],
        placa_advertencia=PlacaAdvertenciaGuia(
            titulo="Placa de Advertência — Padrão quadrado 13 × 13 cm",
            modelo_visual="cpfl_quadrada_13x13",
            texto_linhas=["CUIDADO", "RISCO DE CHOQUE ELÉTRICO", "GERAÇÃO PRÓPRIA"],
            dimensoes="13 × 13 cm (130 × 130 mm), formato quadrado com cantos arredondados",
            material=(
                "Aço inoxidável, alumínio anodizado ou material não metálico resistente aos raios UV, "
                "com gravação indelével; fundo amarelo, tarja superior preta ('CUIDADO' em amarelo) "
                "e demais dizeres em preto."
            ),
            quantidade_minima=2,
            fixacao=(
                "Mínimo 2 placas permanentes: (1) obrigatoriamente na tampa externa da caixa do medidor "
                "fixada por meio de REBITES; (2) no ponto de entrega — aérea: postinho, parede ou cabine "
                "com buchas de passagem do lado da via pública; edifício/medição agrupada: ponto de entrega "
                "(poste) e caixa de distribuição se houver; subterrânea: fachada próximo ao número do imóvel "
                "ou parte mais alta do duto no poste da distribuidora."
            ),
            proibicoes=[
                "Não utilizar material sem gravação indelével ou sem resistência aos raios UV.",
                "Não omitir a fixação por rebites na tampa da caixa do medidor nem a segunda placa no ponto de entrega.",
            ],
            fontes=[
                FonteOficialNorma(
                    norma=_NORMA_GED_15303,
                    versao=_VERSAO_GED_15303,
                    item="§6.14 e Anexo C",
                    pagina="pp. 30 e 50",
                    url_oficial=_URL_PORTAL_CPFL,
                )
            ],
        ),
        itens=[
            # Fase 1 — Antes de comprar / instalar
            ItemExigenciaConcessionaria(
                id="cpfl-pre-potencia-anexo-h",
                fase="antes_comprar_instalar",
                titulo="Tensão local, potência disponibilizada e teto do Anexo H",
                resumo=(
                    "Antes de fechar o kit, confirme a tensão secundária, a categoria do padrão de entrada "
                    "e o limite do Anexo H para a somatória da potência nominal de todos os inversores. "
                    f"É vedada a divisão da central em unidades menores. {tensao_local_nota}"
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todas as microgerações BT até 75 kW.",
                categoria="padrao_entrada",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.3 Tabela 1 e Anexo H",
                        pagina="pp. 5–6 e 56–57",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                    FonteOficialNorma(
                        norma=_NORMA_GED_13,
                        versao=_VERSAO_GED_13,
                        item="Anexo II — Tabelas 1A, 1B e 1C",
                        pagina="pp. 83–84",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="cpfl-pre-inversor-inmetro-afci",
                fase="antes_comprar_instalar",
                titulo="Inversor com registro INMETRO, função AFCI e certificado de ensaios",
                resumo=(
                    "Para inversores até 75 kW, a norma exige registro válido no INMETRO, função de "
                    "interrupção de arco elétrico (AFCI) e apresentação do certificado do fabricante "
                    "com destaque para os ensaios ABNT (NBR 16149, NBR 16150 e NBR IEC 62116). "
                    "Certificados estrangeiros exigem declaração do fabricante atestando equivalência integral às normas brasileiras."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todos os projetos com inversor até 75 kW (sem dispensa abaixo de 10 kW).",
                categoria="equipamento",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.8.6, §6.19 e §9.2",
                        pagina="pp. 12, 35–36 e 65",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                    FonteOficialNorma(
                        norma=_NORMA_INMETRO_140_515,
                        versao=_VERSAO_INMETRO_515,
                        item="Art. 2º, inciso I (IEC 63027:2023)",
                        pagina="pp. 26–27",
                        url_oficial=_URL_INMETRO,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="cpfl-pre-documentacao-servico60",
                fase="antes_comprar_instalar",
                titulo="Dossiê documental completo para o Serviço 60",
                resumo=(
                    "Reúna antes do protocolo: documento de identificação do consumidor (RG/CNH e CPF; "
                    "ou Contrato/Estatuto Social, ata e CNPJ para PJ), registro profissional válido e ART/TRT "
                    "de projeto e execução, Anexo E assinado, Anexo F (ou campos estruturados no Serviço 60), "
                    "diagrama unifilar (Anexo B.1), certificado do inversor em PDF, procuração registrada em "
                    "cartório quando houver procurador e Anexo G quando houver rateio."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todas as solicitações de microgeração BT no portal Projetos Particulares.",
                categoria="documentacao",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.8.3, §6.8.17 Tabela Técnica e Tabela Comercial",
                        pagina="pp. 10–11, 18 e 20–22",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="cpfl-pre-padrao-dps",
                fase="antes_comprar_instalar",
                titulo="Avaliar adequação da caixa do medidor e DPS no padrão de entrada",
                resumo=(
                    "Verifique se o padrão existente comporta o medidor bidirecional. Em UC existente "
                    "sem mudança do padrão de entrada, o DPS não configura inviabilidade técnica nem precisa "
                    "ser exigido isoladamente. Em ligação nova ou reforma do padrão, o DPS Tipo II 275 V "
                    "torna-se obrigatório conforme a GED 13."
                ),
                obrigatoriedade="condicional",
                quando_aplica="Obrigatório apenas se houver ligação nova ou reforma do padrão de entrada.",
                categoria="padrao_entrada",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.18 e §6.20",
                        pagina="pp. 35 e 39–40",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                    FonteOficialNorma(
                        norma=_NORMA_GED_13,
                        versao=_VERSAO_GED_13,
                        item="§§6.12.1–6.12.2 e Desenho 14",
                        pagina="pp. 31–33 e 70",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="cpfl-pre-fotos-padrao-disjuntor",
                fase="antes_comprar_instalar",
                titulo="Fotos do padrão de entrada e do disjuntor geral",
                resumo=(
                    "A norma classifica duas fotos como NÃO obrigatórias para microgeração BT em UC existente, "
                    "mas recomenda o envio para dar celeridade à análise: (1) vista ampla do padrão de entrada "
                    "mostrando a caixa do medidor; (2) foto do dispositivo de proteção geral (disjuntor). "
                    "Em ligação nova com aprovação prévia de projeto, a localização e fotos passam a ser exigidas quando houver."
                ),
                obrigatoriedade="recomendado",
                quando_aplica="Recomendado em microgeração BT existente; aplicável quando houver ligação nova com aprovação prévia.",
                categoria="documentacao",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.8.3, §6.8.4 e §6.8.17 Tabela Microgeração itens 8 e 9",
                        pagina="pp. 11 e 18",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                ],
            ),
            # Fase 2 — Na instalação
            ItemExigenciaConcessionaria(
                id="cpfl-inst-placas-13x13",
                fase="instalacao",
                titulo="Instalar no mínimo 2 placas de advertência 13 × 13 cm",
                resumo=(
                    "Fixe permanentemente uma placa 13 × 13 cm (gravação indelével em aço inox, alumínio "
                    "anodizado ou material não metálico resistente a UV) na tampa externa da caixa do medidor "
                    "com REBITES e outra no ponto de entrega, observando os pontos adicionais para entrada "
                    "aérea, medição agrupada ou ponto subterrâneo."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todas as instalações de microgeração e minigeração.",
                categoria="sinalizacao",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.14 e Anexo C",
                        pagina="pp. 30 e 50",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="cpfl-inst-unifilar-protecoes-sem-dsv",
                fase="instalacao",
                titulo="Executar conforme unifilar BT e proteções da Tabela 2 (sem DSV externo)",
                resumo=(
                    "Siga a topologia do Anexo B.1. Em BT com inversor, as funções de seccionamento e "
                    "interrupção automática são exercidas pelo próprio inversor (o DSV visível com lacre "
                    "aplica-se à média tensão). É vedado religamento automático (ANSI 79) no circuito de "
                    "paralelismo, e a injeção de componente CC > 0,5% da corrente nominal deve cessar em até 1 s."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Microgeração BT conectada por inversor eletrônico (≤ 75 kW).",
                categoria="protecao",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.17, §6.19 Tabela 2 e Anexo B.1",
                        pagina="pp. 33–39 e 47",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="cpfl-inst-dps-reforma",
                fase="instalacao",
                titulo="Montagem do DPS Tipo II no padrão (quando houver reforma ou ligação nova)",
                resumo=(
                    "Se a obra incluir ligação nova ou reforma do padrão de entrada, instale o DPS Tipo II "
                    "(275 V) em compartimento de proteção separado da medição, ligado ao BEP/PE com condutores "
                    "≤ 500 mm (mínimo 4 mm² em cobre ou 6 mm² em alumínio)."
                ),
                obrigatoriedade="condicional",
                quando_aplica="Somente em ligação nova ou reforma do padrão de entrada.",
                categoria="padrao_entrada",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.18",
                        pagina="p. 35",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                    FonteOficialNorma(
                        norma=_NORMA_GED_13,
                        versao=_VERSAO_GED_13,
                        item="§§6.12.1–6.12.2 e Desenho 14",
                        pagina="pp. 31–33 e 70",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="cpfl-inst-proibicao-revelia",
                fase="instalacao",
                titulo="Proibido energizar à revelia ou divergir do projeto aprovado",
                resumo=(
                    "Não coloque o sistema em operação/injeção antes da aprovação e troca do medidor nem "
                    "instale equipamentos ou potência divergentes do projeto enviado. A prática configura "
                    "irregularidade sujeita a desligamento imediato, sanções da REN 1.000/2021 e comunicação ao CREA/CFT."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todas as instalações de geração distribuída.",
                categoria="seguranca",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.8.2, §6.14 e §6.22",
                        pagina="pp. 10, 29–30 e 41",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                ],
            ),
            # Fase 3 — Para vistoria
            ItemExigenciaConcessionaria(
                id="cpfl-vist-solicitacao-prazos",
                fase="vistoria",
                titulo="Prazo de vistoria BT e regra de solicitação (120 dias)",
                resumo=(
                    "A vistoria e instalação da medição em BT (< 2,3 kV) ocorrem em até 5 dias úteis após "
                    "a liberação sem obras (ou conclusão das obras / nova solicitação). Se o titular marcou "
                    "no Anexo E a opção do Art. 68/91 da REN 1.000/2021 (vistoria apenas após solicitação), "
                    "o pedido deve ser feito em até 120 dias da aprovação do orçamento, sob pena de cancelamento."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todas as conexões BT (< 2,3 kV).",
                categoria="vistoria",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.13",
                        pagina="pp. 28–29",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="cpfl-vist-conferencia-campo",
                fase="vistoria",
                titulo="Acesso ao padrão, medição bidirecional e placas conferidas",
                resumo=(
                    "Garanta acesso livre ao padrão de entrada para troca pelo medidor eletrônico bidirecional "
                    "(ABNT NBR 14519), disjuntor geral e inversores idênticos ao projeto aprovado e as 2 placas "
                    "13 × 13 cm permanentemente instaladas (rebites na tampa da caixa do medidor e placa no ponto de entrega)."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="No momento da vistoria presencial da distribuidora.",
                categoria="vistoria",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.13, §6.14, §6.20 e Anexo C",
                        pagina="pp. 28, 30, 39 e 50",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="cpfl-vist-anti-ilhamento",
                fase="vistoria",
                titulo="Desconexão anti-ilhamento (≤ 2 s) e inspeção de ajustes",
                resumo=(
                    "Em caso de desligamento da rede, o inversor deve interromper automaticamente o fornecimento "
                    "em no máximo 2 segundos e suportar religamentos automáticos da distribuidora (mesmo em oposição de fases). "
                    "A distribuidora reserva-se o direito de inspecionar os ajustes na presença do consumidor em caso de falha ou anomalia."
                ),
                obrigatoriedade="obrigatorio",
                quando_aplica="Todas as unidades conectadas em paralelo.",
                categoria="protecao",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.22 e §6.23",
                        pagina="pp. 41–42",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                ],
            ),
            ItemExigenciaConcessionaria(
                id="cpfl-vist-relatorio-pendencias",
                fase="vistoria",
                titulo="Relatório de pendências da vistoria e Relacionamento Operacional",
                resumo=(
                    "Havendo reprovação, a distribuidora envia relatório em até 3 dias úteis listando todos os "
                    "motivos e correções necessárias; após adequar, solicite nova vistoria. O Relacionamento "
                    "Operacional (Anexo D) entra em vigor somente após a vistoria aprovada."
                ),
                obrigatoriedade="condicional",
                quando_aplica="Aplicável caso a vistoria identifique pendências ou após aprovação final.",
                categoria="vistoria",
                fontes=[
                    FonteOficialNorma(
                        norma=_NORMA_GED_15303,
                        versao=_VERSAO_GED_15303,
                        item="§6.13 e §6.23",
                        pagina="pp. 28 e 42",
                        url_oficial=_URL_PORTAL_CPFL,
                    ),
                ],
            ),
        ],
        pontos_nao_previstos_na_norma=[
            PontoAusenteNaNorma(
                topico="Relatório fotográfico formal",
                constatacao=(
                    "Não há previsão de relatório fotográfico estruturado na GED 15303 v13.0 (65 págs.) "
                    "nem na GED 13 v44.0. A norma cita apenas duas fotos não obrigatórias/recomendadas "
                    "em microgeração BT (vista ampla do padrão e disjuntor geral, pp. 11 e 18)."
                ),
                normas_verificadas=[f"{_NORMA_GED_15303} {_VERSAO_GED_15303}", f"{_NORMA_GED_13} {_VERSAO_GED_13}"],
            ),
            PontoAusenteNaNorma(
                topico="Vídeo de ensaio anti-ilhamento",
                constatacao=(
                    "Não há ocorrência de exigência de vídeo de anti-ilhamento na GED 15303 v13.0 (0 ocorrências "
                    "no texto integral). A função anti-ilhamento (≤ 2 s) é comprovada pelo certificado do inversor "
                    "conforme ABNT NBR IEC 62116 (§6.8.6 p. 12 e §6.22 p. 41)."
                ),
                normas_verificadas=[f"{_NORMA_GED_15303} {_VERSAO_GED_15303}"],
            ),
        ],
        envio_email=default_email_channel_status(),
    )
