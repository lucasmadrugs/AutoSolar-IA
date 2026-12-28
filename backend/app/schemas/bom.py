"""Metadados comuns ao formulário, à validação da API e à memória de cálculo."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator

CATEGORIES = [
    "Geração",
    "Estrutura",
    "Proteção CC/CA",
    "Cabos & Infra",
    "Aterramento/Segurança",
    "Armazenamento/Padrão",
    "Logística & Serviços",
]
ROOFS = [
    "Telhado Cerâmico / Colonial",
    "Fibrocimento · terça de madeira",
    "Fibrocimento · terça metálica",
    "Metálico trapezoidal",
    "Metálico ondulado",
    "Metálico zipado / Standing Seam",
    "Calhetão",
    "Laje plana · lastro",
    "Laje plana · triangular",
    "Solo · monoposte",
    "Solo · biposte",
    "Solo · estaca",
    "Solo · bloco de concreto",
    "Solo · tracker",
    "Carport",
    "Fachada / BIPV",
]
SERVICES = {
    "freight": "Frete dos kits",
    "freight_frame": "Frete da estrutura",
    "travel": "Deslocamento",
    "hotel": "Hospedagem",
    "scaffold": "Andaime",
    "lift": "Plataforma elevatória",
    "truck": "Munck",
    "hoist": "Içamento",
    "trench": "Valas",
    "concrete": "Concretagem",
    "shelter": "Casa de inversores",
    "art": "ART",
    "trt": "TRT",
    "rrt": "RRT",
    "design": "Projeto elétrico",
    "approval": "Homologação",
    "commissioning": "Comissionamento NBR 16274",
    "insurance": "Seguro de engenharia",
    "warranty": "Garantia estendida",
    "cleaning": "O&M / primeira limpeza",
}
STRUCTURE = {
    "report": "Laudo estrutural",
    "reinforcement": "Reforço estrutural",
    "tiles": "Troca de telhas",
    "lifeline": "Linha de vida NR-35",
    "anchor": "Ancoragem NR-35",
    "fence": "Cercamento",
    "gravel": "Brita",
    "drain": "Drenagem",
}
FIELDS = {}


def group(section, title, quick="", when=None):
    def add(key, label, default=None, options=None, low=0, high=10000, integer=False):
        if isinstance(options, str):
            options = options.split("|")
        kind = (
            "select"
            if options
            else "check"
            if isinstance(default, bool)
            else "text"
            if isinstance(default, str)
            else "number"
        )
        FIELDS[key] = {
            "section": section,
            "group": title,
            "label": label,
            "default": default,
            "kind": kind,
            "options": options,
            "low": low,
            "high": high,
            "integer": integer,
            "quick": key in quick.split(),
            "when": when,
        }

    return add


f = group(1, "Módulo selecionado", "modules gain")
f("modules", "Quantidade de módulos", low=1, high=2000, integer=True)
f("gain", "Ganho bifacial (%)", 0, high=100)
f("technology", "Tecnologia", "", "Mono PERC|TOPCon|HJT|Bifacial")
for k, label in {
    "width": "Largura (mm)",
    "length": "Comprimento (mm)",
    "weight": "Peso (kg)",
    "voc": "Voc (V)",
    "isc": "Isc (A)",
    "vmpp": "Vmp (V)",
    "imp": "Imp (A)",
    "max_fuse": "I MOD MAX FUSE (A)",
    "mod_warranty": "Garantia (anos)",
}.items():
    f(k, label, low=0.01)
f("beta_voc", "Coef. Voc (%/°C)", low=-2, high=0)
f = group(2, "Inversor principal", "units voltage")
f("units", "Quantidade de inversores", low=1, high=200, integer=True)
f("voltage", "Rede · tensão de saída (V)", None, [127, 220, 380, 440])
f("architecture", "Arquitetura", "", "String|Microinversor|Híbrido|MLPE / Otimizado")
f("mppt_count", "MPPTs por inversor", low=1, high=60, integer=True)
f("strings_per_mppt", "Entradas por MPPT", low=1, high=50, integer=True)
f("parallel", "Strings paralelas por MPPT", low=1, high=50, integer=True)
for k, label in {
    "max_isc": "Isc máx. / MPPT (A)",
    "max_input_current_a": "Imp máx. / MPPT (A)",
    "mppt_min_v": "MPPT mín. (V)",
    "mppt_max_v": "MPPT máx. (V)",
    "max_dc_voltage_v": "Limite CC (V)",
    "warranty_years": "Garantia (anos)",
}.items():
    f(k, label, low=1, integer=k.endswith("_v"))
f("ip_rating", "Grau IP", "")
f("afci_in", "AFCI integrado", False)
f("rsd_in", "Compatível FDR / RSD", False)
f("switch_in", "Seccionadora CC integrada", False)
f("dc_in", "DPS CC integrado", "Não", "Não|II|I+II")
f("ac_in", "DPS CA integrado", "Não", "Não|II|I+II")
f("required_dr", "DR mínimo do fabricante", "Consultar manual", "Consultar manual|A|B")
f("exempt", "INMETRO opcional / isento conforme documentação", False)
f = group(3, "Aplicação e montagem", "roof material orientation tilt azimuth pricing")
f("roof", "Ambiente / aplicação", ROOFS[0], ROOFS)
f("material", "Material", "Alumínio anodizado", "Alumínio anodizado|Aço galvanizado a fogo|Inox 304")
f("orientation", "Orientação", "Retrato", "Retrato|Paisagem")
f("tilt", "Inclinação (°)", 0, high=90)
f("azimuth", "Azimute (° a partir do norte)", 0, low=-180, high=360)
f("pricing", "Orçar estrutura por", "Componentes", "Componentes|Kit|Módulo|Wp")
f("rail", "Perfil", "Longo", "Longo|Mini-trilho")
f("salinity", "Corrosão / EPDM", "Normal", "Normal|C4|C5")
f("foundation", "Fundação / lastro", "")
f = group(3, "Geometria e insumos por mesa", "rows gap")
f("rows", "Fileiras", 1, low=1, high=2000, integer=True)
f("per_table", "Módulos por mesa", low=1, high=2000, integer=True)
f("gap", "Distância entre fileiras (m)", 0)
f("stock", "Comprimento do trilho (m)", 2.4, low=0.1)
f("span", "Vão máximo entre apoios (m)", 1.2, low=0.1)
f("screws", "Parafusos por apoio", 2, low=1, high=50, integer=True)
f = group(3, "Obras e segurança")
for k, label in STRUCTURE.items():
    f(k, label, False)

f = group(4, "Arranjo CC · NBR 16690", "topology fuse dc_class ucpv")
f("topology", "Topologia CC", None, "String Box CC externa|Proteção integrada|Sem string box")
f("box", "Invólucro", "Termoplástico UV IP65", "Termoplástico UV IP65|IP55|IP66|Metálico")
f("inputs", "Entradas por caixa", low=1, integer=True)
f("outputs", "Saídas por caixa", low=1, integer=True)
f("fuse", "Fusível gPV", None, "Ambos os polos|Um polo|Sem fusível")
f("fuse_a", "In gPV (A)", low=1)
f("dc_v", "Fusível e chave (V)", None, [1000, 1500])
f("switch_a", "Seccionadora sob carga (A)", low=1)
f("dc_poles", "Polos da chave", 2, [1, 2, 4])
f("dc_class", "DPS CC · Y 3P", None, "II|I+II|DPS CA")
f("ucpv", "Ucpv (V)", None, [600, 1000, 1500])
f("dc_breaker", "Disjuntor CC (A)", low=1)
f("dc_breaker_v", "Disjuntor CC (V)", 1000, [600, 1000, 1500])
f("polarized", "Polaridade CC conferida", False)
for key, label in {"dc_in_ka": "In (kA)", "dc_max": "Imax (kA)", "iimp": "Iimp (kA)", "up": "Up (kV)"}.items():
    f(key, "DPS CC · " + label, low=0.01)
f = group(4, "Proteção CA · NBR 5410", "breaker curve dr ac_class")
f("board", "Quadro CA", "Quadro dedicado", "Quadro dedicado|QGBT existente")
f("breaker_type", "Disjuntor", "DIN", "DIN|Caixa moldada")
f("breaker", "Disjuntor · In (A)", low=10, high=630, integer=True)
f("poles", "Polos", None, [1, 2, 3, 4])
f("curve", "Curva", "C", "B|C|D")
f("curve_note", "Justificativa da curva", "")
f("icu", "Icu (kA)", 6, low=3)
f("fault", "Curto presumido (kA)", low=0.1)
f("dr", "Diferencial residual", "IDR", "Sem DR|IDR|DDR")
f("dr_note", "Justificativa sem DR", "")
f("dr_type", "Tipo de DR", "A", "AC|A|B")
f("dr_ma", "Sensibilidade (mA)", 30, [30, 100, 300])
f("dr_a", "DR · In (A)", low=1)
f("ac_class", "DPS CA · classe", None, "II|I+II")
f("arrangement", "DPS CA · arranjo", None, "F+N+PE|2F+PE|3F+PE|3F+N+PE")
f("uc", "Uc (V)", None, [175, 275, 385, 440])
f("ac_in_ka", "DPS CA · In (kA)", 20, low=1)
f("ac_max", "DPS CA · Imax (kA)", 40, low=1)
f("disconnect", "Chave CA com cadeado", None, "Sim|Não")
f("relay", "Relé de interface", False)
f("ansi", "Funções do relé", "27/59/81O/81U/50/51")
f("meter", "Medidor CA secundário e TC bipartido", False)

f = group(5, "Cabos solares · NBR 16612", "dc_distance dc_section slack")
f("dc_distance", "Ida e volta por string (m)", 24, low=0.1, high=20000)
f("dc_section", "Cabo CC (mm²)", None, [4, 6, 10, 16])
f("slack", "Folga técnica CC e CA (%)", 0, high=100)
f("dc_material", "Condutor CC", "Cobre estanhado", "Cobre estanhado|TCCA")
f("dc_insulation", "Isolação CC", "Solar 1,8 kV", "Solar 1,8 kV|PVC comum")
f("colors", "Identificação CC", "Preto / vermelho", "Preto / vermelho|Identificação nas pontas")
f("dc_iz", "Iz de referência da ficha (A)", low=1)
f("dc_r", "Resistência de serviço (Ω/km)", low=0.001)
f("dc_group", "Circuitos CC agrupados", 1, low=1, high=20, integer=True)
f = group(5, "Circuitos CA · NBR 5410", "ac_distance feed_distance ac_section method")
f("ac_distance", "Inversor → QGBT (m)", 15, low=0.1)
f("feed_distance", "QGBT → padrão (m)", 0)
f("ac_section", "Cabo CA (mm²)", None, [2.5, 4, 6, 10, 16, 25, 35, 50, 70, 95, 120, 150, 185, 240])
f("method", "Método de instalação", "B1", "A1|A2|B1|B2|C|D|E|F")
f("ac_material", "Condutor CA", "Cobre", "Cobre|Alumínio")
f("ac_insulation", "Isolação CA", "PVC 70°C", "PVC 70°C|HEPR/XLPE 90°C|Multiplexado")
f("ac_iz", "Iz de referência da tabela / ficha (A)", low=1)
f("runs", "Circuitos em paralelo", 1, low=1, high=20, integer=True)
f("ac_group", "Circuitos CA agrupados", 1, low=1, high=20, integer=True)
f("soil", "Temperatura do solo (°C)", 20, low=0, high=65)
f = group(5, "Conectores e infraestrutura", "conduit")
f("plug", "Conector FV", "MC4")
f("male", "Fabricante macho", "")
f("female", "Fabricante fêmea", "")
f("y", "Conectores Y", False)
f("term", "Terminais", "Tubular", "Tubular|Ilhós|Olhal|Compressão")
f("ties", "Abraçadeiras", "Nylon UV", "Nylon UV|Inox")
f(
    "conduit",
    "Infraestrutura",
    "PVC rígido",
    "PVC flexível UV|PVC rígido|Aço galvanizado|PEAD enterrado|Perfilado perfurado|Eletrocalha com tampa",
)
f("boxes", "Caixas de passagem", 0, integer=True)
f("support_span", "Passo dos suportes (m)", 1, low=0.1)

f = group(6, "Equipotencialização e SPDA", "spda separated pe")
f("spda", "Edificação possui SPDA", False)
f("separated", "Distância de segurança respeitada", True)
f("pe", "Equipotencialização (mm²)", None, [6, 10, 16, 25, 35, 50])
f("earth", "Condutor", "Cobre nu", "Cobre nu|Cobre isolado verde/amarelo")
f("pe_length", "Percurso de aterramento (m)", low=0.1)
f("rods", "Hastes e caixas de inspeção", 1, integer=True)
f("rod", "Haste Copperweld", '2,40 m × 5/8"', ['2,40 m × 5/8"', '2,40 m × 1/2"', '2,40 m × 17,30 mm'])
f("bond", "União", "Grampo", "Grampo|Solda exotérmica")
f("bep", "Incluir BEP", True)
f("upgrade", "Adequação SPDA / mastro e captação", False)
f = group(6, "Segurança contra incêndio · NBR 17193", "site afci rsd emergency")
f("site", "Aplicação", None, "Edificação|Solo livre")
f("afci", "AFCI", None, "Integrado|Externo|Dispensado")
f("rsd", "FDR / Rapid Shutdown", None, "Não aplicável|Integrado|Otimizadores MLPE|Módulo RSD")
f("emergency", "Desligamento de emergência", None, "Sim|Não")
f("location", "Local do botão / chave", "")
f("confirmed", "FDR verificado · ≤ 120 Vcc em 30 s a 300 mm", False)
f("cbm", "Corredores e requisitos do CBM conferidos", False)
f("signage", "Placas de advertência GD", True)
f("labels", "Etiquetagem UV", True)

f = group(7, "Armazenamento e cargas críticas", "battery")
f("battery", "Incluir armazenamento", None, "Sim|Não")
f = group(7, "Baterias e backup", "kwh batteries backup", ["battery", "Sim"])
f("chemistry", "Tecnologia", "LFP / LiFePO4", "LFP / LiFePO4|Íon-lítio|Chumbo-ácido")
f("battery_v", "Tensão", "LV 48 V", "LV 48 V|HV")
f("kwh", "Capacidade por módulo (kWh)", low=0.01)
f("batteries", "Módulos de bateria", 1, low=1, high=1000, integer=True)
f("hours", "Autonomia desejada (h)", low=0.1)
f("bms", "BMS", True)
f("rack", "Rack / gabinete", True)
f("cert", "INMETRO · Port. 140/2022", "")
f("backup", "Quadro EPS", "Sem EPS", "Sem EPS|ATS|Chave manual")
f("eps", "Disjuntores EPS", 1, low=1, integer=True)
f = group(7, "Monitoramento e padrão de entrada", "logger zero entrance link")
f("logger", "Datalogger", "Nenhum", "Nenhum|Wi-Fi|Ethernet|4G/GPRS com chip")
f("zero", "Grid Zero", False)
f("smart", "Smart Meter + TCs", False)
f("station", "Estação solarimétrica", False)
f(
    "entrance",
    "Adequação do padrão",
    "Nenhuma",
    "Nenhuma|Troca de disjuntor geral|Caixa / poste / ramal|Aumento de carga|Medição indireta TC/TP|Reforma completa|Transformador isolador|Transformador elevador|Cabine MT · Grupo A",
)
f("kva", "Transformador (kVA)", low=0.1)
f("ratio", "Relação de tensão", "")
f("link", "Usar regras da concessionária", True)

f = group(8, "Premissas de geração", "pr min_temp temperature shade")
f("pr", "Performance ratio após perdas globais (%)", 78, low=65, high=88)
f("min_temp", "Temperatura mínima (°C)", 5, low=-10, high=25)
f("temperature", "Temperatura ambiente máx. (°C)", 30, low=0, high=80)
f("shade", "Sombreamento adicional (%)", 0, high=100)
f("latitude", "Latitude do local (°)", low=-90, high=90)
f("simultaneity", "Simultaneidade (%)", 30, low=5, high=85)
f = group(8, "Logística, instalação e engenharia", "freight labor art commissioning")
f("labor", "Mão de obra elétrica e mecânica", "Fechada", "Fechada|Por módulo|Por kWp|Não incluir")
for k, label in SERVICES.items():
    f(k, label, False)
f = group(8, "Formação do preço", "bdi margin taxes discount")
for k, label in {
    "bdi": "BDI",
    "margin": "Margem sobre custo",
    "taxes": "Impostos sobre venda",
    "discount": "Desconto",
}.items():
    f(k, label + " (%)", 0, high=99 if k == "taxes" else 100 if k == "discount" else 200)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


Key = Annotated[str, Field(max_length=180, pattern=r"^[a-zA-Z0-9_.:-]+$")]
Price = Annotated[
    Decimal, Field(ge=0, le=10**9, decimal_places=4, allow_inf_nan=False),
    PlainSerializer(float, return_type=float, when_used="unless-none"),
]


class LineEdit(Strict):
    preco_unitario: Price | None = None
    quantidade: float | None = Field(None, gt=0, le=1e8)
    incluir_na_proposta: bool = True
    catalogo: Key | None = None


class ExtraInverter(Strict):
    doc_id: Key
    units: int = Field(ge=1, le=200)
    modules: int = Field(ge=1, le=2000)


class Configuration(Strict):
    kit_id: Key | None = None
    module_doc_id: Key | None = None
    inverter_doc_id: Key | None = None
    values: dict[str, int | float | str | bool] = Field(default_factory=dict)
    lines: dict[Key, LineEdit] = Field(default_factory=dict, max_length=500)
    extras: list[Key] = Field(default_factory=list, max_length=100)
    inverters: list[ExtraInverter] = Field(default_factory=list, max_length=10)

    @field_validator("values")
    @classmethod
    def check_values(cls, values):
        for k, v in values.items():
            if k not in FIELDS:
                raise ValueError(f"Parâmetro desconhecido · {k}")
            field = FIELDS[k]
            kind = field["kind"]
            if kind == "check":
                valid = isinstance(v, bool)
            elif kind == "text":
                valid = isinstance(v, str) and len(v) <= 160
            elif kind == "select":
                valid = type(v) is not bool and v in field["options"]
            else:
                valid = (
                    type(v) in (int, float)
                    and field["low"] <= v <= field["high"]
                    and (not field["integer"] or int(v) == v)
                )
            if not valid:
                raise ValueError(
                    f"Verifique {field['label']} · {field['low']} a {field['high']}"
                    if kind == "number"
                    else field["label"]
                )
            if field["integer"]:
                values[k] = int(v)
        return values


class CatalogInput(Strict):
    chave: Key
    categoria: str = Field(max_length=80)
    subcategoria: str = Field(min_length=1, max_length=100)
    fabricante: str = Field("", max_length=120)
    modelo: str = Field(min_length=1, max_length=260)
    codigo_sku: str | None = Field(None, max_length=120)
    unidade: Literal["un", "m", "kit", "vb", "kg", "h", "Wp", "kWp"]
    especificacoes_json: dict[Key, Annotated[str, Field(max_length=260)] | int | float | bool | None] = Field(default_factory=dict, max_length=80)
    preco_unitario: Price | None = None
    certificacao_ref: str | None = Field(None, max_length=180)


class Preset(Strict):
    nome: str = Field(min_length=1, max_length=100)
    config: Configuration
