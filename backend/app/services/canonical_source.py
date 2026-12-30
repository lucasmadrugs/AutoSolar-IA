"""Fonte canônica única de Titular, UC, contatos, solicitante, coordenadas, aterramento e modalidade."""
from __future__ import annotations

import re
from copy import deepcopy
from typing import Any, Literal

from app.schemas.canonical import (
    ApplicantRole,
    CanonicalApplicant,
    CanonicalContacts,
    CanonicalCoordinateRef,
    CanonicalGrounding,
    CanonicalSourceSnapshot,
)
from app.schemas.field_provenance import FieldProvenance
from app.services.invoice_parser import StructuredAddress, parse_structured_address

_EXPLICIT_SUBGROUP_ALIASES: dict[str, str] = {
    "b1": "B1 — Residencial",
    "b1 residencial": "B1 — Residencial",
    "b1 — residencial": "B1 — Residencial",
    "b2": "B2 — Rural",
    "b2 rural": "B2 — Rural",
    "b2 — rural": "B2 — Rural",
    "b3": "B3 — Comercial / Serviços",
    "b3 comercial": "B3 — Comercial / Serviços",
    "b3 — comercial / serviços": "B3 — Comercial / Serviços",
    "b3 industrial": "B3 — Industrial BT",
    "b3 — industrial bt": "B3 — Industrial BT",
    "b4": "B4 — Poder Público",
    "b4 — poder público": "B4 — Poder Público",
}

_LEGACY_BARE_CLASS_ALIASES: dict[str, str] = {
    "residencial": "B1 — Residencial",
    "rural": "B2 — Rural",
    "agropecuaria": "B2 — Rural",
    "agropecuário": "B2 — Rural",
    "comercial": "B3 — Comercial / Serviços",
    "servicos": "B3 — Comercial / Serviços",
    "serviços": "B3 — Comercial / Serviços",
    "industrial": "B3 — Industrial BT",
    "poder publico": "B4 — Poder Público",
    "poder público": "B4 — Poder Público",
    "servico publico": "Serviço Público",
    "serviço público": "Serviço Público",
}

_CLASS_ALIASES: dict[str, str] = {**_EXPLICIT_SUBGROUP_ALIASES, **_LEGACY_BARE_CLASS_ALIASES}


def _digits(value: Any) -> str:
    return re.sub(r"\D", "", str(value or ""))


def _norm_class_key(raw: str) -> str:
    clean = " ".join((raw or "").strip().lower().replace("-", " ").replace("—", " ").split())
    return clean.translate(str.maketrans("áàâãäéèêëíìîïóòôõöúùûüç", "aaaaaeeeeiiiiooooouuuuc"))


def normalize_consumer_class(raw: str | None, *, allow_legacy: bool = True) -> str:
    """Normaliza rótulos com subgrupo explícito; rótulos legados sem subgrupo só com allow_legacy=True."""
    text = str(raw or "").strip()
    if not text:
        return ""
    if re.fullmatch(r"B[1-4]", text, re.IGNORECASE):
        return text
    if text in (
        "B1 — Residencial",
        "B2 — Rural",
        "B3 — Comercial / Serviços",
        "B3 — Industrial BT",
        "B4 — Poder Público",
    ):
        return text
    if text == "Serviço Público":
        return text if allow_legacy else text
    key = _norm_class_key(text)
    if key in _EXPLICIT_SUBGROUP_ALIASES:
        return _EXPLICIT_SUBGROUP_ALIASES[key]
    for alias, canonical in _EXPLICIT_SUBGROUP_ALIASES.items():
        if _norm_class_key(alias) == key:
            return canonical
    if not allow_legacy:
        # Preserva exatamente o texto lido da fatura quando não há subgrupo explícito (B1-B4/A1-AS).
        if re.search(r"\b(b[1-4]|a(?:3a|[1-4]|s))\b", key):
            if "industrial" in key:
                return "B3 — Industrial BT" if "b3" in key else text
            if "rural" in key:
                return "B2 — Rural" if "b2" in key else text
            if "poder publico" in key:
                return "B4 — Poder Público" if "b4" in key else text
            if "comercial" in key:
                return "B3 — Comercial / Serviços" if "b3" in key else text
            if "residencial" in key:
                return "B1 — Residencial" if "b1" in key else text
        return text
    if key in _LEGACY_BARE_CLASS_ALIASES:
        return _LEGACY_BARE_CLASS_ALIASES[key]
    for alias, canonical in _LEGACY_BARE_CLASS_ALIASES.items():
        if _norm_class_key(alias) == key:
            return canonical
    if "industrial" in key:
        return "B3 — Industrial BT"
    if "rural" in key:
        return "B2 — Rural"
    if "servico publico" in key:
        return "Serviço Público"
    if "poder publico" in key:
        return "B4 — Poder Público"
    if "comercial" in key:
        return "B3 — Comercial / Serviços"
    if "residencial" in key:
        return "B1 — Residencial"
    return text


