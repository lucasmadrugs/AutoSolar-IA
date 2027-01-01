"""Proposta comercial em papel claro. Os valores vêm da análise e das fichas conferidas."""
from __future__ import annotations

from html import escape as esc
from pathlib import Path

from fastapi import HTTPException
from weasyprint import HTML

from app.core.pdf_security import safe_weasyprint_url_fetcher
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.proposal import ProposalAnalysisResponse
from app.services.proposal_review import Product
from app.services.manual_module import ORIGIN


def _fmt_num(value: float, decimals: int = 1) -> str:
    return f"{value:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _fmt_brl(value: float) -> str:
    return f"R$ {_fmt_num(value, 2)}"


def _number(value) -> str:
    return _fmt_num(value, 4).rstrip("0").rstrip(",")


def _load_upload_as_data_uri(file_url: str | None, tenant: str) -> str | None:
    from app.services.storage_service import load_private_asset_as_data_uri

    return load_private_asset_as_data_uri(file_url, expected_integrador_id=tenant)


def _palette(hex_color):
    rgb = [int(hex_color[i:i+2], 16) for i in (1, 3, 5)]
    wash = [round(255 * .93 + c * .07) for c in rgb]
    # A cor original só decora. Para texto e gráficos, contraste >= 4,5:1 até sobre o fundo suave.
    ink = rgb
    while sum(c * w for c, w in zip(ink, (.2126, .7152, .0722))) > 92 or max(ink) > 155:
        ink = [int(c * .85) for c in ink]
    return "#%02x%02x%02x" % tuple(ink), "#%02x%02x%02x" % tuple(wash)


def _solar_art(ink, wash):
    """Ilustração vetorial de capa, sem imagens externas ou dados do cliente."""
    cells = "".join(
        f'<rect x="{i*63}" y="{j*36}" width="59" height="32" rx="2"/>'
        for i in range(7) for j in range(3)
    )
    rays = "".join(f'<path d="M524 21V7" transform="rotate({i*15} 524 89)"/>' for i in range(-6, 7))
    return f"""<svg class="illustration" viewBox="0 0 680 206" xmlns="http://www.w3.org/2000/svg">
      <rect width="680" height="206" fill="{wash}"/>
      <g stroke="{ink}" fill="none" stroke-width="1.6">
        {rays}<path d="M466 89a58 58 0 1 1 116 0M430 89H650"/>
        <path opacity=".45" d="M0 124Q116 64 325 124T680 114 M0 143Q216 75 386 146T680 136 M0 165Q211 110 427 166T680 157"/>
        <g transform="translate(103 76) skewX(-30)">
          <rect x="-5" y="-5" width="447" height="114" fill="white" stroke-width="2"/>
          <g fill="{wash}">{cells}</g>
          <path d="M147 -4V109M294 -4V109" stroke-width="2"/>
        </g>
      </g></svg>"""


def _chart(a, ink, *, flow=False):
    """Eixos lineares. O saldo começa no desembolso e usa o mesmo fluxo líquido do payback."""
    if flow:
        series = [-a.final_price_brl] + [r.cumulative_simple_brl for r in a.cash_flow_25y]
        labels = [(i, str(i)) for i in range(0, 26, 5)]
    else:
        series = [r.generation_kwh for r in a.monthly_comparison]
        labels = list(enumerate("Jan Fev Mar Abr Mai Jun Jul Ago Set Out Nov Dez".split()))
    low, high = min(0, min(series)), max(0, max(series))
    height = 118 if flow else 136

    def x(i):
        return 90 + 560 * (i / 25 if flow else (i + .5) / 12)

    def y(n):
        return 24 + height * (high - n) / (high - low)

    bottom = y(low)
    marks = []
    for val in (low, (high + low) / 2, high):
        marks += [
            f'<path d="M88 {y(val)}H652" stroke="#c4cfd3"/>',
            f'<text x="80" y="{y(val)+5}" text-anchor="end">{_fmt_num(val, 0)}</text>',
        ]
    marks.append(f'<path d="M88 {y(0)}H652" stroke="#566772"/>')
    for i, label in labels:
        marks.append(f'<text x="{x(i)}" y="{bottom+22}" text-anchor="middle">{label}</text>')
    if flow:
        points = " ".join(f"{x(i)},{y(n)}" for i, n in enumerate(series))
        marks.append(f'<polyline points="{points}" fill="none" stroke="{ink}" stroke-width="3"/>')
        if a.simple_payback_years is not None:
            px = x(a.simple_payback_years)
            marks.append(f'<path d="M{px} 22V{bottom}" stroke="{ink}" stroke-dasharray="4 3"/>')
            marks.append(f'<circle cx="{px}" cy="{y(0)}" r="5" fill="white" stroke="{ink}" stroke-width="3"/>')
    else:
        for i, n in enumerate(series):
            marks.append(f'<rect x="{x(i)-14}" y="{y(n)}" width="28" height="{bottom-y(n)}" fill="{ink}"/>')
    return f"""<svg viewBox="0 0 680 {bottom+32}" xmlns="http://www.w3.org/2000/svg">
      <g font-family="Liberation Sans, sans-serif" font-size="15" fill="#354652">{''.join(marks)}</g></svg>"""


