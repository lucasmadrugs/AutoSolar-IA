"""Minutas fictícias, catálogo local e SQLite descartável. Sem consultas externas."""
from datetime import date
from hashlib import sha256
from io import BytesIO
import re
import subprocess

import pytest
from fastapi import HTTPException
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from _project_version import version_headers
from _proposal_fixture import example_data, install_kit
from app.main import app
from app.models.audit_log import AuditLog
from app.models.project import Project
from app.schemas.bom import FIELDS
from app.services.abnt_document_style import ABNT_MARGINS
from app.services.contract_amount import amount_words, schedule
from app.services.contract_pdf import WARNING, contract_html, render_contract
from app.services.contract_review import review_contract
from app.services.financial_engine import build_commercial_proposal_analysis
from conftest import LegacyFixtureClient
from test_entitlement_ledger import _create_project, _make_valid_cnpj, _register, _set_profile, env
from test_proposal_pdf import commercial_case


TERMS = dict(
    mode="cash", representative="Luísa Exemplo", authority="Diretora · RG DEMO-002",
    first_due="2030-01-31", payment_method="Boleto emitido pela integradora",
    venue="Campinas, SP", suppliers="Distribuição Fictícia Ltda.",
    installments=7, bank="Banco Fictício", service_price_brl=4600.01, mandate_days=45,
    client_representative="Joana Exemplo", client_authority="Administradora · RG DEMO-991",
    change="Acrescentar vistoria da cobertura do galpão antes da montagem.", original_revision=1,
    new_price_brl=25100, new_days=14,
)


@pytest.fixture
def case(commercial_case):
    db, p, profile = commercial_case
    p.client_document = "123.456.789-09"
    p.uc_number = "DEMO-9100"
    p.installation_address = "Rua Fictícia, 20, Centro, Campinas - SP"
    profile.company_name = "Aurora Engenharia · DADOS FICTÍCIOS"
    profile.address = "Rua Exemplo, 35, Centro, Campinas - SP"
    profile.cnpj = _make_valid_cnpj(10)
    p.proposal_config["contract"] = TERMS.copy()
    return db, p, profile


def _html(case, kind="contract"):
    db, p, profile = case
    a = build_commercial_proposal_analysis(p, profile=profile)
    data = review_contract(db, p, profile, a, kind)
    return contract_html(p, profile, a, data, kind)


def _pages(pdf):
    reader = PdfReader(BytesIO(pdf))
    assert reader.root_object["/MarkInfo"]["/Marked"]
    assert "/StructTreeRoot" in reader.root_object
    pages = [" ".join(page.extract_text().split()) for page in reader.pages]
    for i, text in enumerate(pages, 1):
        assert "PENDENTE_ADVOGADO" in text and "CT-DEMO-026" in text and "modelo v1" in text
        if i == 1:
            assert "Página " not in text
        else:
            assert f"Página {i} de {len(pages)}" in text
        assert "DADOS FICTÍCIOS" in text
        for prohibited in ("autosolar", "garantido", "garantida", "irrevogável", "chargeback",
                           "busca e apreensão", "suspensão remota", "undefined", "none"):
            assert prohibited not in text.lower()
    return pages


@pytest.mark.parametrize("kind,title", [
    ("contract", "Contrato de sistema fotovoltaico"),
    ("mandate", "Procuração para homologação"),
    ("delivery", "Termo de entrega e aceite"),
    ("amendment", "Termo aditivo"),
])
def test_visual_standard_and_embedded_serif(case, kind, title):
    html = _html(case, kind)
    assert "padrão visual inspirado na ABNT" in html
    css = html.split("<style>")[1].split("</style>")[0]
    assert "size: A4" in css and f"margin: {ABNT_MARGINS}" in css
    assert '"Times New Roman", "Liberation Serif", Tinos, serif' in css
    root = " ".join(re.findall(r":root\s*\{([^}]*)", css))
    assert "font-size: 12pt" in root and "line-height: 1.5" in root
    assert "text-indent: 1.25cm" in css and "font-size: 10pt" in css
    assert re.search(r"@top-right\s*\{[^}]*counter\(page\)", css)
    assert re.search(r"@page :first\s*\{\s*@top-right\s*\{\s*content: none", css)

    reader = PdfReader(BytesIO(render_contract(html)))
    assert reader.metadata.title == title
    text = " ".join(page.extract_text() for page in reader.pages)
    assert title in " ".join(text.split())
    assert re.search(r"1\s+Partes e instalação", text)
    assert re.search(r"\d+\s+Assinaturas", text)
    assert "Marina Exemplo" in text and "CT-DEMO-026" in text
    for page in reader.pages:
        assert float(page.mediabox.width) == pytest.approx(595.28, abs=.1)
        assert float(page.mediabox.height) == pytest.approx(841.89, abs=.1)
        fonts = page["/Resources"]["/Font"].get_object()
        assert fonts
        for resource in fonts.values():
            font = resource.get_object()
            name = font["/BaseFont"].split("+")[-1].replace("-", "").replace(" ", "")
            assert name.startswith(("TimesNewRoman", "LiberationSerif", "Tinos"))
            descriptor = font["/DescendantFonts"][0].get_object()["/FontDescriptor"]
            assert descriptor["/FontFile2"].get_data()


