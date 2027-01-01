import csv
import io
import json
from html import escape

from app.schemas.bom import FIELDS
from app.services.equipment_library import _read_equipment_asset_bytes
from app.services.storage_service import extract_storage_key_from_ref


def scope(v):
    storage = "sem armazenamento"
    if v["battery"] == "Sim":
        storage = (
            f"{v['batteries']} bateria(s) {v['chemistry']} · {v.get('energy') or 'a definir'} kWh · {v['backup']}"
        )
    grid = v["entrance"]
    if "Transformador" in grid:
        grid += f" {v['kva'] or '—'} kVA {v['ratio']}"
    return f"{v['roof']} · {v['material']} · {storage} · adequação de padrão — {grid}"


def protection(v):
    dc = v["topology"]
    if dc != "Sem string box":
        dc += f" · seccionadora CC {v['dc_poles']}P {v['switch_a']:g}A {v['dc_v']}V"
    if v["fuse"] != "Sem fusível":
        dc += f" · fusível gPV {v['fuse_a']:g}A {v['dc_v']}V ({v['fuse']})"
    if v["dc_breaker"]:
        dc += f" · DJ CC {v['dc_breaker']:g}A {v['dc_breaker_v']}V"
    ac = v["dr"]
    if ac != "Sem DR":
        ac += f" tipo {v['dr_type']} {v['dr_a']:g}A {v['dr_ma']}mA"
    if v["disconnect"] == "Sim":
        ac += " · seccionadora CA LOTO"
    if v["relay"]:
        ac += " · Relé " + v["ansi"]
    if v["meter"] or v["smart"] or v["zero"]:
        ac += " · Medição TC"
    ac += " · " + v["entrance"]
    ground = f"{v['earth']} {v['pe']:g} mm² · " + ("BEP" if v["bep"] else "BEP existente")
    if v["rods"]:
        ground += f" · {v['rods']} haste(s) {v['rod']} · {v['bond']}"
    return dc, ac, ground


def appendix(project, technical=False):
    bom = (project.sizing_details or {}).get("bom")
    if not bom:
        return ""
    v = bom["values"]
    lines = [scope(v)]
    if technical:
        lines.extend(
            [
                *protection(v),
                project.sizing_details["string_configuration"],
                f"NBR 17193 · {v['fire']} · AFCI {v['afci']} · FDR / Rapid Shutdown {v['rsd']} · emergência {v['location'] or '—'}",
                *(alert["message"] for alert in bom["alerts"]),
            ]
        )
    else:
        excluded = [i["descricao"] for i in bom["items"] if not i["incluir_na_proposta"]]
        lines.append("Exclusões — " + (", ".join(excluded) if excluded else "nenhuma indicada"))
        if bom["totals"]["unpriced"]:
            lines.append(
                f"Orçamento parcial · {bom['totals']['unpriced']} itens sem preço. Revisar antes do aceite."
            )
    result = (
        '<section style="break-before:page;page-break-before:always;font-family:\'Liberation Sans\',Arial,\'DejaVu Sans\',sans-serif;'
        'font-size:8.2pt;line-height:1.38;color:#111111;background:#FFFFFF;overflow-wrap:anywhere;">'
        '<h2 style="margin:0 0 5pt 0;padding-bottom:1.5pt;font-size:9pt;font-weight:700;text-transform:uppercase;'
        'letter-spacing:0.25pt;color:#111111;border-bottom:0.75pt solid #111111;">'
        'Anexo A — Escopo técnico do projeto</h2>'
    )
    summary_rows = "".join(
        f'<tr><td style="padding:2.8pt 4pt;border-bottom:0.4pt solid #D4D4D4;color:#111111;">{escape(line)}</td></tr>'
        for line in lines
    )
    result += (
        '<table style="width:100%;border-collapse:collapse;border-top:1pt solid #111111;border-bottom:1pt solid #111111;'
        'margin:3pt 0 7pt 0;"><tbody>'
        f"{summary_rows}</tbody></table>"
    )
    if technical:
        param_rows = ""
        for title in (
            "Aplicação e montagem",
            "Geometria e insumos por mesa",
            "Segurança contra incêndio · NBR 17193",
        ):
            details = " · ".join(
                f"{field['label']} = {v[k]}"
                for k, field in FIELDS.items()
                if field["group"] == title and v[k] is not None and v[k] != ""
            )
            param_rows += (
                '<tr>'
                f'<th style="width:32%;text-align:left;padding:3pt 4pt;border-bottom:0.4pt solid #D4D4D4;'
                f'font-weight:700;color:#111111;vertical-align:top;font-size:7.3pt;">{escape(title)}</th>'
                f'<td style="padding:3pt 4pt;border-bottom:0.4pt solid #D4D4D4;color:#111111;'
                f'vertical-align:top;font-size:7.3pt;">{escape(details)}</td>'
                '</tr>'
            )
        result += (
            '<h3 style="margin:6pt 0 3pt 0;font-size:8pt;font-weight:700;text-transform:uppercase;color:#111111;">'
            'A.1 Parâmetros técnicos</h3>'
            '<table style="width:100%;border-collapse:collapse;border-top:1pt solid #111111;border-bottom:1pt solid #111111;'
            f'margin:2pt 0 7pt 0;"><tbody>{param_rows}</tbody></table>'
        )
        item_rows = ""
        for item in bom["items"]:
            params = " · ".join(
                f"{FIELDS.get(k, {}).get('label', k)} = {val}"
                for k, val in item["especificacoes_json"].items()
                if val is not None and val != ""
            )
            item_rows += (
                '<tr style="break-inside:avoid;page-break-inside:avoid;">'
                f'<td style="padding:2.8pt 4pt;border-bottom:0.4pt solid #D4D4D4;white-space:nowrap;'
                f'font-family:\'Liberation Mono\',\'DejaVu Sans Mono\',monospace;font-size:7pt;">'
                f'{item["quantidade"]:g} {escape(item["unidade"])}</td>'
                f'<td style="padding:2.8pt 4pt;border-bottom:0.4pt solid #D4D4D4;font-weight:700;font-size:7.2pt;">'
                f'{escape(item["descricao"])}</td>'
                f'<td style="padding:2.8pt 4pt;border-bottom:0.4pt solid #D4D4D4;font-size:7.1pt;">'
                f'{escape(item["fabricante"])} {escape(item["modelo"])}</td>'
                f'<td style="padding:2.8pt 4pt;border-bottom:0.4pt solid #D4D4D4;font-size:7pt;color:#333333;">'
                f'{escape(params)}</td>'
                '</tr>'
            )
        result += (
            '<h3 style="margin:6pt 0 3pt 0;font-size:8pt;font-weight:700;text-transform:uppercase;color:#111111;">'
            'A.2 Relação de materiais e especificações</h3>'
            '<table style="width:100%;border-collapse:collapse;border-top:1pt solid #111111;border-bottom:1pt solid #111111;'
            'margin:2pt 0 4pt 0;">'
            '<thead><tr>'
            '<th style="background:#F5F5F5;color:#111111;padding:3pt 4pt;text-align:left;font-size:6.8pt;'
            'text-transform:uppercase;border-bottom:0.75pt solid #111111;">Qtd./Un.</th>'
            '<th style="background:#F5F5F5;color:#111111;padding:3pt 4pt;text-align:left;font-size:6.8pt;'
            'text-transform:uppercase;border-bottom:0.75pt solid #111111;">Descrição</th>'
            '<th style="background:#F5F5F5;color:#111111;padding:3pt 4pt;text-align:left;font-size:6.8pt;'
            'text-transform:uppercase;border-bottom:0.75pt solid #111111;">Fabricante / Modelo</th>'
            '<th style="background:#F5F5F5;color:#111111;padding:3pt 4pt;text-align:left;font-size:6.8pt;'
            'text-transform:uppercase;border-bottom:0.75pt solid #111111;">Especificações</th>'
            f'</tr></thead><tbody>{item_rows}</tbody></table>'
        )
    return result.replace("= True", "= Sim").replace("= False", "= Não") + "</section>"