def _cover(p, profile, a, ink, wash):
    logo = ""
    if a.branding.show_company_logo and profile.logo_url:
        uri = _load_upload_as_data_uri(profile.logo_url, profile.integrador_id)
        if not uri:
            raise HTTPException(422, "Confira o logotipo no perfil ou desative sua exibição.")
        logo = f'<img alt="" src="{esc(uri)}">'
    return f"""
    <div class="row mast"><b>{esc(profile.company_name)}</b>{logo}</div>
    <div class="label accent">Energia solar fotovoltaica</div>
    <h1>Proposta comercial</h1><p class="lead">{esc(a.proposal_title)}</p>
    {_solar_art(ink, wash)}
    <div class="label">Preparada para</div>
    <div class="name">{esc(p.client_name)}</div><p class="lead">{esc(a.detected_location)}</p>
    <div class="row details">
      <div>Proposta<br><b id="code">{esc(p.code)}</b></div>
      <div>Emissão<br><b>{a.generated_at_br}</b></div>
      <div>Validade de {a.validity_days} dias<br><b id="validity">Válida até {a.valid_until_br}</b></div>
    </div>
    <div class="band"><div class="label">Consultor responsável</div>
      <div class="row"><strong>{esc(a.sales_consultant)}</strong><span>{esc(profile.phone)}</span></div></div>"""


def _assumptions(p, a):
    v = (p.sizing_details or {}).get("bom", {}).get("values", {})
    adjustments = ""
    if v:
        adjustments = (f' Inclinação {_number(v["tilt"])}°, azimute {_number(v["azimuth"])}°, '
                       f'ganho {_number(v["gain"])}% e sombra {_number(v["shade"])}%.')
    source = a.irradiation_detail if a.irradiation_source == "NASA POWER" else a.irradiation_source
    if a.zero_export:
        rule = "Grid Zero sem injeção ou créditos. Fio B sobre compensação não aplicado."
    else:
        rule = (
            f"Simulação GD II pela Lei 14.300/2022. Fio B estimado em {_number(a.fio_b_share_pct)}% da tarifa. "
            f"Em {a.base_year}, {_number(a.fio_b_year1_transition_pct)}% dessa parcela sobre a energia compensada. "
            "Escalonamento até 2028 e hipótese de 100% a partir de 2029."
        )
    return f"""<h3>Premissas da estimativa</h3><div class="small assumptions">
      <p><b>{esc(p.utility_company)}</b> · Tarifa de R$ {_number(p.tariff_brl_kwh)}/kWh.
      Disponibilidade de {a.availability_cost_kwh} kWh/mês. Iluminação pública de {_fmt_brl(a.cip_monthly_brl)}/mês.</p>
      <p><b>HSP</b> de {_number(a.hsp_annual_avg)} h/dia · {esc(source)}.
      Desempenho (PR) de {_number(a.performance_ratio * 100)}%. Simultaneidade de {_number(a.simultaneity_pct)}%.{adjustments}</p>
      <p>{rule}</p>
      <p>Reajuste tarifário de {_number(a.energy_inflation_annual_pct)}% ao ano.
      Degradação de {_number(a.degradation_pct)}% ao ano. Manutenção anual de {_number(a.maintenance_pct)}% do preço,
      com reajuste de {_number(a.maintenance_adjustment_pct)}% ao ano, também aplicado à iluminação pública.</p></div>"""


def _scenario(a, conservative):
    if not conservative:
        return ""
    return f"""<h3>Comparação estimada no primeiro ano</h3>
      <table class="compact"><tr><th>Cenário</th><th class="num">Geração mensal</th><th class="num">Economia mensal</th></tr>
      <tr><td>Base</td><td class="num">{_number(a.avg_monthly_generation_kwh)} kWh</td><td class="num">{_fmt_brl(a.avg_monthly_savings_brl)}</td></tr>
      <tr><td>Conservador (−{a.downside_pct}%)</td><td class="num">{_number(conservative.avg_monthly_generation_kwh)} kWh</td>
      <td class="num">{_fmt_brl(conservative.avg_monthly_savings_brl)}</td></tr></table>
      <p class="small">A alternativa reduz a geração potencial em {a.downside_pct}% e recalcula a fatura com as mesmas tarifas e consumo.</p>"""


