"""Contratos fechados do CRM da plataforma, independente do acompanhamento de projetos."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Stage = Literal[
    "prospectada",
    "reuniao_agendada",
    "apresentacao_feita",
    "beta_convidado",
    "ativou",
    "primeiro_projeto_gratis",
    "pagante",
    "perdida",
]
Loss = Literal["sem_interesse", "preco", "concorrente", "sem_retorno", "fora_escopo", "outro"]
Source = Literal["cold_call", "indicacao", "landing", "outro"]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class CardFields(Strict):
    name: Short
    owner_id: UUID
    source: Source
    contact: str = Field(default="", max_length=140)
    phone: str = Field(default="", max_length=35, pattern=r"^$|^\+?[0-9() .-]{8,34}$")
    email: str = Field(default="", max_length=254, pattern=r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$")
    city: str = Field(default="", max_length=120)
    uf: str = Field(
        default="",
        pattern=r"^$|^(AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO)$",
    )
    utilities: list[Short] = Field(default_factory=list, max_length=60)
    next_action: str = Field(default="", max_length=180)
    due_on: date | None = None

    @model_validator(mode="after")
    def paired_action(self):
        if bool(self.next_action) != bool(self.due_on):
            raise ValueError("Informe a ação e a data juntas.")
        return self


class Change(Strict):
    version: int = Field(ge=1, strict=True)


class Edit(Change):
    action: Literal["edit"]
    fields: CardFields


class Move(Change):
    action: Literal["move"]
    stage: Stage
    reason: Loss | None = None
    note: Note | None = None

    @model_validator(mode="after")
    def loss_reason(self):
        if (self.stage == "perdida") != bool(self.reason) or (self.reason == "outro" and not self.note):
            raise ValueError("Confira o motivo da perda.")
        return self


class AddNote(Change):
    action: Literal["note"]
    note: Note


class Link(Change):
    action: Literal["link"]
    company_id: UUID
    confirmed: Literal[True]

    @model_validator(mode="before")
    @classmethod
    def explicit_confirmation(cls, data):
        if not isinstance(data, dict) or data.get("confirmed") is not True:
            raise ValueError("Confirme a empresa.")
        return data


class Grant(Change):
    action: Literal["grant"]
    note: Note
    exception: bool = Field(False, strict=True)


class Archive(Change):
    action: Literal["archive"]


Mutation = Annotated[Edit | Move | AddNote | Link | Grant | Archive, Field(discriminator="action")]
