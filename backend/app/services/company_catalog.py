"""O preço é da linha comercial. Dados de geração pertencem ao documento técnico."""
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError

from app.models.bom import BomKit, BomPreset, CatalogItem
from app.models.equipment_document import EquipmentDocument
from app.models.project import Project
from app.schemas.bom import CATEGORIES, CatalogInput
from app.services.audit_service import record_audit_log
from app.services.equipment_library import get_accessible_equipment_doc


def require_manager(ctx):
    if ctx.role not in ("owner", "admin"):
        raise HTTPException(403, "Somente administradores da empresa podem alterar o catálogo.")


def audit(db, ctx, action, entity, *, details=None):
    record_audit_log(db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, acao=action,
                     entidade=entity.__tablename__, entidade_id=entity.id, ip=ctx.client_ip, detalhes=details, commit=False)


def commit_items(db):
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Item já cadastrado. Atualize a lista.") from exc


def owned_item(db, ctx, item_id):
    item = db.scalar(select(CatalogItem).filter_by(tenant_id=ctx.integrador_id, id=item_id).with_for_update())
    if not item:
        raise HTTPException(404, "Item indisponível.")
    return item


def documents(db, tenant):
    return {f"{d.category}:{d.id}": d for d in db.scalars(select(EquipmentDocument).where(
        or_(EquipmentDocument.integrador_id.is_(None), EquipmentDocument.integrador_id == tenant)
    ))}


def reference(db, tenant, key):
    role, _, doc_id = key.partition(":")
    if role in ("module", "inverter"):
        doc = get_accessible_equipment_doc(db, doc_id, category=role, integrador_id=tenant)
        if not doc:
            raise HTTPException(404, "Equipamento indisponível.")
        return doc
    return db.scalar(select(CatalogItem).filter_by(tenant_id=None, chave=key))


def description(source):
    if isinstance(source, EquipmentDocument):
        return dict(categoria=CATEGORIES[0], subcategoria=source.category, unidade="un",
                    fabricante=source.brand, modelo=source.model_name)
    return {k: getattr(source, k) for k in ("categoria", "subcategoria", "unidade", "fabricante", "modelo")}


def as_item(row, source, key):
    doc = isinstance(source, EquipmentDocument)
    own = source is None or (doc and source.integrador_id is not None)
    technical = source or row
    return {
        **description(technical), "id": row.id if row else None, "chave": key,
        "proprio": own, "ativo": row.ativo if row else True,
        "favorito": row.favorito if row else False, "fornecedor": row.fornecedor if row else None,
        "observacao": row.observacao if row else None, "codigo_sku": row.codigo_sku if row else None,
        "preco_unitario": float(row.preco_unitario) if row and row.preco_unitario is not None else None,
        "especificacoes_json": technical.specs_json if doc else technical.especificacoes_json,
        "datasheet_url": technical.datasheet_url,
    }


def inventory(db, tenant):
    sources = {r.chave: r for r in db.scalars(select(CatalogItem).filter_by(tenant_id=None, ativo=True))}
    sources.update(documents(db, tenant))
    owned = {r.chave: r for r in db.scalars(select(CatalogItem).filter_by(tenant_id=tenant))}
    return [as_item(owned.get(k), sources.get(k), k) for k in sorted(sources.keys() | owned.keys())]


def store_item(db, ctx, key, *, source=None, data: CatalogInput | None = None, item=None):
    if data and data.categoria not in CATEGORIES:
        raise HTTPException(422, "Categoria inválida.")
    if item is None:
        item = CatalogItem(id=str(uuid4()), tenant_id=ctx.integrador_id, chave=key)
        db.add(item)
        audit(db, ctx, "CATALOGO_CRIAR", item)
    else:
        if data and not source and (item.categoria, item.subcategoria, item.unidade) != (
            data.categoria, data.subcategoria, data.unidade
        ):
            raise HTTPException(422, "Preserve a categoria, a função e a unidade deste item.")
        if data and not source and any(
            getattr(data, k) != getattr(item, k) for k in ("modelo", "fabricante", "especificacoes_json")
        ):
            require_editable_sheet(db, item)
        audit(db, ctx, "CATALOGO_EDITAR", item)
    if source:
        # Campos de identificação obrigatórios do esquema legado. A leitura resolve a ficha viva.
        for name, value in description(source).items():
            setattr(item, name, value)
        item.especificacoes_json = {}
        item.certificacao_ref = None
    elif data:
        if data.subcategoria in ("module", "inverter"):
            raise HTTPException(422, "Vincule o documento técnico do equipamento.")
        for name, value in data.model_dump(exclude={"chave", "preco_unitario"}).items():
            setattr(item, name, value)
    if data:
        item.codigo_sku = data.codigo_sku
        set_price(db, ctx, item, data.preco_unitario)
    return item


def set_price(db, ctx, item, value):
    if item.preco_unitario != value:
        item.preco_unitario = value
        audit(db, ctx, "CATALOGO_PRECO", item)


def used(db, tenant, key):
    def references(config):
        lines = config.get("lines", {})
        return (key in lines or key in config.get("extras", [])
                or any(line.get("catalogo") == key for line in lines.values())
                or any(key == f"{role}:{config.get(role + '_doc_id')}" for role in ("module", "inverter"))
                or any(key == "inverter:" + inv["doc_id"] for inv in config.get("inverters", [])))

    for table in (BomKit, BomPreset):
        if any(references(c) for c in db.scalars(select(table.config).filter_by(tenant_id=tenant))):
            return True
    projects = select(Project.sizing_details, Project.homologation_config).filter_by(integrador_id=tenant)
    for sizing, hom in db.execute(projects).yield_per(100):
        if any(key == f"{role}:{(hom or {}).get(role + '_doc_id')}" for role in ("module", "inverter")):
            return True
        if not sizing:
            continue
        bom = sizing.get("bom") or {}
        if any(line.get("chave") == key for line in bom.get("items", [])):
            return True
        if references(bom.get("config", {})) or any(
            key == f"{role}:{sizing.get('selected_' + role + '_doc_id')}" for role in ("module", "inverter")
        ):
            return True
    return False


def require_unlinked(db, tenant, doc):
    key = f"{doc.category}:{doc.id}"
    if db.scalar(select(CatalogItem.id).filter_by(tenant_id=tenant, chave=key)) or used(db, tenant, key):
        raise HTTPException(409, "Equipamento em uso. Arquive o item no Catálogo da Empresa.")


def require_editable_sheet(db, item, doc=None):
    if doc and doc.category == "module" and (doc.specs_json or {}).get("datasheet_sha256"):
        raise HTTPException(409, "Datasheet vinculado ao cadastro. Crie uma nova ficha para substituir o módulo.")
    if item.certificacao_ref or (doc and (doc.inmetro_url or doc.inmetro_registry or doc.inmetro_filename)):
        raise HTTPException(409, "Ficha com registro ou certificado. Cadastre uma nova ficha ou edite só o preço.")
    if used(db, item.tenant_id, item.chave):
        raise HTTPException(409, "Ficha em uso. Cadastre outra para novos projetos ou edite só o preço na tabela.")