def _summary(p, a, ink):
    coverage = min(100, a.avg_monthly_generation_kwh / a.avg_monthly_consumption_kwh * 100)
    if a.branding.proposal_type == "simple":
        chart = '<h3>Geração mensal estimada (kWh)</h3>' + _chart(a, ink)
    else:
        note = ("O círculo indica quando o saldo estimado chega a zero." if a.simple_payback_years is not None
                else "O saldo não chega a zero no período estimado.")
        chart = ('<h3>Saldo acumulado estimado em 25 anos (R$)</h3>' + _chart(a, ink, flow=True)
                 + f'<p class="small">Anos desde a instalação. {note}</p>')
    return f"""<h2>Resumo Executivo</h2>
      <div class="row half band">
        <div>Investimento total<div class="big">{_fmt_brl(a.final_price_brl)}</div></div>
        <div>Economia mensal estimada no 1º ano<div class="big accent">{_fmt_brl(a.avg_monthly_savings_brl)}</div></div>
      </div>
      <table class="compact">
        <tr><td>Potência instalada</td><td class="num"><b>{_fmt_num(p.system_power_kwp, 2)} kWp</b></td></tr>
        <tr><td>Consumo médio informado</td><td class="num">{_number(a.avg_monthly_consumption_kwh)} kWh/mês</td></tr>
        <tr><td>Geração estimada no 1º ano</td><td class="num">{_number(a.avg_monthly_generation_kwh)} kWh/mês · {_number(a.annual_generation_year1_kwh)} kWh/ano</td></tr>
        <tr><td>Cobertura estimada do consumo</td><td class="num">{_fmt_num(coverage)}%</td></tr>
        <tr><td>Retorno simples estimado (payback)</td><td class="num"><b>{esc(a.simple_payback_label)}</b></td></tr>
      </table>
      {chart}
      {_assumptions(p, a)}
      <p class="small">O retorno considera o preço total, sem desconto ou juros, e a economia líquida de manutenção.
      O resultado pode variar com consumo, tarifa, irradiação e regras de compensação.</p>"""


def _steps(rows):
    return '<table>' + ''.join(
        f'<tr><td class="step">{n:02}</td><td class="mid">{title}</td><td>{text}</td></tr>'
        for n, (title, text) in enumerate(rows, 1)
    ) + '</table>'


def _system(p, a, kit, conservative):
    module = kit[0]
    rows = ""
    for item in kit:
        is_module = item.category == "module"
        registry = f'<br><span class="small">INMETRO {esc(item.registry)}</span>' if item.registry else ""
        if item.manual:
            registry = f'<br><span class="small">{ORIGIN}</span>'
        rows += f"""<tr><td><b>{'Módulo' if is_module else 'Inversor'}</b><br>{esc(item.brand)}</td>
          <td>{esc(item.model)}{registry}</td>
          <td class="num">{item.quantity}</td><td class="num">{_number(item.power)} {'Wp' if is_module else 'kW'}</td>
          <td class="num">{_number(item.warranty)} anos</td></tr>"""
    process = _steps([
        ("Captação", "Os módulos convertem a luz solar em eletricidade de corrente contínua."),
        ("Conversão", "O inversor transforma a energia em corrente alternada para a instalação."),
        ("Consumo local", "Os aparelhos em uso aproveitam a geração do momento. A rede atende o que faltar."),
        ("Sem injeção", "O controle limita a geração ao consumo simultâneo. Não há créditos.")
        if a.zero_export else
        ("Compensação", "O excedente vai para a rede. Os créditos podem abater consumo futuro conforme as regras aplicáveis."),
    ])
    roof = (p.sizing_details or {}).get("bom", {}).get("values", {}).get("roof")
    return f"""<h2>Sistema proposto</h2>
      <p class="lead">Escopo Técnico para {esc(a.detected_location)}</p>
      <h3>Equipamentos de geração</h3>
      <table><tr><th style="width:21%">Fabricante</th><th style="width:31%">Modelo e registro</th>
        <th class="num" style="width:10%">Qtd.</th><th class="num" style="width:17%">Potência unitária</th>
        <th class="num">Garantia de fábrica</th></tr>{rows}</table>
      <div class="row half band">
        <div>Área estimada dos módulos<b class="figure">{_fmt_num(module.area * module.quantity, 2)} m²</b></div>
        <div>Peso estimado dos módulos<b class="figure">{_number(module.weight * module.quantity)} kg</b></div>
      </div>
      <p>A vistoria confirma a capacidade do local. As medidas excluem fixações, estrutura e áreas de circulação.</p>
      <p><b>Padrão de entrada</b> · {esc(p.connection_type)} · {esc(p.grid_voltage)} V{' · ' + esc(roof) if roof else ''}</p>
      <h3>Como a energia chega até você</h3>{process}
      <h3>Quem responde pelas garantias</h3>
      <p>O fabricante responde pelo produto nos prazos da tabela. A integradora cobre a instalação por {a.workmanship_months} meses.</p>
      <p class="small">Referência para identificação dos produtos · Portaria INMETRO 140/2022.</p>
      {_scenario(a, conservative) if a.branding.proposal_type == "simple" else ''}"""


