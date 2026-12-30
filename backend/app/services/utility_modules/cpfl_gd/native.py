"""Caixas de entrada dos anexos BT CPFL, GED 15303 v13. A revisão lê o mesmo mapa do exportador."""
from datetime import datetime
from decimal import Decimal
import re

from fastapi import HTTPException

from app.services.canonical_source import read_canonical_source
from app.services.invoice_parser import valid_document
from .categories import CATEGORIES, total_inverters_nominal_kw
from .validation import _cpfl_extra_fields, _guided_state, validate_beneficiaries

E_CHOICES = {
    "250703482": ("cpfl_e_41", "4.1 Iniciar o prazo de vistoria somente a meu pedido (opcional)"),
    "-692927958": ("cpfl_e_42", "4.2 Renuncio ao direito de desistir do orçamento de conexão (opcional)"),
    "-199622231": ("cpfl_e_43", "4.3 Autorizo receber contratos e meio de pagamento com o orçamento (opcional)"),
    "1831094143": ("cpfl_e_44", "4.4 Declaro que as instalações internas e a geração atendem às normas da distribuidora, da ABNT, dos órgãos competentes e ao art. 8º da Lei 9.074/1995, quando aplicável"),
    "-591864175": ("cpfl_e_46", "4.6 Declaro verdadeiras as informações deste documento"),
}
OUTORGA = {"cpfl_ceg": "CEG", "cpfl_ato": "Número do ato", "cpfl_usina": "Nome da usina", "cpfl_ano_ato": "Ano do ato"}
F_INPUTS = {
    "cpfl_secao": "Seção dos cabos de entrada (mm²)",
    "cpfl_caixa": "Caixa de medição ou tipo do poste padrão",
    "cpfl_carga_kw": "Carga instalada na unidade (kW)",
    "cpfl_area_m2": "Área total ocupada pelos arranjos (m²)",
}
F_LABELS = {
    4: "titular", 5: "CPF/CNPJ", 6: "UC", 7: "endereço do titular", 8: "CEP", 9: "município",
    10: "latitude SIRGAS confirmada", 11: "longitude SIRGAS confirmada", 12: "telefone", 13: "e-mail",
    14: "outorga ou registro", 15: "CEG", 16: "ato", 17: "usina", 18: "ano do ato",
    21: "categoria GED 13", 22: "ramal", 23: "fases", 24: "seção dos cabos", 25: "caixa ou poste",
    26: "carga instalada", 27: "disjuntor", 60: "quantidade de módulos", 61: "fabricante dos módulos",
    62: "modelo dos módulos", 63: "área dos arranjos", 64: "quantidade de inversores",
    65: "fabricante do inversor", 66: "modelo do inversor", 67: "potência CC", 68: "potência CA",
    69: "data pretendida de operação",
}


def text(value):
    return value.strip() if isinstance(value, str) else ""


def date_br(value):
    for pattern in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text(value), pattern).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return ""


def positive(value):
    raw = str(value or "").strip().replace(",", ".")
    if re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,6})?", raw):
        return float(raw) or None
    return None


def xml_value(value):
    raw = str(value)
    if len(raw) > 32767 or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", raw):
        raise HTTPException(422, "CPFL_CAMPO_INVALIDO · Texto incompatível com o modelo. Confira os campos do anexo.")
    return raw


def installed_load(project):
    # A carga instalada soma as potências, sem fator de demanda.
    loads = (getattr(project, "canonical_data", None) or {}).get("loads")
    if not isinstance(loads, list) or not loads:
        return None
    total = Decimal(0)
    for item in loads:
        if not isinstance(item, dict):
            return None
        qty, watts = positive(item.get("quantity")), positive(item.get("watts"))
        if not qty or not qty.is_integer() or not watts:
            return None
        total += Decimal(str(watts)) * int(qty)
    return float(total / 1000)