def _project_consumer_class(raw: str, subgroup: str, *, allow_legacy: bool = True) -> str:
    # Só expande um rótulo antigo se o próprio subgrupo confirmar o código.
    # "Grupo B" por si só não confirma B1, B2, B3 ou B4.
    if allow_legacy and re.fullmatch(r"B[1-4]", subgroup, re.IGNORECASE):
        expanded = normalize_consumer_class(raw)
        if expanded.startswith(subgroup.upper() + " "):
            return expanded
    return normalize_consumer_class(raw, allow_legacy=False)


def is_grupo_b_subgroup(subgroup: str | None) -> bool:
    """Retorna True para subgrupos de baixa tensão (vazio, 'Grupo B...' ou B1–B4)."""
    clean = str(subgroup or "").strip().lower()
    if not clean:
        return True
    if clean.startswith("grupo b"):
        return True
    if clean.startswith("grupo a"):
        return False
    if re.match(r"^b[1-4]\b", clean):
        return True
    if re.match(r"^a(?:3a|[1-4]|s)\b", clean):
        return False
    return False


def derive_compensation_modality(
    allocations: list[Any] | None,
    holder_document: str | None,
    requested_modality: str | None = None,
) -> Literal["local", "remoto", "multiplas", "compartilhada"]:
    """Deriva modalidade a partir das UCs beneficiárias e titularidade (sem duplicação silenciosa)."""
    items = allocations or []
    if not items:
        return "local"
    if requested_modality == "multiplas":
        return "multiplas"
    owner_digits = _digits(holder_document)
    same_holder = True
    for row in items:
        doc_val = row.get("document") if isinstance(row, dict) else getattr(row, "document", "")
        row_digits = _digits(doc_val)
        if not row_digits:
            continue
        if owner_digits and row_digits != owner_digits:
            if not (len(owner_digits) == len(row_digits) == 14 and owner_digits[:8] == row_digits[:8]):
                same_holder = False
                break
    if requested_modality == "compartilhada":
        return "compartilhada"
    return "remoto" if same_holder else "compartilhada"


def _read_contacts(project: Any, canonical: dict[str, Any], forms: dict[str, Any]) -> CanonicalContacts:
    cliente = getattr(project, "cliente", None)
    saved_contacts = canonical.get("contacts") if isinstance(canonical.get("contacts"), dict) else {}

    def _pick(key: str, *fallbacks: Any) -> str:
        if key in saved_contacts:
            return str(saved_contacts.get(key) or "").strip()
        for fb in fallbacks:
            val = str(fb or "").strip()
            if val:
                return val
        return ""

    phone = _pick("phone", getattr(cliente, "decrypted_telefone", ""), forms.get("phone"))
    email = _pick("email", getattr(cliente, "decrypted_email", ""), forms.get("email"))
    mobile = _pick("mobile", forms.get("mobile"), phone)
    business_phone = _pick("business_phone", forms.get("business_phone"))
    return CanonicalContacts(
        phone=phone,
        mobile=mobile,
        business_phone=business_phone,
        email=email,
    )


