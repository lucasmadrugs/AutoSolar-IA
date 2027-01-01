"""Cópia portátil. Só entradas cadastrais podem voltar à conta de origem."""
import base64
import csv
import hashlib
import io
import json
from datetime import datetime, timezone

from cryptography.fernet import InvalidToken
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.security_crypto import get_fernet
from app.models.audit_log import AuditLog
from app.models.bom import CatalogItem
from app.models.cliente import Cliente
from app.models.equipment_document import EquipmentDocument
from app.models.integrador import Usuario
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.bom import CatalogInput
from app.schemas.project import ProjectCreate
from app.services.audit_service import record_audit_log
from app.services.company_catalog import reference, store_item
from app.services.quota_service import lock_budget

LIMIT = 4 * 1024 * 1024
VERSION = "autosolar-conta-v1"
INVALID = "Backup inválido, alterado ou de outra conta. Use o JSON original."


def company_access(db, ctx):
    # Os registros da empresa não possuem autoria individual comprovável.
    return ctx.role in ("admin", "owner") and not db.scalar(select(Usuario.id).where(
        Usuario.integrador_id == ctx.integrador_id, Usuario.id != ctx.usuario_id,
    ).limit(1))


def audit(db, ctx, action, details, source=None):
    record_audit_log(db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id,
                     acao=action, entidade="projeto" if source else "backup",
                     entidade_id=source or ctx.usuario_id, detalhes=details, commit=False)


def _projects(tenant):
    return (Project.integrador_id == tenant, Project.anonimizado_lgpd.is_(False),
            or_(Project.cliente_id.is_(None), Project.cliente_id.in_(select(Cliente.id).where(*_clients(tenant)))))


def _clients(tenant):
    return (Cliente.integrador_id == tenant, Cliente.anonimizado_lgpd.is_(False))


def _equipment_keys(db, tenant):
    # Uma ficha própria também pode ter sua linha de preço no catálogo.
    return {f"{role}:{uid}" for role, uid in db.execute(
        select(EquipmentDocument.category, EquipmentDocument.id).filter_by(integrador_id=tenant)
    )}


def inventory(db, ctx):
    if not company_access(db, ctx):
        return {"completo": False}
    tenant = ctx.integrador_id
    ucs = set()
    count = 0
    for utility, number in db.execute(select(Project.utility_company, Project.uc_number).where(*_projects(tenant))):
        count += 1
        if number and number.strip():
            ucs.add((utility.strip().casefold(), number.strip().casefold()))
    keys = _equipment_keys(db, tenant)
    keys.update(db.scalars(select(CatalogItem.chave).filter_by(tenant_id=tenant)))
    return {"completo": True, "projetos": count, "ucs": len(ucs), "equipamentos": len(keys),
            "clientes": db.scalar(select(func.count(Cliente.id)).where(*_clients(tenant)))}


def _encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def _csv(data):
    rows = [{"grupo": group, **entry} for group in ("conta", "clientes", "projetos", "equipamentos")
            for entry in data[group]]
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(dict.fromkeys(k for r in rows for k in r)),
                            delimiter=";", quoting=csv.QUOTE_ALL)
    writer.writeheader()
    for row in rows:
        # Aspas CSV não impedem avaliação de fórmulas na planilha.
        writer.writerow({k: "'" + v if isinstance(v, str) and
                         (v.lstrip().startswith(("=", "-", "+", "@", "＝", "＋", "－", "＠"))
                          or v.startswith(("\t", "\r", "\n"))) else v for k, v in row.items()})
    return output.getvalue().encode("utf-8-sig")