def f_values(project, cfg, extra, coords):
    source = read_canonical_source(project)
    sizing = getattr(project, "sizing_details", None) or {}
    address = structured = None
    if extra.get("cpfl_endereco_titular") == "instalacao":
        address, structured = source.installation_address, source.installation_address_structured
    elif extra.get("cpfl_endereco_titular") == "correspondencia":
        address, structured = source.mailing_address, source.mailing_address_structured
    dec = coords.get("decimal") if coords.get("confirmada") is True else None
    grant = extra.get("cpfl_outorga")
    category = text(extra.get("cpfl_categoria_ged13")).upper()
    service = extra.get("cpfl_tipo_atendimento")
    values = {
        4: source.client_name, 5: source.client_document, 6: source.uc_number, 7: address,
        8: structured.postal_code if structured else None, 9: structured.city if structured else None,
        10: (dec or {}).get("latitude"), 11: (dec or {}).get("longitude"),
        12: source.contacts.phone or source.contacts.mobile, 13: source.contacts.email,
        14: grant if grant in ("SIM", "NÃO") else None,
        21: category if category in CATEGORIES else None,
        22: service if service in ("Aéreo", "Subterrâneo") else None, 23: source.connection_type,
        24: text(extra.get("cpfl_secao")), 25: text(extra.get("cpfl_caixa")),
        26: installed_load(project) or positive(extra.get("cpfl_carga_kw")), 27: cfg.get("entrance_breaker_a"),
        60: getattr(project, "module_count", None) or None, 61: sizing.get("module_brand"),
        62: sizing.get("module_model"), 63: positive(extra.get("cpfl_area_m2")),
        64: sizing.get("inverter_quantity"), 65: sizing.get("inverter_brand"),
        66: getattr(project, "inverter_model", None), 67: getattr(project, "system_power_kwp", None) or None,
        68: total_inverters_nominal_kw(project) or None, 69: date_br(extra.get("cpfl_data_operacao")),
    }
    if grant == "SIM":
        values.update({i: text(extra.get(key)) for i, key in enumerate(OUTORGA, 15)})
        if not re.fullmatch(r"[0-9]{4}", values[18]):
            values[18] = None
    return values


def signer(source, extra):
    if source.applicant.role == "titular" and len(re.sub(r"\D", "", source.client_document or "")) == 11:
        return source.client_name, source.client_document if valid_document(source.client_document) else ""
    cpf = text(extra.get("cpfl_cpf_signatario"))
    name = source.applicant.name if source.applicant.role != "titular" else ""
    return name or text(extra.get("cpfl_signatario")), (
        cpf if len(re.sub(r"\D", "", cpf)) == 11 and valid_document(cpf) else ""
    )


def pending(project, cfg, coords):
    source = read_canonical_source(project)
    extra = _cpfl_extra_fields(project)
    f = f_values(project, cfg, extra, coords)
    e = {
        "UC": source.uc_number, "potência instalada": f[67] and f[68],
        "fabricante do inversor": f[65], "modelo do inversor": f[66], "quantidade": f[64],
        "tensão nominal": (project.sizing_details or {}).get("nominal_voltage_v"),
        "solicitante": source.applicant.name, "contato do solicitante": source.applicant.email or source.applicant.phone,
        "local": text(extra.get("cpfl_local_assinatura")), "data": date_br(extra.get("cpfl_data_assinatura")),
        "declaração 4.4": extra.get("cpfl_e_44") is True, "declaração 4.6": extra.get("cpfl_e_46") is True,
    }
    result = {
        "E": [label for label, value in e.items() if not value] + ["assinatura do solicitante"],
        "F": [F_LABELS[i] for i, value in f.items() if value in (None, "")],
    }
    if extra.get("cpfl_enquadramento") != "bt_micro_padrao":
        result["F"].append("confirmar enquadramento e situação atual da geração")
    if not valid_document(source.client_document or "") and source.client_document:
        result["F"].append("conferir CPF/CNPJ do titular")
    if extra.get("cpfl_dispensa_inversao_fluxo") is True:
        result["E"].append("assinatura do termo 6")
    change = _guided_state(project).get("credit_change_requested") is True
    if cfg.get("credit_allocations") or cfg.get("remote_self_consumption") or change:
        g = validate_beneficiaries(project, cfg, extra, is_alteration=change)
        if not source.uc_number:
            g.append("UC geradora")
        if change:
            name, cpf = signer(source, extra)
            for label, value in (("titular", f[4]), ("CPF/CNPJ", f[5]), ("e-mail", f[13]),
                                 ("nome do signatário", name), ("CPF do signatário", cpf)):
                if not value:
                    g.append(label)
            g.extend(["assinatura do titular ou autorizado", "confirmar vigência do G.2 v1.9"])
        result["G.2" if change else "G.1"] = g
    return result


