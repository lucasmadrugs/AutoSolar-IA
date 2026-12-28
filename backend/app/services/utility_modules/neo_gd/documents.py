"""Documentos de apoio gerados localmente. Os originais do portal ficam intactos no ZIP."""
from html import escape

from weasyprint import HTML

from app.core.pdf_security import safe_weasyprint_url_fetcher
from app.services.canonical_source import read_canonical_source
from ..coordinates import format_sirgas_bundle
from .evidence import collect
from .profiles import ELEKTRO, METER_BREAKER_EVIDENCE, ORDER_DISPOSITIONS, PROFILES, REVIEW, SCOPE_AND_TECH, VERSION
from .validation import fields

LIST = "08_Lista_Compensacao_Neoenergia.pdf"
REPORT = "09_Conferencia_Portal_e_Blocos.pdf"
INDEX = "10_Manifesto_Neoenergia.pdf"
_DISPOSITION_LABELS = dict(ORDER_DISPOSITIONS)


def text(value):
    if isinstance(value, bool):
        return "Sim" if value else "Não"
    return escape(str(value if value not in (None, "") else "Pendente"))


def table(rows):
    return "<table>" + "".join(f"<tr><th>{text(k)}</th><td>{text(v)}</td></tr>" for k, v in rows) + "</table>"


def pdf(dossier, title, content, fc, *, identify_project=True):
    profile = PROFILES[dossier.sigla_distribuidora]
    mode = "Conferência interna" if dossier.apto_para_protocolo else "Estudo com pendências"
    identification = (f"<p>{text(dossier.project_code)} · UC {text(dossier.uc_number)} · {profile.portal}</p>"
                      if identify_project else "")
    return HTML(string=f"""<html lang="pt-BR"><style>
      @page {{size:A4; margin:18mm; @bottom-right {{content:counter(page); font:9pt sans-serif}}}}
      body {{font:10pt/1.4 sans-serif;color:#153454}} h1 {{font-size:18pt}} h2 {{font-size:13pt;color:#036864}}
      table {{width:100%;table-layout:fixed;border-collapse:collapse}} tr {{break-inside:avoid}}
      th,td {{padding:5pt;text-align:left;vertical-align:top;border-bottom:1px solid #cad9e1;overflow-wrap:anywhere}}
      th {{width:40%;background:#f0f5f8}} section {{break-inside:avoid;text-align:center}}
      div {{border:1pt solid #036864;padding:6pt;background:#eef8f6}} h2 {{break-after:avoid}}
      </style><b>AutoSolar IA · {text(profile.name)} · {mode} · {VERSION}</b>
      <h1>{text(title)}</h1>{identification}
      <p>Documento de apoio. Conferir os modelos e assinaturas no portal da distribuidora.</p>
      {content}</html>""", url_fetcher=safe_weasyprint_url_fetcher).write_pdf(font_config=fc)