def resolve_applicant_is_holder(
    project: Any = None,
    state: dict[str, Any] | None = None,
    cfg: dict[str, Any] | None = None,
) -> bool:
    """Retorna True quando o solicitante é o próprio titular (precedência: canonical_data > official_forms > guided_flow > cfg > True)."""
    eff_cfg = cfg if isinstance(cfg, dict) else (getattr(project, "homologation_config", None) or {})
    if not isinstance(eff_cfg, dict):
        eff_cfg = {}
    canonical = getattr(project, "canonical_data", None) if project is not None else None
    canonical = canonical if isinstance(canonical, dict) else {}
    forms = eff_cfg.get("official_forms") if isinstance(eff_cfg.get("official_forms"), dict) else {}

    for raw_role in (canonical.get("applicant_role"), forms.get("applicant_role")):
        if isinstance(raw_role, str) and raw_role.strip():
            return raw_role.strip().lower() == "titular"

    eff_state = state if isinstance(state, dict) else eff_cfg.get("guided_flow")
    if isinstance(eff_state, dict) and "applicant_is_holder" in eff_state:
        raw_val = eff_state.get("applicant_is_holder")
        if raw_val is not None:
            return bool(raw_val)

    if "applicant_is_holder" in eff_cfg and eff_cfg.get("applicant_is_holder") is not None:
        return bool(eff_cfg.get("applicant_is_holder"))

    return True


def resolve_applicant(
    project: Any,
    *,
    role: ApplicantRole | str | None = None,
    contacts: CanonicalContacts | None = None,
    forms: dict[str, Any] | None = None,
) -> CanonicalApplicant:
    """Resolve solicitante automaticamente: titular -> Cliente, integrador/rt -> TechnicalProfile."""
    cfg = dict(getattr(project, "homologation_config", None) or {})
    canonical = getattr(project, "canonical_data", None)
    canonical = canonical if isinstance(canonical, dict) else {}
    forms_dict = forms if forms is not None else dict(cfg.get("official_forms") or {})
    eff_contacts = contacts or _read_contacts(project, canonical, forms_dict)

    chosen_role = (
        role
        or canonical.get("applicant_role")
        or forms_dict.get("applicant_role")
        or ("titular" if resolve_applicant_is_holder(project, cfg={**cfg, "official_forms": forms_dict}) else "terceiro")
    )
    if chosen_role == "titular":
        saved_contacts = canonical.get("contacts") if isinstance(canonical.get("contacts"), dict) else {}
        phone_owned = ("phone" in saved_contacts) or ("mobile" in saved_contacts)
        email_owned = "email" in saved_contacts
        phone = (
            (eff_contacts.phone or eff_contacts.mobile)
            if phone_owned
            else (eff_contacts.phone or eff_contacts.mobile or str(forms_dict.get("applicant_phone") or "").strip())
        )
        email = (
            eff_contacts.email
            if email_owned
            else (eff_contacts.email or str(forms_dict.get("applicant_email") or "").strip())
        )
        return CanonicalApplicant(
            role="titular",
            name=str(getattr(project, "client_name", "") or "").strip() or str(forms_dict.get("applicant") or "").strip(),
            phone=phone,
            email=email,
        )
    if chosen_role in ("integrador", "rt"):
        prof = getattr(project, "technical_profile", None)
        return CanonicalApplicant(
            role=chosen_role,  # type: ignore[arg-type]
            name=(
                str(getattr(prof, "engineer_name", "") or "").strip()
                or str(getattr(prof, "company_name", "") or "").strip()
                or str(forms_dict.get("applicant") or "").strip()
            ),
            phone=str(getattr(prof, "phone", "") or "").strip() or str(forms_dict.get("applicant_phone") or "").strip(),
            email=str(getattr(prof, "email", "") or "").strip() or str(forms_dict.get("applicant_email") or "").strip(),
        )
    return CanonicalApplicant(
        role="terceiro",
        name=str(forms_dict.get("applicant") or "").strip(),
        phone=str(forms_dict.get("applicant_phone") or "").strip(),
        email=str(forms_dict.get("applicant_email") or "").strip(),
    )