def hidden_inputs(project, extra):
    """Condicionais do arquivo, sem expor perguntas de outorga ou signatário fora de contexto."""
    hidden = set()
    if installed_load(project):
        hidden.add("cpfl_carga_kw")
    if extra.get("cpfl_outorga") != "SIM":
        hidden.update(OUTORGA)
    source = read_canonical_source(project)
    change = _guided_state(project).get("credit_change_requested") is True
    name, cpf = signer(source, {})
    if not change or name:
        hidden.add("cpfl_signatario")
    if not change or cpf or (source.applicant.role == "titular" and len(re.sub(r"\D", "", source.client_document or "")) == 11):
        hidden.add("cpfl_cpf_signatario")
    return hidden


def native_fields():
    from ..manifest import CampoManifesto, CampoOpcao

    def field(annex, key, label, kind="text", options=()):
        return CampoManifesto(
            id=key, canonico=False, rotulo=label, tipo=kind, origem="manual",
            norma_ref=f"GED 15303 v13 · Anexo {annex}",
            opcoes=[CampoOpcao(valor=v, rotulo=t) for v, t in options],
            validacao_formato={"cpfl_data_assinatura": "data_br", "cpfl_area_m2": "numero_positivo",
                               "cpfl_carga_kw": "numero_positivo"}.get(key),
        )

    e = [field("E", key, label, "boolean") for key, label in E_CHOICES.values()]
    e.extend([
        field("E", "cpfl_local_assinatura", "Local da assinatura"),
        field("E", "cpfl_data_assinatura", "Data da assinatura (DD/MM/AAAA)"),
    ])
    f = [
        field("F", "cpfl_endereco_titular", "Qual é o endereço do titular?", "select",
              [("instalacao", "Da instalação"), ("correspondencia", "De correspondência")]),
        field("F", "cpfl_outorga", "A usina foi objeto de outorga ou registro?", "select",
              [("SIM", "Sim"), ("NÃO", "Não")]),
        *(field("F", key, label) for key, label in {**OUTORGA, **F_INPUTS}.items()),
    ]
    g = [
        field("G.2", "cpfl_signatario", "Nome do responsável autorizado a assinar"),
        field("G.2", "cpfl_cpf_signatario", "CPF do responsável autorizado a assinar"),
    ]
    return e, f, g


def scope_issues(project, cfg, code):
    from .validation import out_of_scope_reasons

    issues = [msg for _, _, msg in out_of_scope_reasons(project, code, cfg)]
    bom = ((getattr(project, "sizing_details", None) or {}).get("bom") or {}).get("values") or {}
    if text(bom.get("battery")).lower() == "sim":
        issues.append("Bateria informada nos materiais.")
    if "indireta" in text(bom.get("entrance")).lower():
        issues.append("Medição indireta informada nos materiais.")
    if cfg.get("off_grid") or cfg.get("power_reduction") or cfg.get("coupling_transformer"):
        issues.append("Configuração fora da microgeração BT direta validada para estes anexos.")
    if read_canonical_source(project).modality in ("compartilhada", "multiplas"):
        issues.append("Confira titularidade e modalidade. O recorte cobre autoconsumo local ou remoto.")
    if bool(cfg.get("credit_allocations")) != bool(cfg.get("remote_self_consumption")):
        issues.append("Confira autoconsumo remoto e a lista de beneficiárias do Anexo G.")
    if _guided_state(project).get("credit_change_requested") and not cfg.get("credit_allocations"):
        issues.append("Alteração G.2 selecionada sem beneficiárias.")
    return issues
