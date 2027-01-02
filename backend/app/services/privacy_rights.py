"""Escopo do titular derivado apenas da sessão. Recibos e ledgers não recebem escrita."""
import io
import json
from uuid import uuid4
from zipfile import ZipFile

from fastapi import HTTPException
from sqlalchemy import delete, or_, select, text
from sqlalchemy.orm import Session

from app.models.admin_crm import CrmCard, CrmEvent
from app.models.attachment import ProjectAttachment
from app.models.audit_log import AuditLog
from app.models.beta import BetaInterest, BetaInvite
from app.models.bom import BomKit, BomPreset, CatalogItem
from app.models.cliente import Cliente
from app.models.diagram_revision import DiagramRevision
from app.models.equipment_document import EquipmentDocument
from app.models.integrador import (
    AuthSecurityEvent, Integrador, TenantUsageEvent, UsedRefreshToken, UserMfa, UserSession, Usuario,
)
from app.models.normas import NormaConcessionariaDocumento, NormaConcessionariaRegra
from app.models.project import Project
from app.models.project_review import ProjectReviewEvent
from app.models.project_mutation import ProjectMutationReceipt
from app.models.projeto_acompanhamento import ProjetoAcompanhamento
from app.models.proposta import Proposta
from app.models.technical_profile import TechnicalProfile
from app.services import email_outbox, privacy_storage
from app.services.storage_service import extract_storage_key_from_ref

REVIEW = "Vínculos compartilhados exigem revisão pelo canal de privacidade."
PERSONAL = "EXCLUIR MINHA CONTA"
COMPANY = "EXCLUIR CONTA E PROJETOS"
REMOVED = "excluido"


def scope(db: Session, user: Usuario) -> str:
    if user.platform_role:
        return "review"
    # Uma suspensão não autoriza excluir o acervo de colegas inativos.
    colleague = db.scalar(select(Usuario.id).where(
        Usuario.integrador_id == user.integrador_id, Usuario.id != user.id, Usuario.role != REMOVED,
    ).limit(1))
    if colleague:
        return "personal"
    return "company" if user.role == "admin" else "review"


def _profile_files(db, user, profile, package):
    # O perfil é editável. Uma referência por si só não comprova autoria.
    uploads = db.scalars(select(AuditLog.detalhes).where(
        AuditLog.integrador_id == user.integrador_id, AuditLog.usuario_id == user.id,
        AuditLog.acao == "UPLOAD_PROFILE_ASSET", AuditLog.entidade_id == profile.id,
    ))
    owned = {(row.get("asset_type"), row.get("storage_key")) for row in uploads}
    for kind, ref in [("logo", profile.logo_url), ("signature", profile.signature_url)]:
        if not ref or (kind == "signature" and profile.engineer_name.strip().casefold() != user.nome.strip().casefold()):
            continue
        key = extract_storage_key_from_ref(ref)
        if not key or not key.startswith(f"tenants/{user.integrador_id}/perfil/{kind}/"):
            raise HTTPException(503, "Não foi possível verificar a imagem do perfil.")
        if (kind, key) in owned:
            package.writestr(f"perfil/{kind}.png", privacy_storage.profile_image(user.integrador_id, kind, ref))


def export_data(db: Session, user: Usuario, company: Integrador) -> bytes:
    uid, cid = user.id, company.id
    accepted = db.execute(text("""
        SELECT document, version, accepted_at FROM legal_acceptances
        WHERE usuario_id=:uid AND integrador_id=:cid ORDER BY accepted_at, document
    """), {"uid": uid, "cid": cid}).mappings()
    choices = db.execute(select(AuditLog.acao, AuditLog.timestamp).where(
        AuditLog.integrador_id == cid, AuditLog.usuario_id == uid,
        AuditLog.acao.in_(["MARKETING_EMAIL_OPT_IN", "MARKETING_EMAIL_OPT_OUT"]),
    ).order_by(AuditLog.timestamp.desc())).all()
    data = {
        "conta": {"nome": user.nome, "email": user.email, "criada_em": user.created_at, "papel": user.role},
        "aceites": [dict(row) for row in accepted],
        "marketing_email": bool(choices and choices[0].acao == "MARKETING_EMAIL_OPT_IN"),
        "historico_marketing": [{"ativo": row.acao == "MARKETING_EMAIL_OPT_IN", "data": row.timestamp} for row in choices],
        "projetos": [],
        "arquivos": [],
        "escopo": "Dados pessoais e da empresa individual. Dados de clientes e conteúdo compartilhado ficam de fora.",
    }
    result = io.BytesIO()
    with ZipFile(result, "w") as package:
        if scope(db, user) == "company":
            data["empresa"] = {"nome": company.nome_empresa, "cnpj": company.cnpj, "plano": company.plano}
            profile = db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == cid))
            if profile:
                data["empresa"].update(telefone=profile.phone, endereco=profile.address)
                if profile.engineer_name and profile.engineer_name.strip().casefold() == user.nome.strip().casefold():
                    data["registro_profissional"] = {
                        "titulo": profile.professional_title, "registro": profile.registration_number, "rnp": profile.rnp,
                    }
                _profile_files(db, user, profile, package)
            projects = db.execute(select(Project.created_at, Project.system_power_kwp, Project.module_count)
                                  .where(Project.integrador_id == cid).order_by(Project.created_at))
            data["projetos"] = [{"criado_em": p.created_at, "potencia_kwp": p.system_power_kwp,
                                 "modulos": p.module_count} for p in projects]
        data["arquivos"] = package.namelist()
        package.writestr("dados.json", json.dumps(data, ensure_ascii=False, indent=2, default=str).encode())
    return result.getvalue()