def _energy(p, a, ink, conservative):
    return f"""<h2>Geração e economia</h2>
      <p class="lead">A luz disponível varia ao longo do ano. A estimativa usa a irradiação de cada mês e o desempenho do sistema.</p>
      <h3>Geração mensal estimada no 1º ano (kWh)</h3>{_chart(a, ink)}
      <div class="row half band">
        <div>Conta média estimada sem solar<b class="figure">{_fmt_brl(a.avg_bill_without_solar_brl)}/mês</b></div>
        <div>Conta média estimada com solar<b class="figure">{_fmt_brl(a.avg_bill_with_solar_brl)}/mês</b></div>
      </div>
      <p>Mesmo com geração suficiente para o consumo, a conta pode incluir disponibilidade da rede, iluminação pública e outros encargos.</p>
      {_scenario(a, conservative)}
      {_assumptions(p, a)}"""


def _offers(a):
    offers = []
    if a.offer_cash:
        discount = f" com {_number(a.cash_discount_percent)}% de desconto" if a.cash_discount_percent else ""
        offers.append(("À vista", _fmt_brl(a.cash_price_brl) + discount))
    if a.finance_months:
        plan = next(o for o in a.financing_options if o.months == a.finance_months)
        offers.append(("Financiamento", (
            f"Simulação de {plan.months} parcelas de {_fmt_brl(plan.installment_brl)}, "
            f"a {_number(plan.monthly_rate_pct)}% ao mês. Total estimado de {_fmt_brl(plan.total_paid_brl)}. "
            "Sujeito à análise de crédito e às condições do banco."
        )))
    if a.card_terms.strip():
        offers.append(("Cartão", esc(a.card_terms.strip())))
    return offers


def _list(text):
    return "<ul>" + "".join(f"<li>{esc(item.strip())}</li>" for item in text.splitlines() if item.strip()) + "</ul>"


def _investment(p, a, offers):
    items = (p.sizing_details or {}).get("bom", {}).get("items", [])
    excludes = [i["descricao"] for i in items if not i["incluir_na_proposta"]]
    included = ["Módulos e inversores especificados"]
    # Os insumos são agrupados pela rubrica do orçamento. Serviços e exclusões seguem item a item.
    categories = dict.fromkeys(i["categoria"] for i in items if i["incluir_na_proposta"]
                               and i["categoria"] not in ("Geração", "Logística & Serviços"))
    included.extend(categories)
    included.extend(i["descricao"] for i in items if i["incluir_na_proposta"] and i["categoria"] == "Logística & Serviços")
    included.extend(a.included_services.splitlines())
    scope = "\n".join(dict.fromkeys(included))
    excluded = a.exclusions + ("\n" + ", ".join(excludes) if excludes else "")
    terms = "".join(f'<tr><td class="mid">{label}</td><td>{value}</td></tr>' for label, value in offers)
    notes = f'<h3>Observações comerciais</h3><p class="lines">{esc(a.commercial_notes)}</p>' if a.commercial_notes else ""
    return f"""<h2>Investimento e condições</h2>
      <div class="band"><div class="label">Preço total da proposta</div>
      <div class="big">{_fmt_brl(a.final_price_brl)}</div>
      Válido por {a.validity_days} dias, até {a.valid_until_br}.</div>
      <div class="row half">
        <div><h3>O que está incluso</h3>
          {_list(scope)}</div>
        <div><h3>Exclusões</h3>{_list(excluded)}</div>
      </div>
      <h3>Formas de pagamento oferecidas</h3>
      <table>{terms}</table>
      <h3>Condição de reajuste</h3><p>{esc(a.price_adjustment)}</p>
      {notes}
      <p class="details small">Antes de assinar, confira o escopo, os preços e os prazos. Os direitos previstos no Código de Defesa do Consumidor (Lei 8.078/1990) permanecem aplicáveis.</p>"""


