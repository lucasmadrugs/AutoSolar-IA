"""Schemas tipados para a Fonte Canônica (Titular / UC / Contatos / Coordenadas / Aterramento)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.field_provenance import FieldProvenance
from app.services.invoice_parser import StructuredAddress

ApplicantRole = Literal["titular", "integrador", "rt", "terceiro"]


class CanonicalContacts(BaseModel):
    phone: str = ""
    mobile: str = ""
    business_phone: str = ""
    email: str = ""


class CanonicalGrounding(BaseModel):
    earth_mm2: float | None = None
    rods: int | None = None
    rod_spec: str = ""
    resistance_ohm: float | None = None


class CanonicalCoordinateRef(BaseModel):
    role: Literal["entrada", "centroide"]
    latitude: float
    longitude: float
    source: str = ""
    confirmed: bool = False
    precision_m: float | None = None
    responsible: str = ""


class CanonicalApplicant(BaseModel):
    role: ApplicantRole = "titular"
    name: str = ""
    phone: str = ""
    email: str = ""


class CanonicalSourceSnapshot(BaseModel):
    """Visão única derivada do projeto, cliente, perfil técnico, localização e homologation_config."""

    client_name: str = ""
    client_document: str = ""
    uc_number: str = ""
    utility_company: str = ""
    consumer_class: str = ""
    subgroup: str = ""
    grid_voltage: str = ""
    connection_type: str = ""
    reference_month: str = ""
    installation_address: str = ""
    mailing_address: str = ""
    installation_address_structured: StructuredAddress | None = None
    mailing_address_structured: StructuredAddress | None = None
    contacts: CanonicalContacts = Field(default_factory=CanonicalContacts)
    applicant: CanonicalApplicant = Field(default_factory=CanonicalApplicant)
    modality: Literal["local", "remoto", "multiplas", "compartilhada"] = "local"
    entry_coordinate: CanonicalCoordinateRef | None = None
    generation_centroid: CanonicalCoordinateRef | None = None
    grounding: CanonicalGrounding = Field(default_factory=CanonicalGrounding)
    provenance_v1: dict[str, FieldProvenance] = Field(default_factory=dict)


class BeneficiaryFromInvoiceRequest(BaseModel):
    uc_number: str = ""
    holder_name: str = ""
    document: str = ""
    address: str = ""
    percentage: float | None = None