def resolve_canonical_coordinates(project: Any) -> tuple[CanonicalCoordinateRef | None, CanonicalCoordinateRef | None]:
    """Lê ponto canônico de entrada e centroide separado a partir de localizacao_v1 (ou fallback explícito)."""
    cfg = dict(getattr(project, "homologation_config", None) or {})
    loc = cfg.get("localizacao_v1") if isinstance(cfg.get("localizacao_v1"), dict) else {}
    points = loc.get("points") if isinstance(loc.get("points"), dict) else {}
    address = str(getattr(project, "installation_address", "") or "").strip()
    canonical = getattr(project, "canonical_data", None)
    cleared = set(canonical.get("cleared_fields") or []) if isinstance(canonical, dict) else set()
    uc = str(getattr(project, "uc_number", None) or cfg.get("uc_number") or "").strip()
    if not uc and "uc_number" not in cleared:
        uc = str(loc.get("uc") or "").strip()  # legado localizacao_v1.uc
    loc_valid = (
        (not loc.get("address") or loc.get("address") == address)
        and (not loc.get("uc") or loc.get("uc") == uc)
    )

    def _to_ref(role: Literal["entrada", "centroide"], raw: Any) -> CanonicalCoordinateRef | None:
        if not isinstance(raw, dict):
            return None
        lat = raw.get("lat")
        lon = raw.get("lon")
        if lat is None or lon is None:
            return None
        return CanonicalCoordinateRef(
            role=role,
            latitude=float(lat),
            longitude=float(lon),
            source=str(raw.get("source") or ""),
            confirmed=bool(raw.get("confirm", False)),
            precision_m=float(raw["distance"]) if isinstance(raw.get("distance"), (int, float)) else None,
            responsible=str(raw.get("confirmed_by") or ""),
        )

    entry = _to_ref("entrada", points.get("entrada")) if loc_valid else None
    centroid = _to_ref("centroide", points.get("centroide")) if loc_valid else None
    return entry, centroid


def resolve_canonical_grounding(project: Any) -> CanonicalGrounding:
    """Unifica seção do terra, hastes, especificação e resistência entre canonical_data, levantamento, BOM e forms."""
    cfg = dict(getattr(project, "homologation_config", None) or {})
    canonical = getattr(project, "canonical_data", None)
    canonical = canonical if isinstance(canonical, dict) else {}
    cg = canonical.get("grounding") if isinstance(canonical.get("grounding"), dict) else {}
    survey_cfg = cfg.get("site_survey") if isinstance(cfg.get("site_survey"), dict) else {}
    forms = cfg.get("official_forms") if isinstance(cfg.get("official_forms"), dict) else {}
    sizing = getattr(project, "sizing_details", None) or {}
    bom = (sizing.get("bom") or {}).get("values", {}) if isinstance(sizing, dict) else {}

    earth_mm2 = (
        cg.get("earth_mm2")
        if cg.get("earth_mm2") is not None
        else survey_cfg.get("earth_mm2")
        if survey_cfg.get("earth_mm2") is not None
        else forms.get("earth_mm2")
    )
    rods = (
        cg.get("rods")
        if cg.get("rods") is not None
        else survey_cfg.get("rods")
        if survey_cfg.get("rods") is not None
        else bom.get("rods")
    )
    rod_spec = str(cg.get("rod_spec") or bom.get("rod") or "").strip()
    resistance = (
        cg.get("resistance_ohm")
        if cg.get("resistance_ohm") is not None
        else survey_cfg.get("resistance")
    )
    return CanonicalGrounding(
        earth_mm2=float(earth_mm2) if earth_mm2 is not None else None,
        rods=int(rods) if rods is not None else None,
        rod_spec=rod_spec,
        resistance_ohm=float(resistance) if resistance is not None else None,
    )