def _clear_contacts(db, user, close_company):
    # O convite é associado à empresa no consumo. Contatos ainda sem empresa
    # só são elegíveis pelo índice exato do e-mail do cadastro.
    cid, lookup = user.integrador_id, user.email_hash
    belongs = BetaInvite.email_hash == lookup
    if close_company:
        belongs = or_(belongs, BetaInvite.company_id == cid)
    invites = db.scalars(select(BetaInvite).where(
        belongs, or_(BetaInvite.company_id == cid, BetaInvite.company_id.is_(None)),
    ).with_for_update()).all()
    cards = {invite.card_id for invite in invites if invite.card_id}
    interest = db.get(BetaInterest, lookup)
    if interest:
        cards.add(interest.card_id)
        db.delete(interest)
    for invite in invites:
        db.delete(invite)
    db.flush()
    if close_company:
        cards.update(db.scalars(select(CrmCard.id).where(CrmCard.company_id == cid)))
    for card_id in sorted(cards):
        card = db.get(CrmCard, card_id, with_for_update=True)
        if not card or card.company_id not in (None, cid):
            raise HTTPException(409, REVIEW)
        if card.company_id and not close_company:
            raise HTTPException(409, REVIEW)
        if (db.scalar(select(BetaInvite.id).where(BetaInvite.card_id == card_id))
                or db.scalar(select(BetaInterest.email_hash).where(BetaInterest.card_id == card_id))):
            raise HTTPException(409, REVIEW)
        # _benefit usa grant_cnpj mesmo depois de apagar o projeto.
        db.execute(delete(CrmEvent).where(CrmEvent.card_id == card_id, CrmEvent.grant_cnpj.is_(None)))
        grants = db.scalars(select(CrmEvent).where(CrmEvent.card_id == card_id)).all()
        if grants:
            for grant in grants:
                grant.data = {}
            card.archived, card.name, card.city = True, "Contato excluído", ""
            card.company_id = card.due_on = card.reason = None
            card.stage = "primeiro_projeto_gratis"
            card.data = {"uf": "", "next_action": "", "contact": "", "email": "", "phone": "", "utilities": []}
        else:
            db.delete(card)
    db.flush()


def _clear_company(db, cid):
    # Não permita que CASCADE ou SET NULL atravesse um vínculo legado incoerente.
    projects = select(Project.id).where(Project.integrador_id == cid)
    for model, tenant, project in (
        (ProjectAttachment, ProjectAttachment.integrador_id, ProjectAttachment.project_id),
        (ProjectMutationReceipt, ProjectMutationReceipt.integrador_id, ProjectMutationReceipt.project_id),
        (Proposta, Proposta.integrador_id, Proposta.project_id),
        (DiagramRevision, DiagramRevision.tenant_id, DiagramRevision.projeto_id),
        (ProjetoAcompanhamento, ProjetoAcompanhamento.tenant_id, ProjetoAcompanhamento.projeto_id),
    ):
        if db.scalar(select(model.id).where(tenant != cid, project.in_(projects)).limit(1)):
            raise HTTPException(409, REVIEW)
        db.execute(delete(model).where(tenant == cid))
    for model, key in ((TechnicalProfile, Project.technical_profile_id), (Cliente, Project.cliente_id)):
        owned = select(model.id).where(model.integrador_id == cid)
        if db.scalar(select(Project.id).where(Project.integrador_id != cid, key.in_(owned)).limit(1)):
            raise HTTPException(409, REVIEW)
    for model in (Project, Cliente, TechnicalProfile, EquipmentDocument, AuthSecurityEvent):
        db.execute(delete(model).where(model.integrador_id == cid))
    for model in (BomKit, BomPreset, CatalogItem, NormaConcessionariaRegra, NormaConcessionariaDocumento):
        db.execute(delete(model).where(model.tenant_id == cid))


def erase(db, user, company, confirmation):
    mode = scope(db, user)
    if mode == "review":
        raise HTTPException(409, REVIEW)
    close = mode == "company"
    if confirmation != (COMPANY if close else PERSONAL):
        raise HTTPException(409, "Confira o alcance da exclusão e digite a confirmação indicada.")
    uid, cid = user.id, company.id
    email_outbox.account_deleted(db, user)
    db.execute(delete(UserMfa).where(UserMfa.usuario_id == uid))
    _clear_contacts(db, user, close)
    sessions = select(UserSession.id).where(UserSession.usuario_id == uid, UserSession.integrador_id == cid)
    db.execute(delete(UsedRefreshToken).where(UsedRefreshToken.session_id.in_(sessions)))
    db.execute(delete(UserSession).where(UserSession.usuario_id == uid, UserSession.integrador_id == cid))
    for model in (AuditLog, TenantUsageEvent, ProjectReviewEvent):
        stmt = delete(model).where(model.integrador_id == cid)
        db.execute(stmt if close else stmt.where(model.usuario_id == uid))

    # A FK da 014 continua válida. Não guardamos mapa do endereço substituído.
    user.ativo = False
    user.nome = "Conta excluída"
    user.email = f"{uuid4().hex}@invalid.invalid"
    user.password_hash = ""
    user.password_changed_at = 0
    user.role = REMOVED
    user.supabase_user_id = user.reset_digest = user.reset_expiry = None
    user.suspension_scope = user.suspended_at = user.suspension_reason_public = None
    if close:
        _clear_company(db, cid)
        company.ativo = False
        company.nome_empresa, company.cnpj, company.plano = "Empresa excluída", "", REMOVED
        company.suspension_scope = company.suspended_at = company.suspension_reason_public = None
        db.flush()
        # Só após validar todas as escritas. O cofre não participa da transação SQL.
        privacy_storage.purge(cid)