@pytest.mark.parametrize("kind", ["contract", "delivery"])
def test_equipment_table_has_callout_caption_and_source(case, kind):
    html = _html(case, kind)
    callout = "conforme a Tabela 1"
    title = "Tabela 1 — Equipamentos do sistema"
    source = "Fonte: projeto DEMO-026 e fichas técnicas do catálogo."
    assert html.count("<table") == html.count("<caption>") == 1
    assert re.search(rf"<p>[^<]*{callout}\.", html)
    assert html.index(callout) < html.index(f"<caption>{title}</caption>") < html.index("<thead>")
    assert html.index("</table>") < html.index(source)
    assert 'aria-describedby="equipment-source"' in html and 'id="equipment-source"' in html
    assert html.count('scope="col"') == 4
    assert re.search(r"\.table-source\s*\{[^}]*font-size: 10pt", html)
    assert re.search(r"table\s*\{[^}]*border-top:[^}]*border-bottom:", html)
    assert re.search(r"th\s*\{[^}]*border-bottom:", html)
    assert not re.search(r"(?:table|th|td)\s*\{[^}]*border(?:-left|-right)?:", html)

    pdf = render_contract(html)
    pages = _pages(pdf)
    assert sum(page.count(title) for page in pages) == 1
    page = next(page for page in pages if title in page)
    assert page.index(callout) < page.index(title) < page.index("Fabricante e modelo")
    assert page.index("LX-550") < page.index("CX-6000") < page.index(source)

    # O WeasyPrint transforma unidades CSS em pontos pela matriz da página.
    source_sizes = []

    def measure_source(text, cm, tm, font, size):
        if "Fonte:" in text:
            source_sizes.append(size * abs(cm[3] * tm[3]))

    reader = PdfReader(BytesIO(pdf))
    reader.pages[pages.index(page)].extract_text(visitor_text=measure_source)
    assert source_sizes == pytest.approx([10], abs=.01)


def test_contract_pdf_real_text_and_paper(case, tmp_path):
    pdf = render_contract(_html(case))
    pages = _pages(pdf)
    assert len(pages) == 3
    text = " ".join(pages)
    for fragment in (WARNING, "Marina Exemplo", "CPF 123.456.789-09", "Aurora Engenharia", "Luísa Exemplo",
                     "6,6 kWp", "DEMO-9100", "24.007,50", "vinte e quatro mil e sete reais e cinquenta centavos",
                     "LX-550", "CX-6000", "12 anos", "8 anos", "24 meses", "LGPD", "Distribuição Fictícia",
                     "31/01/2030", "distribuidora estão fora do controle", "foro do consumidor"):
        assert fragment in text
    assert all(x in pages[0] for x in ("HSP", "NASA POWER", "PR de 80%", "Degradação", "estimativa"))
    for absent in ("Joana Exemplo", "parcelas", "Banco Fictício", "bateria", "4.600,01", "Testemunha 1"):
        assert absent not in text
    path = tmp_path / "contrato.pdf"
    path.write_bytes(pdf)
    subprocess.run(["pdftoppm", "-scale-to", "560", "-png", str(path), str(tmp_path / "pagina")], check=True)
    images = list(tmp_path.glob("pagina-*.png"))
    assert len(images) == len(pages)
    for png in images:
        with Image.open(png) as page:
            gray = page.convert("L")
            assert gray.getpixel((1, 1)) == 255
            assert sum(gray.histogram()[220:]) > .80 * page.width * page.height


@pytest.mark.parametrize("mode,present,absent", [
    ("direct", ["7 parcelas", "3.535,72", "3.535,71", "31/07/2030"], ["Banco Fictício", "à vista", "4.600,01"]),
    ("bank", ["Banco Fictício", "48 meses", "custo efetivo total"], ["parcelas mensais diretas", "à vista", "4.600,01"]),
    ("services", ["4.600,01", "kit é faturado diretamente", "vendedor direto"], ["24.750", "24.007", "Banco Fictício"]),
])
def test_selected_terms_and_corporate_signer(case, mode, present, absent):
    _, p, _ = case
    p.client_name = "Cliente Exemplo Ltda."
    p.client_document = _make_valid_cnpj(30)
    p.proposal_config["contract"]["mode"] = mode
    text = " ".join(_pages(render_contract(_html(case))))
    assert all(x in text for x in [*present, p.client_document, "Joana Exemplo", "RG DEMO-991"])
    assert "conforme a Tabela 1" in text
    assert all(x not in text for x in [*absent, "CPF ", "123.456.789-09"])


