"""Minutas originais para revisão. PENDENTE_ADVOGADO em todo o modelo, inclusive nos anexos."""
from html import escape as esc
from pathlib import Path

from fastapi import HTTPException
from weasyprint import HTML

from app.core.pdf_security import safe_weasyprint_url_fetcher
from app.core.security_crypto import normalize_cpf_cnpj
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.contract import ContractKind
from app.schemas.proposal import ProposalAnalysisResponse
from app.services.contract_amount import amount_words, schedule
from app.services.contract_review import ContractData
from app.services.entitlement_service import format_cnpj
from app.services.pdf_service import _fmt_brl, _load_upload_as_data_uri, _number, _palette

MODEL = "v1"
# O contrato e o termo são documentos independentes, cada um com uma única tabela.
EQUIPMENT_REF = "Tabela 1"
WARNING = "Minuta gerada a partir dos dados do projeto — revise com seu advogado antes de assinar"
TITLES = {
    "contract": "Contrato de sistema fotovoltaico",
    "mandate": "Procuração para homologação",
    "delivery": "Termo de entrega e aceite",
    "amendment": "Termo aditivo",
}
MODES = {
    "cash": "Fornecimento e instalação à vista",
    "direct": "Fornecimento e instalação com parcelamento direto",
    "bank": "Fornecimento e instalação com financiamento bancário",
    "services": "Somente serviços de projeto e instalação",
}


def _parties(p, profile, t, data):
    doc = normalize_cpf_cnpj(p.client_document)
    if data.corporate:
        identity = (f"CNPJ {format_cnpj(doc)}, representada por {esc(t.client_representative)} "
                    f"({esc(t.client_authority)})")
    else:
        identity = f"CPF {doc[:3]}.{doc[3:6]}.{doc[6:9]}-{doc[9:]}"
    return f"""<h2>Partes e instalação</h2><p><b>Integradora</b> · {esc(profile.company_name)}, CNPJ {format_cnpj(normalize_cpf_cnpj(profile.cnpj))},
      com sede em {esc(profile.address)}, representada por {esc(t.representative)} ({esc(t.authority)}).</p>
      <p><b>Cliente</b> · {esc(p.client_name)}, {identity}. Endereço de correspondência em {esc(data.mailing)}.</p>
      <p class="item"><b>Instalação</b> · {esc(p.installation_address)} · UC {esc(data.uc)} · {esc(p.utility_company)}
      · <span style="white-space:nowrap">{_number(p.system_power_kwp)} kWp.</span></p>"""


def _equipment(p, a, data, introduction):
    t = a.contract
    rows = ""
    for item in data.products:
        module = item.category == "module"
        name, unit = ("Módulo", "Wp") if module else ("Inversor", "kW")
        product = item.model if item.model.startswith(item.brand + " ") else f"{item.brand} · {item.model}"
        rows += f"""<tr><td>{name}</td><td>{esc(product)}</td>
          <td>{item.quantity} × {_number(item.power)} {unit}</td><td>{_number(item.warranty)} anos</td></tr>"""
    if b := data.battery:
        capacity = p.sizing_details["bom"]["values"]["kwh"]
        rows += f"""<tr><td>Bateria</td><td>{esc(b['fabricante'])} · {esc(b['modelo'])}</td>
          <td>{b['quantidade']:g} × {_number(capacity)} kWh</td><td>{t.battery_warranty_months} meses</td></tr>"""
    # A garantia da bateria vem das condições da proposta, não da ficha do kit.
    proposal = ", proposta comercial" if data.battery else ""
    return f"""<div class="equipment">
      <p>{esc(introduction)}</p>
      <table aria-describedby="equipment-source">
        <caption>{EQUIPMENT_REF} — Equipamentos do sistema</caption>
        <thead><tr><th scope="col" style="width:18%">Equipamento</th>
          <th scope="col" style="width:35%">Fabricante e modelo</th>
          <th scope="col" style="width:21%">Quantidade e porte</th>
          <th scope="col">Garantia de fábrica</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
      <p class="table-source" id="equipment-source">Fonte: projeto {esc(p.code)}{proposal} e fichas técnicas do catálogo.</p>
      </div>"""