def _collect(db, ctx, data, private, parameters):
    tenant = ctx.integrador_id
    profile = db.scalar(select(TechnicalProfile).filter_by(integrador_id=tenant))
    data["conta"][0].update(empresa=ctx.integrador_nome, telefone=profile.phone if profile else "",
                            endereco=profile.address if profile else "")
    for c in db.scalars(select(Cliente).where(*_clients(tenant)).order_by(Cliente.id)):
        data["clientes"].append(dict(id=c.id, nome=c.nome, telefone=c.telefone, email=c.email,
                                     endereco=c.endereco_completo))
    columns = (Project.id, Project.code, Project.cliente_id, Project.uc_number, Project.utility_company,
               Project.installation_address, Project.connection_type, Project.tariff_brl_kwh,
               Project.consumption_history, Project.module_power_wp)
    for p in db.execute(select(*columns).where(*_projects(tenant)).order_by(Project.id)):
        data["projetos"].append(dict(codigo=p.code, cliente=p.cliente_id, uc=p.uc_number,
                                    distribuidora=p.utility_company, endereco=p.installation_address))
        # Não serializar o ORM, anexos, projetos técnicos ou resultados de engenharia.
        private["entradas"].append(dict(id=p.id, connection_type=p.connection_type,
            tariff_brl_kwh=p.tariff_brl_kwh, module_power_wp=p.module_power_wp,
            consumption_history=[{k: m[k] for k in ("month", "kwh", "origin") if k in m}
                                 for m in p.consumption_history or []]))
    keys = set()
    for item in db.scalars(select(CatalogItem).filter_by(tenant_id=tenant).order_by(CatalogItem.id)):
        keys.add(item.chave)
        data["equipamentos"].append(dict(categoria=item.categoria, funcao=item.subcategoria,
            fabricante=item.fabricante, modelo=item.modelo, unidade=item.unidade, sku=item.codigo_sku,
            preco=str(item.preco_unitario) if item.preco_unitario is not None else None, ativo=item.ativo))
        role = "branch" if item.subcategoria.startswith("branch_") else item.subcategoria
        allowed = parameters.get(role, "").split()
        specs = {k: v for k, v in (item.especificacoes_json or {}).items() if k in allowed}
        private["itens"].append(dict(chave=item.chave, favorito=item.favorito, especificacoes=specs))
    for role, uid, brand, model in db.execute(select(
            EquipmentDocument.category, EquipmentDocument.id, EquipmentDocument.brand, EquipmentDocument.model_name
    ).filter_by(integrador_id=tenant).order_by(EquipmentDocument.id)):
        if f"{role}:{uid}" not in keys:
            data["equipamentos"].append(dict(categoria="Geração", funcao=role, fabricante=brand, modelo=model))


def export_data(db, ctx, fmt, parameters):
    full = company_access(db, ctx)
    data = {"versao": VERSION, "data": datetime.now(timezone.utc).isoformat(),
            "conta": [dict(nome=ctx.usuario_nome, email=ctx.usuario_email)],
            "clientes": [], "projetos": [], "equipamentos": []}
    private = {"tipo": VERSION, "empresa": ctx.integrador_id, "usuario": ctx.usuario_id,
               "entradas": [], "itens": []}
    if full:
        _collect(db, ctx, data, private, parameters)
    if fmt == "csv":
        raw = _csv(data)
    else:
        if full:
            private["resumo"] = hashlib.sha256(_encode(data)).hexdigest()
            data["restauracao"] = get_fernet().encrypt(_encode(private)).decode()
        raw = _encode(data)
    if len(raw) > LIMIT:
        raise HTTPException(413, "A cópia excede 4 MiB. Solicite apoio da operação.")
    audit(db, ctx, "BACKUP_EXPORTADO", {"formato": fmt, "completo": full})
    db.commit()
    return raw


def _open(raw, ctx):
    try:
        data = json.loads(raw.decode("utf-8"))
        # Recusa também chaves repetidas, valores não finitos e conteúdo anexado.
        if _encode(data) != raw or data["versao"] != VERSION:
            raise ValueError
        sealed = data.pop("restauracao").encode("ascii")
        if base64.urlsafe_b64encode(base64.b64decode(sealed, altchars=b"-_", validate=True)) != sealed:
            raise ValueError
        private = json.loads(get_fernet().decrypt(sealed))
        if (private["tipo"] != VERSION or private["empresa"] != ctx.integrador_id
                or private["usuario"] != ctx.usuario_id
                or private["resumo"] != hashlib.sha256(_encode(data)).hexdigest()):
            raise ValueError
        return data, private
    except (ValueError, InvalidToken, AttributeError, KeyError, TypeError, RecursionError, OverflowError):
        raise HTTPException(422, INVALID) from None


