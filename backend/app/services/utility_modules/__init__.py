"""Registro de módulos normativos. Seleção apenas por chave ou sigla exata."""

from . import energisa

MODULES = (energisa,)
BY_NAME = {name: module for module in MODULES for name in module.CODES}
BY_CODE = {code: name for module in MODULES for name, code in module.CODES.items()}
BY_SLUG = {slug: module for module in MODULES for slug in module.BY_SLUG}
REVIEW_REQUIRED = (
    "revisao_distribuidora_pendente · Selecione a distribuidora atual do projeto para liberar a exportação."
)


def module_for(name):
    return BY_NAME.get(BY_CODE.get(name, name))