def _scope(p, a, data):
    services = a.contract.mode == "services"
    supply = (
        "O cliente compra o kit diretamente do fornecedor e recebe dele a nota fiscal. "
        "A integradora cobra apenas os serviços e verifica a compatibilidade do kit antes da instalação, "
        f"conforme a {EQUIPMENT_REF}."
        if services else f"A integradora fornece e instala o kit conforme a {EQUIPMENT_REF}."
    )
    v = (p.sizing_details.get("bom") or {}).get("values", {})
    adjustments = ""
    if v:
        adjustments = (f" Inclinação de {_number(v['tilt'])}°, azimute de {_number(v['azimuth'])}°, "
                       f"ganho de {_number(v['gain'])}% e sombra de {_number(v['shade'])}%.")
    source = a.irradiation_detail if a.irradiation_source == "NASA POWER" else a.irradiation_source
    return f"""<h2>Objeto e limites do fornecimento</h2>{_equipment(p, a, data, supply)}
      <p class="lines"><b>Inclui</b> · {esc(a.included_services.strip())}</p>
      <p class="lines"><b>Exclui</b> · {esc(a.exclusions.strip())}</p>
      <p>Salvo inclusão expressa acima, adequação do padrão de entrada, reforço estrutural, obras civis e taxas
      da distribuidora ficam fora do preço. Qualquer acréscimo exige acordo escrito prévio.</p>
      <div class="panel"><p class="item"><b>Geração estimada no primeiro ano · {_number(a.annual_generation_year1_kwh)} kWh</b></p>
      <p class="small">HSP de {_number(a.hsp_annual_avg)} h/dia · {esc(source)}. PR de {_number(a.performance_ratio * 100)}%.
      Degradação de {_number(a.degradation_pct)}% ao ano.{adjustments}</p>
      <p>Clima e sazonalidade alteram o resultado. A estimativa não constitui garantia de geração ou economia.
      A economia depende do consumo, da tarifa e das regras vigentes.</p></div>"""


def _amount(price):
    return f"<b>{_fmt_brl(price)}</b> ({amount_words(price)})"


def _payment(a, data):
    t = a.contract
    due = data.first_due.strftime("%d/%m/%Y")
    if t.mode == "direct":
        # Agrupa parcelas de mesmo valor. Explicita os dois intervalos quando há centavos residuais.
        parts = {}
        for day, amount in schedule(data.price, t.installments, data.first_due):
            parts.setdefault(amount, []).append(day.strftime("%d/%m/%Y"))
        intervals = []
        for amount, dates in parts.items():
            period = f"de {dates[0]} a {dates[-1]}" if len(dates) > 1 else f"em {dates[0]}"
            intervals.append(f"{len(dates)} × {_fmt_brl(amount)} {period}")
        detail = (f"{t.installments} parcelas mensais diretas, sem acréscimo ao total. "
                  + " e ".join(intervals) + ". Vencimento no dia da primeira parcela ou no último dia do mês mais curto.")
    elif t.mode == "bank":
        detail = (f"Repasse à integradora previsto para {due}, condicionado à liberação pelo banco {esc(t.bank)}. "
                  f"O prazo simulado é de {a.finance_months} meses. O crédito é uma relação entre cliente e banco. "
                  "A instituição decide sobre a aprovação e informa parcelas, vencimentos, juros e custo efetivo total "
                  "em instrumento próprio. Sem liberação, as partes devem rever por escrito preço e prazo antes da execução.")
    else:
        detail = f"Pagamento único com vencimento em {due}."
        if t.mode == "services":
            detail += " O preço remunera exclusivamente os serviços. O kit é faturado diretamente ao cliente."
    return f"""<div class="panel"><p class="item">{_amount(data.price)}</p><p>{detail}</p>
      <p class="item">Meio de pagamento da integradora · {esc(t.payment_method)}</p></div>"""


def _execution(p, a, data):
    t = a.contract
    start = "liberação do repasse" if t.mode == "bank" else "confirmação do pagamento inicial"
    if t.mode == "services":
        start += ", entrega do kit compatível pelo cliente"
    hybrid = ""
    if data.battery:
        values = p.sizing_details["bom"]["values"]
        backup = "Sem quadro EPS no projeto. A bateria não implica fornecimento durante falta de rede."
        if values["backup"] != "Sem EPS":
            backup = (f"Quadro EPS · {esc(values['backup'])}. Cargas prioritárias · {esc(t.priority_loads)}. "
                      f"Cargas excluídas do backup · {esc(t.excluded_loads)}. "
                      "A autonomia varia com a carga, a temperatura e o estado de carga.")
        hybrid = f"""<h3>Sistema híbrido e armazenamento</h3>
          <p>Ambiente de instalação · {esc(t.battery_location)}. Limites de operação e cobertura do fabricante
          · {esc(t.battery_limits)}.</p><p>{backup}</p>"""
    return f"""<div class="chapter"><h2>Preço, prazos e responsabilidades</h2>
      <p class="meta">{MODES[t.mode]}</p>{_payment(a, data)}
      <h3>Início e conclusão dos trabalhos</h3>
      <p>A instalação tem prazo estimado de <b>{a.installation_days} dias</b> após {start}, liberação de acesso
      e vistoria de viabilidade. As partes registram impedimentos, as correções necessárias e a nova previsão por escrito.</p>
      <h3>O que cabe à integradora</h3>
      <p>Conferir o local, preparar o projeto, instalar com segurança, testar as proteções, orientar o cliente
      e entregar os registros de comissionamento. Conduzir a homologação junto à {esc(p.utility_company)},
      acompanhar as exigências e comunicar pendências. A aprovação e os prazos da distribuidora estão
      fora do controle das partes.</p>
      <h3>O que cabe ao cliente</h3>
      <p>Permitir acesso agendado ao imóvel e ao padrão de entrada, obter autorizações de acesso e fornecer
      documentos atualizados do titular e da UC. Para o protocolo, manter as faturas da UC em dia quando
      a distribuidora exigir. Comunicar alterações do consumo ou das instalações.</p>
      {hybrid}<div class="notice">Mudanças de equipamento exigem modelo equivalente ou superior,
      comparação técnica e concordância escrita prévia do cliente em aditivo, inclusive sobre preço e prazo.</div></div>"""