def zip_materials(project, files):
    bom = (project.sizing_details or {}).get("bom")
    if not bom:
        return
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    fields = [
        "chave",
        "categoria",
        "subcategoria",
        "descricao",
        "codigo_sku",
        "fabricante",
        "modelo",
        "especificacoes_json",
        "unidade",
        "quantidade",
        "modo_selecao",
        "preco_unitario",
        "origem_preco",
        "subtotal",
        "incluir_na_proposta",
        "datasheet_url",
        "certificacao_ref",
    ]
    writer.writerow(fields)
    seen = set()
    bundled_paths: dict[str, str] = {}
    for index, item in enumerate(bom["items"], 1):
        url = item.get("datasheet_url")
        safe_ref = "Indisponível"
        if url:
            if url in bundled_paths:
                safe_ref = bundled_paths[url]
            elif url not in seen:
                seen.add(url)
                key = extract_storage_key_from_ref(url)
                if url.startswith("/equipment-assets/") or (key and key.startswith(f"tenants/{project.integrador_id}/")):
                    content = _read_equipment_asset_bytes(url)
                    if content and content.startswith(b"%PDF-"):
                        zip_path = f"datasheets/item_{index:03}.pdf"
                        files[zip_path] = content
                        bundled_paths[url] = zip_path
                        safe_ref = zip_path
                    elif url.startswith("/equipment-assets/"):
                        safe_ref = "Catálogo oficial"
            elif url.startswith("/equipment-assets/"):
                safe_ref = "Catálogo oficial"
        row = []
        for k in fields:
            value = safe_ref if k == "datasheet_url" else item.get(k)
            if k == "especificacoes_json":
                value = json.dumps(value, ensure_ascii=False)
            elif k == "preco_unitario" and value is None:
                value = "Não precificado"
            elif isinstance(value, float):
                value = str(value).replace(".", ",")
            if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                value = "'" + value
            row.append(value)
        writer.writerow(row)
    files["bom_materiais.csv"] = out.getvalue().encode("utf-8-sig")
