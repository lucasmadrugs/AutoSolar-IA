"""Conferência da entrada em BT para as pranchas com um inversor string."""
from dataclasses import dataclass

from app.services.solar_engine import inverter_phase_current
from engine.unifilar import EQ_TABELA_1, EQUATORIAL_BT, NEO_TABELA_2, REGIONAIS_BT, REGIONAIS_FN

PHASES = {
    "Monofásico": ("L1", "L2", "L3"),
    "Bifásico": ("L1-L2", "L1-L3", "L2-L3"),
    "Trifásico": ("L1-L2-L3",),
}
POLES = {"Monofásico": 1, "Bifásico": 2, "Trifásico": 3}
ORDER_REVIEW = "Confirmar ordem do DJ geral com a distribuidora (031 §7.8.3 e 030 §6.12.1.1)."


@dataclass(frozen=True)
class EntryReview:
    phases: str
    grid: str
    general: str
    comparison: str
    breaker_spec: str
    warnings: tuple[str, ...]
    errors: tuple[str, ...]
    entrance_spd: str = ""
    installed: str = ""


def review_entry(project, slug: str, config: dict) -> EntryReview:
    """Não converter o disjuntor estimado do dossiê em dado levantado na UC."""
    s = project.sizing_details
    mode = project.connection_type
    poles = POLES[mode]
    phases = config.get("inverter_phases")
    warnings, errors = [], []
    if phases not in PHASES[mode]:
        if phases:
            errors.append("Fases declaradas incompatíveis com a ligação.")
        else:
            warnings.append("Identificar as fases reais do inversor.")
        phases = "FASES PENDENTES"
    elif poles == 1:
        phases += "-N"
    grid = config.get("grid_voltage")
    voltage = s["nominal_voltage_v"]
    if grid not in ("127/220", "220/380"):
        grid = "TENSÃO DA REDE PENDENTE"
        warnings.append("Confirmar a tensão da UC com a distribuidora.")
    else:
        line_neutral, line_line = map(int, grid.split("/"))
        expected = line_neutral if poles == 1 else line_line
        if voltage != expected or (slug in NEO_TABELA_2 and line_line != 380):
            errors.append("Tensão incompatível com a ligação ou com o inversor. Redimensionar.")
        grid += " V"
    if slug == "rge-sul" and grid == "127/220 V":
        warnings.append("Confirmar a rede de exceção 127/220 V com a RGE (GED 13 §6.3).")
    rating = config.get("entrance_breaker_a")
    general = f"Termomagnético {poles}P"
    current = inverter_phase_current(project.inverter_power_kw, voltage, poles == 3)
    if not rating:
        general += " / corrente pendente"
        comparison = f"I por fase {current:.2f} A / DJ geral pendente"
        warnings.append("Confirmar a corrente do disjuntor geral na UC.")
    else:
        general += f" / {rating} A"
        over = current > rating
        comparison = f"I por fase {current:.2f} A {'>' if over else '≤'} {rating} A do DJ geral"
        if over:
            comparison += "   /   EXCEDE"
            errors.append("Corrente por fase acima do disjuntor geral. Rever a potência disponível.")
        if rating > 100 and slug.startswith(("cpfl-", "rge-")):
            errors.append("Rever seccionamento e medição do padrão conforme GED 13 §6.12.3.")
    spec = s["breaker_specification"]
    if slug in EQUATORIAL_BT:
        if config.get("grid_voltage") and grid != ("220/380 V" if slug in EQ_TABELA_1 else "127/220 V"):
            errors.append("Rede fora da ficha BT. Conferir a NT.00001, pp. 19–20.")
        if slug == "ceee-equatorial":
            warnings.append("Confirmar município e tensão na tabela 8, pp. 39–40 da NT.00001 antes de aplicar 127/220 V.")
        warnings.extend((
            "Conferir carga instalada e fator de potência para definir a potência disponibilizada (p. 45).",
            "Dimensionar D2, D3, D5, cargas, fusíveis, DPS do quadro e aterramento. Validar funções do inversor.",
        ))
    if slug in ("enel-sp", "enel-rj", "enel-ce", "edp-sp", "edp-es", "light"):
        high = slug in ("enel-ce", "edp-es")
        if config.get("grid_voltage") and grid != ("220/380 V" if high else "127/220 V"):
            errors.append("Rede fora do cenário de baixa tensão conferido para esta distribuidora.")
        warnings.append("Verificar padrão de entrada, demanda, potência disponível e ligação da UC com o RT.")
        if slug.startswith("edp-") and not project.installation_address:
            warnings.append("Informar rua e número nas placas de advertência da EDP.")
    if slug.startswith("neoenergia-"):
        warnings.append(ORDER_REVIEW)
        if slug == "neoenergia-elektro":
            if config.get("grid_voltage") and grid != "127/220 V":
                errors.append("Fora do estudo Elektro em 220/127 V. Conferir a nota 18 e a tabela 4.")
            warnings.append("Conferir carga e demanda. Não aplicar a categorias rurais nem à exceção de tensão.")
        if slug in NEO_TABELA_2 and poles == 1:
            warnings.append("Confirmar cabo concêntrico e caixa polifásica (DIS-NOR-030, pp. 33 e 60).")
        if slug == "neoenergia-brasilia":
            warnings.append("Verificar DIS-ETE-145 e a vigência do parecer NDB-PTC-001 para a caixa.")
    spd = installed = ""
    if slug.startswith("energisa-"):
        from app.services.solar_engine import energisa_entrance_spd
        # As provas só abrangem os dois cenários de rede previstos na ficha.
        high = slug in ("energisa-to", "energisa-pb")
        if config.get("grid_voltage") and grid != ("220/380 V" if high else "127/220 V"):
            errors.append("Rede fora do cenário desta ficha. Verificar a tensão local na NDU-001.")
        limit = 15.4 if poles == 1 else 17.7 if poles == 2 else 75
        if slug in ("energisa-ac", "energisa-ro"):
            # A tabela 3 confirma a rede, mas a 5 só informa limites para 120 e 240 V.
            warnings.insert(0, "Confirmar GD em 220/127 V com a distribuidora (NDU-013, tabelas 3 e 5).")
        elif project.inverter_power_kw > limit:
            errors.append("Potência acima do limite da ligação na NDU-013, p. 45.")
        if rating and rating > 100:
            warnings.append("Confirmar tipo de medição e categoria de entrada pela NDU-001.")
        warnings.append("Confirmar tensão local, carga, proteção do QGBT, DSV e DPS da entrada com o RT.")
        demo = project.status == "modelo"
        spd = energisa_entrance_spd("urbano_sem_pda" if demo else config.get("entrance_environment"))
        state = False if demo else config.get("generation_installed")
        installed = "Pendente" if state is None else "Sim" if state else "Não"
        if state is None:
            warnings.append("Informar se a microgeração já está instalada (NDU-013, p. 40).")
    if slug in REGIONAIS_BT:
        warnings.append("Estudo em edição arquivada. Confirmar vigência, medição e seccionamento com a distribuidora.")
    if slug in (*REGIONAIS_FN, *EQ_TABELA_1, *NEO_TABELA_2, "energisa-to", "energisa-pb", "enel-ce", "edp-es") and poles == 1:
        # A DIS-NOR-030 §6.12.5 define o DJ geral. A escolha do FV depende do RT.
        confirmed = config.get("mono_fv_single_pole") and phases.endswith("-N") and grid == "220/380 V"
        if not confirmed:
            warnings.append("Definir os polos do disjuntor FV com o RT.")
        spec = spec.replace("Monopolar/Bipolar (1P/2P)", "Unipolar (1P)" if confirmed else "polos pendentes do RT")
    return EntryReview(phases, grid, general, comparison, spec, tuple(warnings), tuple(errors), spd, installed)