def _closing(p, profile, a):
    t = a.contract
    table_ref = f'<span style="white-space:nowrap">{EQUIPMENT_REF}</span>'
    seller = "vendedor direto do kit" if t.mode == "services" else "integrador"
    share = ("Não há fornecedores indicados para receber dados."
             if t.suppliers.casefold().strip() == "nenhum"
             else f"Fornecedores autorizados para as tarefas contratadas · {esc(t.suppliers)}.")
    return f"""<div class="chapter"><h2>Proteção das partes e encerramento</h2>
      <h3>Garantia dos produtos</h3><p>Os prazos de fábrica constam da {table_ref}.
      Para solicitar atendimento, apresente nota fiscal, número de série e descrição da falha ao fabricante
      por meio do {seller}. O início da cobertura segue o certificado de cada produto.</p>
      <h3>Garantia da instalação</h3><p>A integradora responde pela execução por {a.workmanship_months} meses
      a partir da entrega registrada. Informe o código deste contrato e o defeito pelo telefone {esc(profile.phone)}.
      A cobertura só poderá ser afastada na extensão do dano comprovadamente causado por intervenção indevida.
      Permanecem os direitos legais do cliente.</p>
      <div class="panel"><h3>Inadimplência, rescisão e multas</h3>
      <p>A parte afetada deve notificar a outra por escrito e permitir a correção em prazo razoável.
      Se o descumprimento persistir, poderá pedir rescisão. O acerto considera apenas entregas e serviços
      comprovados, com restituição do excedente e respeito ao direito de arrependimento aplicável.</p>
      <p>Não há multa automática. Eventual multa exige ajuste escrito destacado e proporcional à parcela
      descumprida, dentro dos limites legais.</p></div>
      <h3>Uso de dados pessoais · LGPD</h3><p>Os dados necessários ao projeto, instalação e homologação serão
      tratados para essas finalidades e obrigações legais, com acesso restrito. A distribuidora {esc(p.utility_company)}
      receberá apenas os dados necessários ao processo. {share} O cliente pode exercer seus direitos
      pelo contato da integradora.</p>
      <h3>Foro e documentos vinculados</h3><p>Foro indicado · {esc(t.venue)}, preservados o foro do consumidor
      e outras competências legais obrigatórias. As partes devem conferir a {table_ref} e a proposta {esc(p.code)}.
      A procuração para homologação e o termo de entrega são anexos separados, válidos
      apenas quando emitidos e assinados.</p></div>"""