def read_canonical_source(project: Any) -> CanonicalSourceSnapshot:
    """Constrói visão canônica única com fallback retrocompatível para projetos legados e SimpleNamespace."""
    cfg = dict(getattr(project, "homologation_config", None) or {})
    canonical = getattr(project, "canonical_data", None)
    canonical = canonical if isinstance(canonical, dict) else {}
    forms = cfg.get("official_forms") if isinstance(cfg.get("official_forms"), dict) else {}
    loc = cfg.get("localizacao_v1") if isinstance(cfg.get("localizacao_v1"), dict) else {}

    raw_prov = canonical.get("provenance_v1") or cfg.get("provenance_v1") or {}
    from app.schemas.field_provenance import read_saved_provenance
    prov_map = read_saved_provenance(raw_prov)

    cleared = set(canonical.get("cleared_fields") or [])
    uc_number = (
        ""
        if "uc_number" in cleared
        else str(getattr(project, "uc_number", None) or cfg.get("uc_number") or loc.get("uc") or "").strip()
    )
    raw_class = "" if "consumer_class" in cleared else str(getattr(project, "consumer_class", None) or cfg.get("consumer_class") or "").strip()
    subgroup = "" if "subgroup" in cleared else str(getattr(project, "subgroup", None) or cfg.get("subgroup") or "").strip()
    consumer_class = _project_consumer_class(raw_class, subgroup)
    grid_voltage = "" if "grid_voltage" in cleared else str(getattr(project, "grid_voltage", None) or cfg.get("grid_voltage") or "").strip()
    inst_addr = str(getattr(project, "installation_address", None) or "").strip()
    mailing_addr = str(canonical.get("mailing_address") or loc.get("mailing") or "").strip()

    raw_inst_struct = canonical.get("installation_address_structured")
    inst_struct = (
        StructuredAddress(**raw_inst_struct)
        if isinstance(raw_inst_struct, dict)
        else parse_structured_address(inst_addr)
    )
    raw_mail_struct = canonical.get("mailing_address_structured")
    mail_struct = (
        StructuredAddress(**raw_mail_struct)
        if isinstance(raw_mail_struct, dict)
        else (parse_structured_address(mailing_addr) if mailing_addr else None)
    )

    contacts = _read_contacts(project, canonical, forms)
    applicant = resolve_applicant(project, contacts=contacts, forms=forms)
    allocs = cfg.get("credit_allocations") or []
    modality = derive_compensation_modality(
        allocs,
        str(getattr(project, "client_document", "") or ""),
        forms.get("modality"),
    )
    entry_coord, centroid_coord = resolve_canonical_coordinates(project)
    grounding = resolve_canonical_grounding(project)

    return CanonicalSourceSnapshot(
        client_name=str(getattr(project, "client_name", "") or "").strip(),
        client_document=str(getattr(project, "client_document", "") or "").strip(),
        uc_number=uc_number,
        utility_company=str(getattr(project, "utility_company", "") or "").strip(),
        consumer_class=consumer_class,
        subgroup=subgroup,
        grid_voltage=grid_voltage,
        connection_type=str(getattr(project, "connection_type", "") or "").strip(),
        reference_month=str(canonical.get("reference_month") or cfg.get("reference_month") or "").strip(),
        installation_address=inst_addr,
        mailing_address=mailing_addr,
        installation_address_structured=inst_struct,
        mailing_address_structured=mail_struct,
        contacts=contacts,
        applicant=applicant,
        modality=modality,
        entry_coordinate=entry_coord,
        generation_centroid=centroid_coord,
        grounding=grounding,
        provenance_v1=prov_map,
    )


def refresh_installation_address(project: Any) -> None:
    """Descarta elementos do endereço anterior que a nova leitura não comprova."""
    parsed = parse_structured_address(project.installation_address)
    data = parsed.model_dump() if parsed else {}
    project.canonical_data = dict(project.canonical_data or {}, installation_address_structured=data)
    cfg = dict(project.homologation_config or {})
    for key in ("official_forms", "official_forms_draft"):
        if cfg.get(key):
            form = dict(cfg[key])
            for part in ("street", "number", "district", "city", "state", "postal_code"):
                form[part] = data.get(part) or ""
            cfg[key] = form
    project.homologation_config = cfg


