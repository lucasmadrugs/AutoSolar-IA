"""Apenas renderizadores revisados, registrados em código, nunca importados de um JSON."""
from typing import Callable

from .. import EQ_TABELA_1, EQUATORIAL_BT, FECOERGS_BT, NEO_TABELA_2
from . import cooperativas, cpfl, enel, energisa, energisa_trifilar, equatorial, light_edp, neoenergia, regionais

CPFL = "f73816e28d8e39b06b1b6d2d7fc306c5b7a676e17178d71754a47fd50703c21f"
NEO = "2c6a55ee6737ec1ef2b43d45a28beafa75719e7614402584e430a55b35ab218c"
LAYOUTS: dict[tuple[str, str, str, str, str], Callable] = {}
for slug in ("cpfl-paulista", "cpfl-piratininga", "cpfl-santa-cruz", "rge-sul"):
    for connection in ("Monofásico", "Bifásico", "Trifásico"):
        LAYOUTS[slug, CPFL, "complete", "A3", connection] = cpfl.render
for slug in ("neoenergia-coelba", "neoenergia-elektro", *NEO_TABELA_2):
    first = "Monofásico" if slug in NEO_TABELA_2 else "Bifásico"
    for connection in (first, "Trifásico"):
        LAYOUTS[slug, NEO, "complete", "A3", connection] = neoenergia.render

ENERGISA = "ed15ddaa396f4e469f37974ca8d689cee192d858ca9da927f1015daeb5363b38"
LAYOUTS["energisa-sul-sudeste", ENERGISA, "complete", "A1", "Monofásico"] = energisa.render
for slug in ("energisa-minas-rio", "energisa-sul-sudeste", "energisa-ms", "energisa-mt",
             "energisa-se", "energisa-ro", "energisa-ac", "energisa-to", "energisa-pb"):
    LAYOUTS[slug, ENERGISA, "multifilar", "A1", "Trifásico"] = energisa_trifilar.render
    smaller = "Monofásico" if slug in ("energisa-to", "energisa-pb") else "Bifásico"
    for connection in (smaller, "Trifásico"):
        LAYOUTS[slug, ENERGISA, "complete", "A1", connection] = energisa.render
ENEL = "aa2bbd9dba348e852d5bcfc403115358e38586bad0f5134099fc92e49cc742b9"
LIGHT = "00af6a187e5f164ad760c38127268e8ee8fd43864b9b9fed5cff1a8f5618bede"
EDP = "9bd378103cb021763857e11e1ba58add15417c5fc4332732bbbfa0e1fc2c816e"
for slug, digest, render in (
    ("enel-sp", ENEL, enel.render), ("enel-rj", ENEL, enel.render), ("enel-ce", ENEL, enel.render),
    ("light", LIGHT, light_edp.render), ("edp-sp", EDP, light_edp.render), ("edp-es", EDP, light_edp.render),
):
    for connection in ("Monofásico" if slug in ("enel-ce", "edp-es") else "Bifásico", "Trifásico"):
        LAYOUTS[slug, digest, "complete", "A3", connection] = render

EQUATORIAL = "0603693227007d4677dc810d3cdd4a6500acddc278ecbcb27dfb2fc3d3f8c26b"
for slug in EQUATORIAL_BT:
    for connection in ("Monofásico" if slug in EQ_TABELA_1 else "Bifásico", "Trifásico"):
        LAYOUTS[slug, EQUATORIAL, "complete", "A3", connection] = equatorial.render

NOVA_PALMA = "b732aec7209a63d2050ce78bf435104a6df921312bd04b304e925dddbf7f95eb"
for slug, digest, render in (
    ("elfsm", "20bd017e5098327ce1dd3281991f127ead28e0a76dff4c9c4daa23f501e2451e", regionais.elfsm),
    ("hidropan", "2b200ac0680177581e543984ef85d84b9679db63bc3967eb94edf0f8795e17c7", regionais.hidropan),
    ("dcelt", "83f4264920f3a6707a418b9cdf4b22be4684a6cac949f5850759d38cd1034877", regionais.dcelt),
    ("nova-palma-uhenpal", NOVA_PALMA, regionais.nova_palma),
):
    for connection in ("Bifásico" if slug == "elfsm" else "Monofásico", "Trifásico"):
        LAYOUTS[slug, digest, "complete", "A3", connection] = render

FECOERGS = "2f584028fa5d121e98432cf8996070977ac7781ab1439b126803de210d8def16"
CERBRANORTE = "4fe01fa29b3e20f02c37a049281e52f0d79e79dc358c4aaa8f28ebd8f227064a"
CERIM = "48c82766215cab6c3f57b02f53e65e61a72ac2e10f19203e8a626af7fc44a075"
for connection in ("Monofásico", "Trifásico"):
    for slug in FECOERGS_BT:
        LAYOUTS[slug, FECOERGS, "complete", "A3", connection] = cooperativas.otd
    LAYOUTS["cerbranorte", CERBRANORTE, "complete", "A3", connection] = cooperativas.inversor_bt
for connection in ("Bifásico", "Trifásico"):
    LAYOUTS["cerim", CERIM, "complete", "A3", connection] = cooperativas.inversor_bt