def _acceptance(a, offers):
    steps = _steps([
        ("Cliente", "Confirma o acesso ao local e disponibiliza os documentos da unidade."),
        ("Integradora", "Confere o local, prepara o projeto e conduz o protocolo junto à concessionária."),
        ("Concessionária", "Analisa o pedido e informa eventuais adequações e condições de conexão."),
        ("Integradora", "Executa a instalação, testa o sistema e orienta o cliente sobre a operação."),
        ("Concessionária", "Conduz a vistoria e os procedimentos de medição e conexão aplicáveis."),
    ])
    choices = "".join(f'<label><span class="box"></span>{name}</label>' for name, _ in offers)
    return f"""<h2>Implantação e aceite</h2>
      <p class="lead">A integradora conduz o projeto e o protocolo. A aprovação é da concessionária.</p>
      <h3>Etapas e responsáveis</h3>{steps}
      <div class="band">Instalação estimada em <b>{a.installation_days} dias</b> após a liberação do local e as autorizações necessárias.
      O prazo total depende da concessionária. Garantia da instalação de {a.workmanship_months} meses pela integradora.</div>
      <h3>Termo de aceite comercial</h3>
      <p>Concordo com o escopo, as exclusões, o preço e as condições desta proposta. Assinalo a modalidade escolhida.</p>
      <p>{choices}</p>
      <div class="row signatures"><div class="sign">Cliente e data</div><div class="sign">Integradora e data</div></div>
      <h3>Autorização de vistoria</h3>
      <p>Autorizo a visita técnica mediante agendamento. Esta autorização é independente do aceite comercial e não autoriza a instalação.</p>
      <div class="row signatures"><div class="sign">Cliente e data da autorização</div><div></div></div>
      <p class="small">Os dados pessoais destinam-se à proposta e às etapas autorizadas, conforme a LGPD (Lei 13.709/2018).</p>"""


def _render_proposal_html(project, profile, analysis, kit, conservative=None):
    accent = analysis.branding.accent_color
    primary, _ = _palette(analysis.branding.primary_color)
    ink, wash = _palette(analysis.branding.highlight_color)
    offers = _offers(analysis)
    pages = [
        ("", _cover(project, profile, analysis, ink, wash)),
        ("Visão geral", _summary(project, analysis, ink)),
        ("Equipamentos", '<div class="system">' + _system(project, analysis, kit, conservative) + "</div>"),
    ]
    if analysis.branding.proposal_type == "detailed":
        pages.append(("Desempenho", _energy(project, analysis, ink, conservative)))
    pages.extend([
        ("Condições comerciais", _investment(project, analysis, offers)),
        ("Próximos passos", _acceptance(analysis, offers)),
    ])
    sections = []
    for title, content in pages:
        heading = f'<header class="row"><span>Proposta comercial</span><span class="accent">{title}</span></header>' if title else ""
        sections.append(f'<section>{heading}{content}</section>')
    css = Path(__file__).with_name("proposal.css").read_text(encoding="utf-8")
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
    <title>Proposta comercial | {esc(project.code)}</title><style>
    :root {{ --primary: {primary}; --accent: {accent}; --ink: {ink}; --wash: {wash} }}
    {css}</style></head><body class="{analysis.branding.proposal_type}">{''.join(sections)}</body></html>"""


def generate_commercial_proposal_pdf(
    project: Project, profile: TechnicalProfile | None, analysis: ProposalAnalysisResponse,
    kit: list[Product], conservative: ProposalAnalysisResponse | None = None,
) -> bytes:
    if analysis.export_issues or not profile or len(kit) != 2:
        raise HTTPException(422, "Revise os dados da proposta e os equipamentos antes de exportar.")
    html = _render_proposal_html(project, profile, analysis, kit, conservative)
    document = HTML(string=html, url_fetcher=safe_weasyprint_url_fetcher).render()
    expected = 5 if analysis.branding.proposal_type == "simple" else 6
    if len(document.pages) != expected:
        raise HTTPException(422, "O texto excede o espaço da proposta. Reduza título, serviços, exclusões ou observações.")
    return document.write_pdf(pdf_tags=True)