def _fill(row, fields):
    changed = 0
    for key, value in fields.items():
        if value and not getattr(row, key):
            setattr(row, key, value)
            changed += 1
    return changed


def restore(db: Session, ctx, raw, create_draft, validate_item):
    if not company_access(db, ctx):
        raise HTTPException(403, "A restauração exige acesso exclusivo à empresa.")
    data, private = _open(raw, ctx)
    tenant = ctx.integrador_id
    lock_budget(db, tenant, "projects")
    result = {"campos": 0, "projetos": 0, "itens": 0, "ignorados": 0}
    profile = db.scalar(select(TechnicalProfile).filter_by(integrador_id=tenant).with_for_update())
    if profile:
        account = data["conta"][0]
        result["campos"] += _fill(profile, {"phone": account["telefone"], "address": account["endereco"]})
    clients = {c.id: c for c in db.scalars(select(Cliente).where(*_clients(tenant)).order_by(Cliente.id)
                                          .with_for_update())}
    for contact in data["clientes"]:
        c = clients.get(contact["id"])
        if c and c.nome == contact["nome"]:
            result["campos"] += _fill(c, {"telefone": contact["telefone"], "email": contact["email"],
                                          "endereco_completo": contact["endereco"]})
        else:
            clients.pop(contact["id"], None)
            result["ignorados"] += 1

    _restore_projects(db, ctx, data, private, clients, create_draft, result)
    _restore_catalog(db, ctx, data, private, validate_item, result)
    audit(db, ctx, "BACKUP_RESTAURADO", result)
    db.commit()
    return result


def _restore_projects(db, ctx, data, private, clients, create_draft, result):
    tenant = ctx.integrador_id
    existing = set(db.scalars(select(Project.id).filter_by(integrador_id=tenant)))
    existing.update(db.scalars(select(AuditLog.entidade_id).filter_by(integrador_id=tenant,
                                                                      acao="BACKUP_PROJETO_RECRIADO")))
    for row, saved in zip(data["projetos"], private["entradas"], strict=True):
        client = clients.get(row["cliente"])
        if not client or saved["id"] in existing:
            result["ignorados"] += 1
            continue
        try:
            payload = ProjectCreate(client_name=client.nome, client_document=client.cpf_cnpj,
                client_phone=client.telefone, client_email=client.email, utility_company=row["distribuidora"],
                installation_address=row["endereco"], uc_number=row["uc"], connection_type=saved["connection_type"],
                consumption_history=saved["consumption_history"], tariff_brl_kwh=saved["tariff_brl_kwh"],
                module_power_wp=saved["module_power_wp"])
        except ValidationError:
            result["ignorados"] += 1
            continue
        create_draft(payload, client)
        audit(db, ctx, "BACKUP_PROJETO_RECRIADO", {}, saved["id"])
        result["projetos"] += 1


def _restore_catalog(db, ctx, data, private, validate_item, result):
    tenant = ctx.integrador_id
    keys = set(db.scalars(select(CatalogItem.chave).filter_by(tenant_id=tenant)))
    # Fichas sem linha de catálogo são apenas informativas. Nunca recriar documentos.
    n = len(private["itens"])
    result["ignorados"] += len(data["equipamentos"]) - n
    for row, saved in zip(data["equipamentos"][:n], private["itens"], strict=True):
        key = saved["chave"]
        if key in keys:
            result["ignorados"] += 1
            continue
        try:
            source = reference(db, tenant, key)
        except HTTPException as exc:
            if exc.status_code != 404:
                raise
            result["ignorados"] += 1
            continue
        try:
            entry = CatalogInput(chave=key, categoria=row["categoria"], subcategoria=row["funcao"],
                fabricante=row["fabricante"], modelo=row["modelo"], codigo_sku=row["sku"],
                unidade=row["unidade"], preco_unitario=row["preco"], especificacoes_json=saved["especificacoes"])
        except ValidationError:
            result["ignorados"] += 1
            continue
        validate_item(entry, source)
        item = store_item(db, ctx, key, source=source, data=entry)
        item.ativo, item.favorito = row["ativo"], saved["favorito"]
        result["itens"] += 1