def apply_canonical_update(
    project: Any,
    updates: dict[str, Any],
    *,
    allow_legacy_class: bool | None = None,
) -> None:
    """Atualiza colunas canônicas, espelha em homologation_config e mantém canonical_data cifrado."""
    cfg = dict(getattr(project, "homologation_config", None) or {})
    canonical = dict(getattr(project, "canonical_data", None) or {}) if hasattr(project, "canonical_data") else {}
    cleared = set(canonical.get("cleared_fields") or [])

    if "uc_number" in updates and updates["uc_number"] is not None:
        uc = str(updates["uc_number"]).strip()
        if hasattr(project, "uc_number"):
            project.uc_number = uc
        cfg["uc_number"] = uc
        cleared.discard("uc_number") if uc else cleared.add("uc_number")

    if "subgroup" in updates and updates["subgroup"] is not None:
        sub = str(updates["subgroup"]).strip()
        if hasattr(project, "subgroup"):
            project.subgroup = sub
        cfg["subgroup"] = sub
        cleared.discard("subgroup") if sub else cleared.add("subgroup")

    if "consumer_class" in updates and updates["consumer_class"] is not None:
        eff_sub = (
            str(updates["subgroup"]).strip()
            if "subgroup" in updates and updates["subgroup"] is not None
            else str(getattr(project, "subgroup", None) or cfg.get("subgroup") or "").strip()
        )
        cls = _project_consumer_class(
            str(updates["consumer_class"]), eff_sub, allow_legacy=allow_legacy_class is not False
        )
        if hasattr(project, "consumer_class"):
            project.consumer_class = cls
        cfg["consumer_class"] = cls
        cleared.discard("consumer_class") if cls else cleared.add("consumer_class")

    if "grid_voltage" in updates and updates["grid_voltage"] is not None:
        gv = str(updates["grid_voltage"]).strip()
        if hasattr(project, "grid_voltage"):
            project.grid_voltage = gv
        cfg["grid_voltage"] = gv or None
        cleared.discard("grid_voltage") if gv else cleared.add("grid_voltage")

    if "reference_month" in updates and updates["reference_month"] is not None:
        rm = str(updates["reference_month"]).strip()
        canonical["reference_month"] = rm
        cfg["reference_month"] = rm

    if "installation_address_structured" in updates and updates["installation_address_structured"] is not None:
        val = updates["installation_address_structured"]
        data = val.model_dump() if hasattr(val, "model_dump") else dict(val)
        canonical["installation_address_structured"] = data
        for form_key in ("official_forms", "official_forms_draft"):
            if isinstance(cfg.get(form_key), dict):
                forms = dict(cfg[form_key])
                for key in ("street", "number", "district", "city", "state", "postal_code"):
                    if key in data and data[key] is not None:
                        forms[key] = str(data[key]).strip()
                cfg[form_key] = forms

    if "mailing_address_structured" in updates and updates["mailing_address_structured"]:
        val = updates["mailing_address_structured"]
        data = val.model_dump() if hasattr(val, "model_dump") else dict(val)
        canonical["mailing_address_structured"] = data

    if "mailing_address" in updates and updates["mailing_address"] is not None:
        canonical["mailing_address"] = str(updates["mailing_address"]).strip()

    if "contacts" in updates and isinstance(updates["contacts"], dict):
        contacts = dict(canonical.get("contacts") or {})
        updated_contacts: dict[str, str] = {}
        for k, v in updates["contacts"].items():
            if v is not None:
                cleaned = str(v).strip()
                contacts[k] = cleaned
                updated_contacts[k] = cleaned
        canonical["contacts"] = contacts
        for form_key in ("official_forms", "official_forms_draft"):
            if isinstance(cfg.get(form_key), dict):
                forms = dict(cfg[form_key])
                for k in ("phone", "email", "mobile", "business_phone"):
                    if k in updated_contacts:
                        forms[k] = updated_contacts[k]
                cfg[form_key] = forms

    if "provenance_v1" in updates and isinstance(updates["provenance_v1"], dict):
        prov = dict(canonical.get("provenance_v1") or {})
        for k, v in updates["provenance_v1"].items():
            prov[k] = v.model_dump() if hasattr(v, "model_dump") else dict(v)
        canonical["provenance_v1"] = prov
        cfg["provenance_v1"] = prov

    for key in ("loads", "declarations", "applicant_role"):
        if updates.get(key) is not None:
            canonical[key] = updates[key]

    if "grounding" in updates and isinstance(updates["grounding"], dict):
        grounding = dict(canonical.get("grounding") or {})
        grounding.update({k: v for k, v in updates["grounding"].items() if v is not None})
        canonical["grounding"] = grounding

    if cleared:
        canonical["cleared_fields"] = sorted(cleared)
    else:
        canonical.pop("cleared_fields", None)

    if hasattr(project, "canonical_data"):
        project.canonical_data = canonical
    project.homologation_config = cfg