@pytest.mark.parametrize("kind,phrases", [
    ("mandate", ["45 dias", "Não poderá assinar pelo cliente", "revogação", "transferir poderes"]),
    ("delivery", ["Vistoria conjunta", "Sem escolha expressa", "Com pendências"]),
    ("amendment", ["revisão original 1", "vistoria da cobertura", "25.100,00", "14 dias", "Permanecem vigentes"]),
])
def test_annexes_separate_and_no_presigned_checks(case, kind, phrases):
    html = _html(case, kind)
    text = " ".join(_pages(render_contract(html)))
    assert all(x in text for x in [*phrases, WARNING, "Marina Exemplo", "Luísa Exemplo"])
    assert "Preço, prazos" not in text and "[X]" not in text and "☑" not in text
    if kind == "delivery":
        assert html.count('<span class="check"></span>') == 6
    else:
        assert "<table" not in html and "Tabela 1" not in text


def test_missing_data_and_unsafe_text_block_each_export(case):
    _, p, profile = case
    profile.cnpj = ""
    profile.address = ""
    p.installation_address = ""
    p.client_document = "123.456.789-00"
    p.proposal_config.update(price_entered=False, included_services="Economia garantida", contract={})
    for kind in ("contract", "mandate", "delivery", "amendment"):
        with pytest.raises(HTTPException) as exc:
            _html(case, kind)
        assert exc.value.status_code == 422
        for field in ("CNPJ válido da integradora", "sede", "representante", "endereço de instalação",
                      "modalidade", "valor final", "CPF", "serviços inclusos", "vencimento"):
            assert field in exc.value.detail


def test_contradictions_and_specific_fields(case):
    _, p, _ = case
    p.client_document = _make_valid_cnpj(11)
    t = p.proposal_config["contract"]
    for mode, kind, update, label in (
        ("direct", "contract", dict(installments=None), "número de parcelas"),
        ("bank", "contract", dict(bank=""), "banco financiador"),
        ("services", "contract", dict(service_price_brl=None), "valor válido dos serviços"),
        ("cash", "mandate", dict(mandate_days=None), "prazo da procuração"),
        ("cash", "amendment", dict(change="Autorização irrevogável"), "alteração específica"),
        ("cash", "contract", dict(client_representative=""), "representante do cliente PJ"),
        ("cash", "contract", dict(payment_method="Crédito aprovado"), "meio de pagamento"),
        ("cash", "contract", dict(venue="AutoSolar"), "foro"),
        ("cash", "contract", dict(first_due="2030-02-30"), "vencimento"),
    ):
        p.proposal_config["contract"] = dict(t, mode=mode, **update)
        with pytest.raises(HTTPException) as exc:
            _html(case, kind)
        assert label in exc.value.detail


def test_battery_only_from_project_and_exact_specs(case):
    _, p, _ = case
    s = p.sizing_details
    values = {key: field["default"] for key, field in FIELDS.items()}
    values.update(pr=80, simultaneity=35, battery="Sim", architecture="Híbrido", batteries=2, kwh=5, backup="ATS")
    rows = [
        dict(
            chave=f"{role}:{s['selected_' + role + '_doc_id']}", categoria="Geração",
            subcategoria=role, descricao=s[role + "_model"], modelo=s[role + "_model"],
            fabricante="Lume Demo", quantidade=qty, unidade="un", especificacoes_json={power: value},
            incluir_na_proposta=True,
        )
        for role, qty, power, value in [("module", 12, "power_wp", 550), ("inverter", 1, "power_kw", 6)]
    ]
    battery = dict(subcategoria="battery", categoria="Armazenamento", descricao="Bateria LFP",
                   modelo="Bateria LFP", fabricante="", quantidade=2, unidade="un", incluir_na_proposta=True)
    s["bom"] = dict(items=[*rows, battery], values=values, config={}, totals=dict(cost=30000, final=40000, unpriced=0))
    with pytest.raises(HTTPException) as exc:
        _html(case)
    assert "modelo exato" in exc.value.detail and "garantia da bateria" in exc.value.detail
    battery.update(fabricante="Bateria Demo", modelo="LFP-5000")
    p.proposal_config["contract"].update(
        battery_warranty_months=72, battery_limits="DoD máximo de 80% e até 3000 ciclos",
        priority_loads="Luzes", excluded_loads="Chuveiro", battery_location="Abrigo ventilado",
    )
    text = " ".join(_pages(render_contract(_html(case))))
    for item in ("Sistema híbrido", "LFP-5000", "72 meses", "DoD", "Luzes", "Chuveiro", "2 × 5 kWh", "38.800,00"):
        assert item in text
    assert text.index("Tabela 1 — Equipamentos do sistema") < text.index("LFP-5000")
    assert text.index("LFP-5000") < text.index("Fonte: projeto DEMO-026, proposta comercial e fichas técnicas do catálogo.")
    assert "24.007" not in text
    values["backup"] = "Sem EPS"
    html = _html(case)
    assert "Sem quadro EPS" in html and "Luzes" not in html and "Chuveiro" not in html
    assert "cargas de backup" not in _html(case, "delivery")


