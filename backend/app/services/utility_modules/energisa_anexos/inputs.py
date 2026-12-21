"""Dados do levantamento sem correspondência inequívoca na ART/dimensionamento."""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]


class Load(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    name: Text = ""
    quantity: int | None = None
    watts: float | None = None
    factor: float | None = None


class OfficialForms(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    street: Text = ""
    number: Text = ""
    district: Text = ""
    state: Text = ""
    city: Text = ""
    postal_code: Text = ""
    email: Text = ""
    phone: Text = ""
    mobile: Text = ""
    business_phone: Text = ""
    service: Text = ""
    applicant: Text = ""
    applicant_phone: Text = ""
    applicant_email: Text = ""
    loads: list[Load] = Field(default_factory=list, max_length=20)
    power_factor: float | None = None
    contracted_load_kw: float | None = None
    contracted_generation_kw: float | None = None
    conductors: int | None = None
    phase_mm2: int | None = None
    neutral_mm2: int | None = None
    earth_mm2: int | None = None
    entry_latitude: float | None = None
    entry_longitude: float | None = None
    planned_month: int | None = None
    planned_year: int | None = None
    array_area: float | None = None
    spd_rating: Text = ""
    existing_gd: bool | None = None
    exclusive_transformer: bool | None = None
    inspection: bool | None = None
    declarations: list[int] = Field(default_factory=list, max_length=24)
    modality: Text = ""
    request: Text = ""
    same_area: bool = False
    solidarity: bool = False
    signing_city: Text = ""
    signing_date: date | None = None