def _annex(kind, p, a, data):
    t = a.contract
    if kind == "mandate":
        return f"""<h2>Finalidade e alcance</h2>
          <p>O cliente, como outorgante, nomeia a integradora acima qualificada, por seu representante indicado,
          exclusivamente para protocolar o pedido de conexão desta UC perante {esc(p.utility_company)},
          juntar documentos previamente aprovados pelo cliente, consultar o andamento e receber exigências.</p>
          <h2>Limites</h2><p>Não poderá assinar pelo cliente, assumir dívidas, alterar titularidade, negociar
          créditos, receber valores ou transferir poderes a terceiros. A integradora deve repassar as comunicações
          ao cliente e solicitar autorização específica para atos fora desta lista.</p>
          <div class="panel">Vigência de {t.mandate_days} dias a partir da assinatura, encerrada antes pela conclusão
          do pedido ou revogação pelo cliente. A aprovação e os prazos dependem da distribuidora.</div>"""
    if kind == "delivery":
        checks = ["Conferência de modelos, quantidades e números de série com as notas fiscais",
                  "Inspeção da fixação, identificação, aterramento e proteções",
                  "Testes elétricos e de desligamento registrados pelo responsável",
                  "Manuais, certificados, registros de teste e orientações entregues"]
        if data.battery:
            checks.append("Verificação da bateria e dos limites de operação")
            if p.sizing_details["bom"]["values"]["backup"] != "Sem EPS":
                checks.append("Teste das cargas de backup")
        checklist = "".join(f'<p class="item"><span class="check"></span>{item}</p>' for item in checks)
        introduction = (f"Confiram os equipamentos conforme a {EQUIPMENT_REF}. Marquem somente os itens verificados "
                        "em campo e anexem o registro datado com evidências e pendências.")
        return f"""<h2>Vistoria conjunta</h2>{_equipment(p, a, data, introduction)}
          <div class="checklist">{checklist}</div>
          <div class="panel"><p class="item"><span class="check"></span>Aceite após conferência integral</p>
          <p class="item"><span class="check"></span>Com pendências · anexar correções, responsáveis e datas acordadas</p></div>
          <p>Sem escolha expressa não há aceite. A garantia de instalação de {a.workmanship_months} meses começa
          na entrega registrada. Este termo não substitui a autorização da distribuidora nem limita direitos legais.</p>"""
    price = ("Novo preço total de " + _amount(t.new_price_brl) + "."
             if t.new_price_brl else "O preço permanece inalterado.")
    days = (f"Novo prazo de instalação de {t.new_days} dias a partir das condições de início do contrato."
            if t.new_days else "O prazo permanece inalterado.")
    return f"""<h2>Contrato CT-{esc(p.code)} · revisão original {t.original_revision}</h2>
      <p class="change">{esc(t.change.strip())}</p><div class="panel"><p>{price}</p><p>{days}</p></div>
      <p>A mudança só produz efeito após a concordância escrita de ambas as partes. Na troca de equipamentos,
      anexar a comparação dos modelos e garantias. Só se admite produto equivalente ou superior.
      Permanecem vigentes as demais condições do contrato identificado acima.</p>"""


def _signatures(p, t, data):
    client = t.client_representative if data.corporate else p.client_name
    witnesses = ""
    if t.witness_one.strip():
        witnesses = f"""<div class="signatures"><div>Testemunha 1 · {esc(t.witness_one)}</div>
          <div>Testemunha 2 · {esc(t.witness_two)}</div></div>"""
    return f"""<section><h2>Assinaturas</h2>
      <p class="small">Assinem e datem de forma física ou eletrônica. A identificação das partes consta no início.</p>
      <div class="signatures"><div>Integradora · {esc(t.representative)}</div><div>Cliente · {esc(client)}</div></div>
      {witnesses}</section>"""


def contract_html(p: Project, profile: TechnicalProfile, a: ProposalAnalysisResponse, data: ContractData,
                  kind: ContractKind, *, remove_warning: bool = False) -> str:
    ink, wash = _palette(a.branding.accent_color)
    css = Path(__file__).with_name("contract.css").read_text("utf-8")
    logo = None
    if a.branding.show_company_logo and profile.logo_url:
        logo = _load_upload_as_data_uri(profile.logo_url, p.integrador_id)
        if not logo:
            raise HTTPException(422, "Confira o logotipo no perfil ou desative sua exibição.")
    image = f'<img src="{esc(logo)}" alt="">' if logo else ""
    notice = "" if remove_warning else f'<div class="notice">{WARNING}</div>'
    body = (_scope(p, a, data) + _execution(p, a, data) + _closing(p, profile, a)
            if kind == "contract" else _annex(kind, p, a, data))
    reference = f"CT-{esc(p.code)} · revisão {p.versao} · modelo {MODEL}"
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>{TITLES[kind]}</title>
      <meta name="description" content="Minuta em padrão visual inspirado na ABNT.">
      <style>:root {{ --ink: {ink}; --wash: {wash} }}{css}</style></head><body>
      <div class="company">{esc(profile.company_name)}</div><div class="reference">{reference}</div>
      <header>{image}<p class="meta">{a.generated_at_br} · {MODES[a.contract.mode]}</p>
      <h1>{TITLES[kind]}</h1></header>{notice}{_parties(p, profile, a.contract, data)}
      {body}{_signatures(p, a.contract, data)}</body></html>"""


def render_contract(html: str) -> bytes:
    return HTML(string=html, url_fetcher=safe_weasyprint_url_fetcher).write_pdf(pdf_tags=True)