def test_signatures_are_identified_and_user_text_is_escaped(case):
    _, p, profile = case
    t = p.proposal_config["contract"]
    t.update(representative=profile.company_name, witness_one="Nome Exemplo · RG 1000")
    with pytest.raises(HTTPException) as exc:
        _html(case)
    assert "pessoa que representa" in exc.value.detail and "segunda testemunha" in exc.value.detail
    t.update(representative="Lia Exemplo", witness_two="Teste Exemplo · RG 2000", venue="<script>Campinas</script>")
    html = _html(case)
    assert "RG 1000" in html and "RG 2000" in html and "<script>" not in html
    assert "&lt;script&gt;" in html


def test_amount_words_and_end_of_month():
    assert amount_words(1.01) == "um real e um centavo"
    assert amount_words(100) == "cem reais"
    assert amount_words(1001) == "mil e um reais"
    assert amount_words(50000000) == "cinquenta milhões de reais"
    assert list(schedule(100, 3, date(2032, 1, 31))) == [
        (date(2032, 1, 31), 33.34), (date(2032, 2, 29), 33.33), (date(2032, 3, 31), 33.33)
    ]


def test_http_uses_saved_proposal_only_and_audits_each_copy(env, tmp_path, monkeypatch):
    assert env.dialect.name == "sqlite" and env.url.database == ":memory:"
    with LegacyFixtureClient(app) as client:
        cnpj = _make_valid_cnpj(15)
        user = _register(client, empresa="Aurora Engenharia · DADOS FICTÍCIOS", email="demo@example.org", cnpj=cnpj)
        pid = _create_project(client, client_document="123.456.789-09")["id"]
        _set_profile(env, user["integrador_id"], cnpj=cnpj)
        install_kit(env, pid, tmp_path, monkeypatch)
        with Session(env) as db:
            p = db.get(Project, pid)
            example_data(p)
            db.commit()
        url = f"/api/v1/projects/{pid}"
        headers = version_headers(client, pid, **{"X-Requested-With": "XMLHttpRequest"})
        saved = client.put(f"{url}/proposal/config", headers=headers, json={"contract": TERMS})
        assert saved.status_code == 200
        version = saved.json()["project_versao"]
        assert client.get(f"{url}/proposal").json()["contract"]["representative"] == TERMS["representative"]
        endpoint = f"{url}/proposal/contract/pdf"

        def post(**options):
            return client.post(endpoint, headers={"X-Requested-With": "XMLHttpRequest"},
                               json={"project_versao": version, **options})

        assert post(project_versao=version-1).status_code == 409
        assert post(price=1).status_code == 422
        assert post(remove_warning="true").status_code == 422
        removed = post(remove_warning=True)
        assert removed.status_code == 200
        assert "no-store" in removed.headers["cache-control"]
        assert WARNING not in " ".join(_pages(removed.content))
        normal = post()
        assert WARNING in " ".join(_pages(normal.content))
        with Session(env) as db:
            events = list(db.scalars(select(AuditLog).filter_by(entidade="contrato", entidade_id=pid)))
            assert len(events) == 2
            event = next(e for e in events if e.acao == "CONTRACT_PDF_WARNING_REMOVED")
            assert event.usuario_id == user["usuario_id"]
            assert event.detalhes == dict(kind="contract", model="v1", project_versao=version, code="CT-DEMO-026",
                                          warning_removed=True, pdf_sha256=sha256(removed.content).hexdigest())
            cliente_id = db.get(Project, pid).cliente_id
        result = client.post(f"/api/clientes/{cliente_id}/anonimizar", headers={"X-Requested-With": "XMLHttpRequest"})
        assert result.status_code == 200
        with Session(env) as db:
            project = db.get(Project, pid)
            assert "contract" not in project.proposal_config and "contract" not in project.proposta.config_json
            assert project.proposal_config["final_price_brl"] == 24750
        stale = client.put(f"{url}/proposal/config", headers=headers, json={"contract": TERMS})
        assert stale.status_code == 422 and "anonimizado" in stale.text
        client.cookies.clear()
        _register(client, empresa="Outra empresa", email="outra@example.org", cnpj=_make_valid_cnpj(32))
        assert post().status_code in (403, 404)