def add_documents(project, dossier, eng, files, fc):
    source = read_canonical_source(project)
    rows = [(f"UC {row.uc_number} · {row.holder_name}",
             f"{row.document} · {row.address} · " + f"{row.percentage:.2f}%".replace(".", ","))
            for row in dossier.credit_allocations]
    files[LIST] = pdf(dossier, "Lista de compensação", table([
        ("Titular", source.client_name), ("Modalidade", source.modality),
        *rows, ("UCs beneficiárias", len(rows)),
        *([("Total do portal incluindo a geradora", len(rows) + 1)] if dossier.sigla_distribuidora == ELEKTRO else [])]), fc)
    if dossier.sigla_distribuidora != ELEKTRO:
        return
    values = fields(project)
    rev = dossier.neo_review
    eq, dc, ac = eng.equipment, eng.dc_circuit, eng.ac_circuit
    gms = format_sirgas_bundle(dossier.latitude, dossier.longitude)["gms"] or {}
    data = [
        ("UC geradora", source.uc_number),
        ("Titular", source.client_name), ("CPF ou CNPJ", source.client_document),
        ("Classe e subgrupo", f"{source.consumer_class} · {source.subgroup}"),
        ("Local", source.installation_address), ("E-mail", source.contacts.email),
        ("Telefone", source.contacts.phone or source.contacts.mobile),
        ("Solicitante", f"{source.applicant.name} · {source.applicant.email}"),
        ("Coordenada decimal", f"{dossier.latitude} {dossier.longitude}"),
        ("GMS", " · ".join(gms.values())), ("Ligação", source.connection_type),
        ("Rede FN/FF (V)", dossier.grid_voltage), ("Disjuntor geral (A)", ac.entrance_breaker_a),
        ("Fases do inversor", dossier.inverter_phases), ("Disponibilizada (kW)", ac.available_power_kw),
        ("Instalada (kW)", f"{rev['installed_kw']} · {rev['band']}"),
        ("Área estimada (m²)", (project.sizing_details or {}).get("estimated_roof_area_m2")),
        ("Módulos", f"{eq.module_count} × {eq.module_model} · {eng.system_power_kwp} kWp"),
        ("Inversor", f"{eq.inverter_model} · {eng.inverter_power_kw} kW"),
        ("Percurso CC / CA (m)", f"{dc.dc_cable_distance_m} / {ac.ac_cable_distance_m}"),
        ("Proteção CC / CA", f"{dc.dc_spd_spec} · {ac.ac_breaker_spec}"),
        *[(f"String {s.string_index} · MPPT {s.mppt_index}", f"{s.modules_in_series} módulos · {s.fuse_spec}") for s in eng.strings],
    ]
    extra = []
    for key, (label, kind) in (SCOPE_AND_TECH | METER_BREAKER_EVIDENCE | REVIEW).items():
        if key not in values:
            continue
        value = values[key]
        if key == "neo_ordem_disposicao":
            value = _DISPOSITION_LABELS.get(str(value), value)
        elif key in ("neo_ordem_referencia", "neo_rede_excecao", "neo_desequilibrio", "neo_criterio_certificado"):
            value = "Registrada na conferência interna" if value else "Não informado"
        elif kind in ("text", "textarea"):
            value = "Registrado no projeto" if value else "Não informado"
        extra.append((label, value))
    order = ("Evidência escrita estruturada registrada na conferência interna." if dossier.apto_para_protocolo else
             "Confirmar a divergência por escrito com a distribuidora.")
    diagram = f"""<section><h2>Diagrama de blocos de suporte · BT</h2>
      <div>Rede ↔ Medição bidirecional ↔ Disjuntor geral</div>↕
      <div>Barramento da UC → Cargas locais</div>↑
      <div>Proteções CA · {text(ac.ac_breaker_spec)}</div>↑
      <div>Inversor · {text(eq.inverter_model)}</div>↑
      <div>Proteções CC · {text(dc.dc_spd_spec)}</div>↑
      <div>Arranjo fotovoltaico · {text(eng.system_power_kwp)} kWp</div></section>
      <p>DIS-NOR-030 §6.12.1.1 e DIS-NOR-031 §7.8.3 divergem. {order}
      O simplificado do portal acompanha o completo editável do projetista.</p>"""
    files[REPORT] = pdf(dossier, "Portal GD e complemento ao memorial", table(data) + diagram +
                        "<h2>Conferência interna</h2>" + table(extra), fc)
    _, index, originals = collect(project, source, include_bytes=True)
    if index != rev["documents"]:
        from fastapi import HTTPException
        raise HTTPException(409, "Os anexos mudaram durante a montagem do dossiê.")
    files.update(originals)


def equipment_index(dossier, fc):
    from .profiles import UPLOADS

    docs = (dossier.neo_review or {}).get("documents") or {}
    paths = [key for key in docs if key.startswith(("Anexos/neo_ficha_", "Anexos/neo_registro_"))]
    rows = []
    for key in paths:
        parts = key.split("/")
        kind = parts[1] if len(parts) > 1 else key
        label = UPLOADS.get(kind, kind)
        rows.append((f"{label} ({key})", docs[key]))
    return pdf(dossier, "Datasheets e INMETRO · índice de originais",
               "<p>Consulte no ZIP os arquivos conferidos para os modelos do memorial. "
               "A revisão humana não substitui a consulta ao registro oficial.</p>" +
               table(rows), fc, identify_project=False)


def index_pdf(dossier, manifest, fc):
    from app.services.dossier_manifest import export_manifest

    public = export_manifest(manifest)
    warning_html = ""
    if public.get("aviso_interno"):
        warning_html = (
            f"<div><strong>{text(public['aviso_interno'])}</strong></div>"
        )
    if "documents" in public:
        record = public["review"]
        rows = [("Versão conferida", record["digest"]), ("Conferência UTC", record["at"]),
                ("Usuário responsável", record["actor"]), ("Regras", public["rules"]),
                *public["sources"].items(), *public["documents"].items()]
    else:
        rows = [(item["filename"], item["sha256"]) for item in public.get("files", [])]
        rows.extend((key, item["sha256"]) for key, item in (public.get("templates") or {}).get("sources", {}).items())
    return pdf(dossier, "Manifesto de conferência · SHA-256",
               warning_html +
               "<p>Originais separados no ZIP. Hashes antes da consolidação. "
               "A conferência interna não autentica assinaturas, quitação ou registros INMETRO.</p>" +
               table(rows) + "".join(f"<p>{text(reason)}</p>" for reason in public.get("readiness_reasons", [])),
               fc, identify_project=False)
