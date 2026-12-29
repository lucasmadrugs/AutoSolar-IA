from app.models.admin_crm import CrmCard, CrmEvent
from app.models.attachment import ProjectAttachment
from app.models.audit_log import AuditLog
from app.models.cliente import Cliente
from app.models.diagram_revision import DiagramRevision
from app.models.entitlement import (
    EntitlementConsumptionSignal,
    EntitlementLedgerEvent,
    ExtractionLedgerEvent,
    ProjectIdentitySnapshot,
)
from app.models.equipment_document import EquipmentDocument
from app.models.integrador import Integrador, Usuario
from app.models.normas import (
    Concessionaria,
    NormaConcessionariaDocumento,
    NormaConcessionariaRegra,
)
from app.models.project import Project
from app.models.project_mutation import ProjectMutationReceipt
from app.models.projeto_acompanhamento import ProjetoAcompanhamento
from app.models.proposta import Proposta
from app.models.technical_profile import TechnicalProfile

__all__ = [
    "AuditLog",
    "CrmCard",
    "CrmEvent",
    "Cliente",
    "Concessionaria",
    "DiagramRevision",
    "EntitlementConsumptionSignal",
    "EntitlementLedgerEvent",
    "EquipmentDocument",
    "ExtractionLedgerEvent",
    "Integrador",
    "NormaConcessionariaDocumento",
    "NormaConcessionariaRegra",
    "Project",
    "ProjectAttachment",
    "ProjectIdentitySnapshot",
    "ProjectMutationReceipt",
    "ProjetoAcompanhamento",
    "Proposta",
    "TechnicalProfile",
    "Usuario",
]