def resolve_energisa_effective_forms(project: Any, cfg: Any) -> Any:
    """Devolve cópia não mutante de cfg enriquecida pela fonte canônica (sem obrigar redigitação)."""
    snap = read_canonical_source(project)
    eff = deepcopy(cfg)

    canonical = getattr(project, "canonical_data", None) or {}
    cleared = set(canonical.get("cleared_fields") or [])
    proj_cfg = getattr(project, "homologation_config", None) or {}
    for key in ("uc_number", "consumer_class", "subgroup", "grid_voltage"):
        val = getattr(snap, key)
        if val or key in cleared:
            setattr(eff, key, (val or None) if key == "grid_voltage" else val)

    forms = getattr(eff, "official_forms", None)
    if forms is None:
        return eff

    raw_addr = canonical.get("installation_address_structured")
    if isinstance(raw_addr, dict):
        for attr in ("street", "number", "district", "city", "state", "postal_code"):
            if attr in raw_addr and raw_addr[attr] is not None:
                setattr(forms, attr, str(raw_addr[attr]).strip())
    elif snap.installation_address_structured:
        for attr in ("street", "number", "district", "city", "state", "postal_code"):
            val = getattr(snap.installation_address_structured, attr, "")
            if val and not getattr(forms, attr):
                setattr(forms, attr, val)

    saved_contacts = canonical.get("contacts") if isinstance(canonical.get("contacts"), dict) else {}
    contacts = _read_contacts(project, canonical, forms.model_dump())
    applicant = resolve_applicant(project, contacts=contacts, forms=forms.model_dump())
    for key in ("phone", "email", "mobile", "business_phone"):
        value = getattr(contacts, key, "")
        if value or key in saved_contacts:
            setattr(forms, key, value)
    if applicant.name:
        forms.applicant = applicant.name
    phone_owned = applicant.role == "titular" and (("phone" in saved_contacts) or ("mobile" in saved_contacts))
    email_owned = applicant.role == "titular" and ("email" in saved_contacts)
    if applicant.phone or phone_owned:
        forms.applicant_phone = applicant.phone
    if applicant.email or email_owned:
        forms.applicant_email = applicant.email
    for key in ("loads", "declarations"):
        if key in canonical:
            setattr(forms, key, getattr(type(forms).model_validate({key: canonical[key]}), key))

    # Modalidade sincronizada a partir de beneficiárias
    if getattr(eff, "credit_allocations", None):
        derived = derive_compensation_modality(
            eff.credit_allocations,
            snap.client_document,
            getattr(forms, "modality", None),
        )
        forms.modality = derived
    elif getattr(forms, "modality", None) in (None, ""):
        forms.modality = "local"

    # Coordenada canônica da entrada
    coord_owned = ("localizacao_v1" in proj_cfg) or ("entry_coordinate" in cleared)
    if snap.entry_coordinate:
        forms.entry_latitude = snap.entry_coordinate.latitude
        forms.entry_longitude = snap.entry_coordinate.longitude
    elif coord_owned:
        forms.entry_latitude = None
        forms.entry_longitude = None
    if snap.grounding.earth_mm2 is not None:
        forms.earth_mm2 = int(round(snap.grounding.earth_mm2))
    if getattr(eff, "site_survey", None):
        for key, val in (("rods", snap.grounding.rods), ("resistance", snap.grounding.resistance_ohm),
                         ("earth_mm2", snap.grounding.earth_mm2)):
            if val is not None:
                setattr(eff.site_survey, key, val)
    return eff
