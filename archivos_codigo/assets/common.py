"""assets.common — Conocimiento compartido por todos los minerales.

Categorías, zonas, reglas de eventos mineros/logísticos y credibilidad de medios.
Un asset nuevo reutiliza todo esto y solo declara lo que lo hace distinto.

Al añadir una regla, preferir `near` ("suspend*" cerca de "exports") a una frase
literal: con la frase "export ban" la v1 detectaba 8 de 123 titulares reales del
veto de la RDC, porque la prensa escribe "halts", "suspends", "bans exports"…
"""

from framework.models import MARKET, NATIONAL, SITE, TRANSIT, Category, Rule, Zone

# ---------------------------------------------------------------------------
# Categorías — impacto, familia, grupo de evento, vida media (d), ventana (d)
# ---------------------------------------------------------------------------

_CATEGORIES = [
    Category("REG-EXPORT-BAN", "Veto o suspensión de exportaciones", 1.00, NATIONAL, "EXPORTACION", 21, 45),
    Category("REG-EXPORT-LIMIT", "Cuotas o límites a la exportación", 0.75, NATIONAL, "EXPORTACION", 21, 45),
    Category("REG-NATIONAL", "Nacionalización", 0.85, NATIONAL, "NACIONALIZACION", 21, 45, 0.6, 1.0),
    Category("REG-LICENSE", "Suspensión o revocación de licencias", 0.65, NATIONAL, "LICENCIAS", 14, 30),
    Category("REG-TAX", "Impuestos o royalties mineros", 0.45, NATIONAL, "FISCAL", 21, 45, 0.5, 1.0),
    Category("GEO-COUP", "Golpe de estado", 0.85, NATIONAL, "GOLPE", 14, 30),
    Category("GEO-SANCTION", "Sanciones o embargo", 0.60, NATIONAL, "SANCIONES", 21, 45, 0.6, 1.0),
    Category("GEO-CONFLICT", "Conflicto armado", 0.75, SITE, "CONFLICTO", 10, 21),
    Category("GEO-PROTEST", "Protestas", 0.30, SITE, "PROTESTAS", 5, 14, 1.0, 0.5),
    Category("OPS-HALT", "Parada de mina o planta", 0.80, SITE, "PARADA", 10, 21, 1.0, 0.7),
    Category("OPS-FORCE-MAJEURE", "Fuerza mayor", 0.80, SITE, "PARADA", 14, 30, 1.0, 0.7),
    Category("OPS-CUT", "Recorte de producción", 0.45, SITE, "PARADA", 14, 30, 0.7, 1.0),
    Category("OPS-EXPANSION", "Nueva oferta (aprobación, ampliación o arranque)", 0.30, SITE, "OFERTA", 30, 60, 0.0, 1.0),
    Category("OPS-ACCIDENT", "Accidente minero", 0.45, SITE, "PARADA", 7, 14, 1.0, 0.4),
    Category("LAB-STRIKE", "Huelga", 0.70, SITE, "HUELGA", 7, 21, 1.0, 0.6),
    Category("LAB-STRIKE-THR", "Amenaza de huelga", 0.35, SITE, "HUELGA", 7, 21, 0.6, 1.0),
    Category("LOG-PORT", "Puerto cerrado o congestionado", 0.70, TRANSIT, "PUERTO", 7, 21, 1.0, 0.5),
    Category("LOG-RAIL", "Interrupción ferroviaria", 0.60, TRANSIT, "TRANSPORTE", 5, 14, 1.0, 0.5),
    Category("LOG-ROAD", "Carretera o frontera cortada", 0.60, TRANSIT, "TRANSPORTE", 5, 14, 1.0, 0.5),
    Category("FMA-FLOOD", "Inundación o ciclón", 0.45, SITE, "CLIMA", 5, 14, 1.0, 0.4),
    Category("FMA-POWER", "Corte de suministro eléctrico", 0.45, SITE, "ENERGIA", 7, 21),
    Category("DEM-SURGE", "Aumento de demanda o escasez", 0.35, MARKET, "DEMANDA", 21, 45, 0.5, 1.0),
    Category("DEM-SUBSTITUTE", "Sustitución tecnológica", 0.30, MARKET, "SUSTITUCION", 30, 60, 0.0, 1.0),
    Category("MKT-PRICE", "Movimiento brusco de precio", 0.38, MARKET, "PRECIO", 5, 10, 1.0, 0.5),
]
CATEGORIES = {c.code: c for c in _CATEGORIES}

# ---------------------------------------------------------------------------
# Zonas — un término tiene que ser inequívoco como palabra entera.
# "beni" y "cfm" se quitaron en 2026-06 por colisionar ("Beni Halba", caudal).
# ---------------------------------------------------------------------------

ZONES = (
    Zone("RDC", "RD Congo", (
        "congo's",
        "democratic republic of congo", "democratic republic of the congo", "drc", "dr congo",
        "d.r. congo", "congo", "congolese", "kinshasa", "tshisekedi", "arecoms", "gecamines",
        "republique democratique du congo", "rdc", "rd congo", "congolais*", "republica democratica del congo",
        "republica democratica do congo")),
    Zone("RDC-CINTURON", "Cinturón del cobre (Katanga/Lualaba)", (
        "katanga", "lualaba", "haut-katanga", "kolwezi", "likasi", "lubumbashi", "fungurume",
        "tenke", "mutanda", "kamoto", "kamoa", "kakula", "kisanfu", "kasumbalesa", "kipushi",
        "chemaf", "mutoshi", "musompo", "sakania", "copperbelt of congo", "congo's copperbelt",
        "congo's copper"), parent="RDC"),
    Zone("RDC-ESTE", "Este de la RDC (Kivu/Ituri)", (
        "north kivu", "south kivu", "nord-kivu", "sud-kivu", "kivu", "goma", "bukavu", "ituri",
        "butembo", "bunia", "walikale", "masisi", "rubaya", "uvira", "eastern congo", "east congo",
        "eastern drc", "eastern dr congo", "est de la rdc", "est du congo"), parent="RDC", separate=True),
    Zone("ZAMBIA", "Zambia", (
        "zambia", "zambian", "zambie", "copperbelt", "copper belt", "ndola", "kitwe", "chingola",
        "chililabombwe", "mufulira", "chambishi", "nchanga", "konkola", "lumwana", "kansanshi",
        "sentinel mine", "mopani", "solwezi")),
    Zone("TANZANIA", "Tanzania (corredor central)", (
        "tanzania", "tanzanian", "dar es salaam", "tazara", "central corridor", "tunduma")),
    Zone("MOZAMBIQUE", "Mozambique (corredor de Beira)", (
        "mozambique", "mozambican", "beira", "nacala", "maputo", "mocambique")),
    Zone("SUDAFRICA", "Sudáfrica (corredor sur)", (
        "south africa", "south african", "durban", "transnet", "richards bay", "beitbridge",
        "afrique du sud", "africa do sul", "sudafrica")),
    Zone("ANGOLA", "Angola (corredor de Lobito)", (
        "angola", "angolan", "lobito", "benguela railway")),
    Zone("CHINA", "China", (
        "china", "chinese", "beijing", "zhejiang", "guangdong", "jiangxi", "ganzhou", "chine",
        "chinois*", "huayou", "gem co")),
    Zone("INDONESIA", "Indonesia", (
        "indonesia", "indonesian", "sulawesi", "morowali", "weda bay", "halmahera", "obi island",
        "grasberg", "freeport indonesia", "batu hijau", "indonesie")),
    Zone("CUBA", "Cuba", ("cuba", "cuban", "cuba's", "moa", "sherritt")),
    Zone("AUSTRALIA", "Australia", (
        "australia", "australian", "queensland", "murrin murrin", "nickel west", "olympic dam",
        "australie")),
    Zone("FILIPINAS", "Filipinas", ("philippines", "philippine", "palawan", "rio tuba", "taganito")),
    Zone("EUROPA", "Europa", (
        "belgium", "finland", "norway", "umicore", "kokkola", "harjavalta", "terrafame",
        "nikkelverk", "poland", "kghm", "spain", "serbia")),
    Zone("CHILE", "Chile", (
        "chile", "chilean", "codelco", "escondida", "collahuasi", "los bronces", "el teniente",
        "chuquicamata", "los pelambres", "antofagasta", "quebrada blanca", "atacama")),
    Zone("PERU", "Perú", (
        "peru", "peruvian", "peruan*", "las bambas", "cerro verde", "antamina", "cuajone",
        "toquepala", "antapaccay", "quellaveco", "apurimac", "cusco")),
    Zone("PANAMA", "Panamá", ("panama", "panamanian", "cobre panama")),
    Zone("MEXICO", "México", ("mexico", "mexican", "sonora", "cananea", "buenavista")),
    Zone("EEUU", "Estados Unidos", (
        "arizona", "utah", "morenci", "bingham canyon", "kennecott", "resolution copper",
        "united states", "u.s.", "nevada")),
    Zone("CANADA", "Canadá", (
        "canada", "canadian", "british columbia", "b.c.", "highland valley", "quebec", "ontario",
        "voisey's bay")),
    Zone("MONGOLIA", "Mongolia", ("mongolia", "mongolian", "oyu tolgoi")),
    Zone("BRASIL", "Brasil", ("brazil", "brazilian", "brasil", "carajas", "salobo", "tucuma")),
    Zone("ASIA-CENTRAL", "Asia central y Pakistán", (
        "kazakhstan", "uzbekistan", "almalyk", "pakistan", "reko diq", "balochistan")),
)

# "Republic of Congo" / Brazzaville es otro país y no tiene cobalto ni cobre relevantes.
# La nacionalidad de la empresa tampoco es la zona: "Canadian company suspends
# Pakistan mine" ocurre en Pakistán.
ZONE_EXCLUSIONS = ("african union", "european union", "union africaine", "union europeenne",
                   "congo-brazzaville", "congo brazzaville", "panama canal") + tuple(
    f"{who} {what}"
    for who in ("canadian", "chinese", "australian", "south african", "u.s.", "indonesian", "chinois")
    for what in ("company", "companies", "firm", "firms", "miner", "miners", "giant", "operator*",
                 "mining company", "mining companies", "mining giant", "mining firm*", "producer*",
                 "group", "investor*"))

# ---------------------------------------------------------------------------
# Vocabulario para las reglas `near`
# ---------------------------------------------------------------------------

_BAN = ("ban", "bans", "banned", "banning", "bar", "bars", "barred", "halt", "halts", "halted",
        "halting", "suspend*", "suspension", "freez*", "froze", "frozen", "stop", "stops", "stopped",
        "stopping", "block", "blocks", "blocked", "embargo*", "prohibit*", "moratorium", "moratoire", "moratoria", "pause",
        "paused", "pauses", "pulls the plug", "slams door", "shuts off", "outlaw*",
        # FR / ES / PT
        "interdit", "interdiction", "bloque*", "gel", "gele*", "arrete*", "arret", "ferme", "embargos",
        "prohibe*", "prohibicion", "veto", "veta", "congela*", "paraliza*", "suspens*",
        "proibe", "proibicao", "bloqueio")
_LIMIT = ("quota*", "curb*", "restrict*", "limit", "limits", "limited", "control*", "cap", "caps",
          "cuota*", "restriccion*", "cota", "cotas", "restricao", "plafonn*")
_EXPORTS = ("export", "exports", "exporting", "exportation", "exportations", "shipment", "shipments",
            "exporters", "exportateurs", "exportadores",
            "exportacion", "exportaciones", "exportacao", "exportacoes", "commercialisation")
_EXPORTS_PLURAL = ("exports", "shipments", "exporting", "exportations", "exportaciones", "exportacoes")
_RESUME = ("resum*", "restart*", "reopen*", "allow*", "authori*", "reanud*", "reprend*", "reprise",
           "retom*", "autoris*", "autoriz*")
_HALT = ("halt", "halts", "halted", "halting", "suspend*", "suspension", "shut", "shuts", "shutdown",
         "shutter*", "idle", "idled", "idles", "idling", "close", "closes", "closed", "closure*", "paus*", "force majeure", "stoppage",
         "production stopped", "arret", "arrete*", "ferme", "fermee", "fermees", "ferment", "fermeture", "paraliz*", "cierre",
         "cierra", "detien*", "paralis*", "encerr*")
_MINE = ("mine", "mines", "mining", "smelter", "smelters", "smelting", "refinery", "refineries",
         "refining", "plant", "plants", "operations", "output", "production", "processing", "concentrator",
         "miniere*", "raffinerie", "usine", "mina", "minas", "minera", "mineria", "refineria",
         "fundicion", "produccion", "producao", "operaciones", "operacoes",
         # Minas y complejos que la prensa nombra sin decir "mina".
         "los bronces", "escondida", "collahuasi", "el teniente", "chuquicamata", "las bambas",
         "cerro verde", "antamina", "quellaveco", "grasberg", "cobre panama", "oyu tolgoi", "reko diq",
         "highland valley", "highland valley copper", "tenke fungurume", "kisanfu", "kamoto",
         "mutanda", "kamoa-kakula", "kamoa", "kakula")
_WORKERS = ("worker*", "miner", "miners", "union", "unions", "labor", "labour", "employee*", "staff",
            "stevedore*", "docker*", "dockworker*", "trucker*", "travailleurs", "mineurs", "syndicat*",
            "trabajadores", "mineros", "sindicato*", "trabalhadores", "mineiros")
_ARMED = ("militia*", "rebel", "rebels", "gunmen", "militant*", "insurgen*", "armed group*",
          "armed men", "m23", "adf", "mai-mai", "soldier*", "troops", "intruder*", "army-backed", "military-backed", "jihadist*",
          "milice*", "rebelles", "milicia*", "rebeldes", "hommes armes")
_ATTACK = ("return", "returns", "attack*", "seiz*", "captur*", "occup*", "kill*", "clash*", "raid*", "storm*",
           "advance*", "fighting", "attaque*", "affrontement*", "ataque*", "ataca*", "combate*")
_PORT = ("durban", "beira", "dar es salaam", "lobito", "nacala", "richards bay", "walvis bay",
         "port", "ports", "harbour", "harbor", "container terminal*", "terminal", "terminals",
         "puerto", "porto", "bandari")
_ROUTE = ("bridge", "road", "roads", "highway", "route", "border", "border post", "crossing", "pont",
          "frontiere", "frontera", "carretera", "fronteira", "kasumbalesa", "corridor")
_CUT = ("clos*", "blockade*", "blocked", "collaps*", "cut off", "wash* away", "washed out", "shut",
        "shuts", "sever*", "stranded", "fermee", "fermeture", "cerrad*", "bloque*", "fechada",
        "effondr*", "truckers strike")
_ACCIDENT = ("collaps*", "landslide*", "explosion*", "cave-in", "cave in", "accident*", "mudslide*",
             "mudflow", "rockburst", "tragedy", "disaster", "effondrement", "eboulement", "drame",
             "colapso", "derrumbe", "accidente*", "tragedia", "alud", "sismo", "desabamento",
             "acidente")
_DEATHS = ("dead", "death", "deaths", "dies", "die", "killed", "kills", "fatal", "fatalit*", "trapped",
           "morts", "muere", "mueren", "muerte", "muertos", "fallec*", "atrapad*", "mortos")
_MINE_SITE = ("mine", "mines", "miner", "miners", "mining", "site minier", "sites miniers", "miniere*",
              "mineurs", "mina", "minas", "minera", "mineros", "yacimiento", "smelter", "refinery",
              "planta", "grasberg", "el teniente", "escondida", "kamoa-kakula", "codelco", "gecamines")
_ALL_MINE = ("mina", "minas", "minera", "minero*", "cobre", "codelco", "sindicato*", "trabajadores",
             "empleados", "supervisores", "mineurs", "mine", "miniere*", "gecamines")
_STRIKE_AT_MINE = ("strike", "walkout", "stoppage", "huelga", "greve", "labor dispute", "labour dispute")
_WATER = ("flood*", "flash flood*", "cyclone", "inondation*", "inundacion*", "inundac*", "ciclone",
          "ciclon", "heavy rain*", "landslide*", "mudslide*")

# ---------------------------------------------------------------------------
# Reglas comunes
# ---------------------------------------------------------------------------

RULES = (
    # --- Exportación ---
    Rule("REG-EXPORT-BAN", 1.0, needs_anchor=True, near=(_BAN, _EXPORTS, 6)),
    Rule("REG-EXPORT-LIMIT", 1.0, needs_anchor=True, near=(_LIMIT, _EXPORTS, 5)),
    Rule("REG-EXPORT-LIMIT", 0.8, needs_anchor=True, terms=(
        "export condition*", "export rule*", "export permit*", "export licen*", "conditions d'exportation")),
    Rule("REG-EXPORT-BAN", 0.9, needs_anchor=True, direction=-1, near=(_RESUME, _EXPORTS_PLURAL, 3),
         not_followed_by=("ban", "bans", "curb*", "suspension", "freeze", "embargo")),
    # --- Regulación ---
    Rule("REG-LICENSE", 1.0, near=(
        ("suspend*", "revok*", "cancel*", "withdraw*", "strip*", "suspendue*", "revoc*"),
        ("mining licen*", "mine permit*", "mining permit*", "mining right*", "licence miniere", "permis minier*",
         "licencia minera", "concesion minera", "licenca mineira"), 5)),
    Rule("REG-LICENSE", 0.9, needs_anchor=True, near=(
        ("pull", "pulls", "pulled", "revok*", "suspend*", "cancel*", "reject*", "annul*", "anula*"),
        ("permit", "permits", "licence", "licences", "license", "licenses", "concession*", "permis",
         "permiso*", "concesion*"), 3)),
    Rule("REG-LICENSE", 0.8, terms=("artisanal mining ban", "asm suspension",
                                    "suspension exploitation artisanale",
                                    "interdiction exploitation artisanale",
                                    "mineria artesanal prohibida")),
    Rule("REG-TAX", 0.9, needs_anchor=True, terms=(
        "windfall tax", "super profits tax", "super-profits", "redevance miniere", "impuesto minero",
        "royalty minerario", "mining royalty increase")),
    Rule("REG-TAX", 0.8, needs_anchor=True, near=(
        ("rais*", "hik*", "increas*", "new", "higher"), ("mining royalt*", "mining tax*", "royalt*"), 4)),
    Rule("REG-NATIONAL", 1.0, needs_anchor=True, terms=(
        "nationaliz*", "nationalis*", "nacionaliz*", "expropriat*", "expropia*",
        "state takeover of mine*")),
    # --- Geopolítica ---
    Rule("GEO-COUP", 1.0, terms=(
        "military takeover", "government overthrown", "coup d'etat", "military coup", "coup attempt",
        "prise de pouvoir militaire", "golpe de estado", "golpe militar", "coup plot")),
    Rule("GEO-SANCTION", 0.9, needs_strong=True, terms=(
        "sanctions", "trade embargo", "asset freeze", "sanctions commerciales", "embargo comercial",
        "sancoes comerciais")),
    Rule("GEO-CONFLICT", 1.0, near=(_ARMED, _ATTACK, 6)),
    Rule("GEO-CONFLICT", 1.0, near=(("attack*", "seiz*", "occup*", "attaque*", "ataque*"),
                                    ("mine", "mines", "mining", "mina", "minas"), 4)),
    Rule("GEO-CONFLICT", 0.9, terms=("armed conflict", "conflit arme", "conflicto armado",
                                     "conflito armado", "security incident mine")),
    Rule("GEO-CONFLICT", 0.8, needs_anchor=True, near=(
        ("military", "soldier*", "army", "troops", "paramilitary", "security forces", "militaire*",
         "armee", "militares", "ejercito"),
        ("deploy*", "guard", "militari*", "deploie*", "proteger", "despliegue", "destac*"), 4)),
    Rule("GEO-CONFLICT", 0.8, terms=("militarization of mines", "militarisation of mines",
                                     "militarisation mines", "militarizacion minas",
                                     "militarizacao minas", "military to guard mines")),
    Rule("GEO-PROTEST", 0.9, needs_anchor=True, terms=(
        "protests", "civil unrest", "manifestations", "troubles civils", "protestos", "protestas",
        "riots")),
    # --- Operaciones ---
    Rule("OPS-HALT", 1.0, needs_anchor=True, near=(_HALT, _MINE, 7),
         not_containing=("strike", "huelga", "greve")),   # "suspends strike at mine"
    Rule("OPS-HALT", 0.9, needs_anchor=True, near=(
        ("suspend", "suspends", "suspended", "shuts", "suspendido", "suspende"),
        ("miner", "mining company", "producer", "subsidiary", "minera", "filiale"), 4)),
    Rule("OPS-HALT", 0.8, near=(("seal", "seals", "sealed", "scelle*"),
                                ("offices", "mine", "mines", "site", "sites"), 3),
         not_followed_by=("deal", "deals", "agreement")),
    Rule("OPS-FORCE-MAJEURE", 1.0, needs_anchor=True, terms=("force majeure", "fuerza mayor")),
    Rule("OPS-CUT", 1.0, needs_anchor=True, near=(
        ("cut", "cuts", "cutting", "lower*", "reduc*", "slash*", "trim*", "recort*", "scal* back",
         "curtail*"),
        ("output", "production", "guidance", "produccion", "operations", "mining", "quota*"), 4)),
    # Producir menos sin haberlo decidido. En inglés la distancia es corta a propósito:
    # "copper falls as China production rises" no es una caída de producción.
    Rule("OPS-CUT", 0.9, needs_anchor=True, near=(
        ("output", "production", "mine supply"),
        ("fall", "falls", "fell", "drop", "drops", "dropped", "declin*", "slump*", "plung*", "dip", "dips"), 1)),
    Rule("OPS-CUT", 0.9, needs_anchor=True, near=(
        ("miss", "misses", "missed"), ("output", "production", "guidance"), 3)),
    Rule("OPS-CUT", 0.9, needs_anchor=True, near=(
        ("produccion", "oferta minera", "production miniere", "producao"),
        ("cae", "caen", "cayo", "caida", "retroced*", "desplom*", "baisse", "recule", "cai", "queda"), 5)),
    Rule("REG-LICENSE", 0.6, needs_anchor=True, near=(("moratorium", "moratoire", "moratoria"), _MINE, 3)),
    # --- Nueva oferta: contexto, no alerta ---
    Rule("OPS-EXPANSION", 1.0, needs_anchor=True, direction=-1, near=(
        ("approv*", "greenlight*", "green light", "clears way", "expand*", "expansion", "begin*", "start*",
         "opens", "inaugurat*", "aprueba*", "ampli*", "expansion", "inaugur*", "arranca*", "agrandi*"),
        ("mine", "mines", "mining", "smelter", "refinery", "copper project", "cobalt project", "mina",
         "minera", "fundicion", "refineria", "raffinerie"), 4),
         not_followed_by=("strike", "suspension", "halt")),
    Rule("OPS-EXPANSION", 0.9, needs_anchor=True, direction=-1, near=(
        ("output", "production"), ("rise", "rises", "rose", "climb*", "grow", "grows", "grew", "record"), 1)),
    Rule("OPS-EXPANSION", 0.9, needs_anchor=True, direction=-1, near=(
        ("produccion", "production miniere"), ("crece", "crecio", "sube", "aumenta", "aumento", "augmente"), 6)),
    Rule("DEM-SURGE", 0.9, needs_strong=True, terms=(
        "supply shock", "supply crunch", "supply squeeze", "supply deficit", "tightening supply",
        "tight supply", "supply shortage*")),
    Rule("OPS-HALT", 0.9, needs_anchor=True, direction=-1, near=(
        _RESUME + ("back online", "restored"),
        ("mine", "mines", "operations", "production", "output", "plant", "smelter", "refinery",
         "mina", "operaciones", "produccion"), 4)),
    Rule("OPS-ACCIDENT", 1.0, near=(_ACCIDENT, _MINE_SITE, 6)),
    Rule("OPS-ACCIDENT", 0.8, needs_anchor=True, near=(_DEATHS, _MINE_SITE, 7)),
    Rule("OPS-ACCIDENT", 1.0, near=(("dam", "dams", "dyke", "tailings", "digue", "presa", "relaves"),
                                    ("fail*", "collaps*", "burst*", "breach*", "spill*", "rupture*",
                                     "leak*", "colaps*", "rompe"), 3)),
    # --- Laboral ---
    Rule("LAB-STRIKE", 1.0, near=(
        ("strike", "strikes", "striking", "walkout", "walk out", "work stoppage", "stoppage", "greve",
         "huelga", "greve geral", "mgomo", "paro laboral", "paralisacao"), _WORKERS, 5),
         not_followed_by=("deal", "agreement")),
    # "strikes" en plural se deja fuera: suele ser un ataque aéreo.
    Rule("LAB-STRIKE", 1.0, needs_anchor=True, near=(_STRIKE_AT_MINE, _MINE, 5)),
    Rule("LAB-STRIKE", 1.0, needs_anchor=True, near=(
        ("huelga", "huelgas", "greve", "greves", "paro"), _ALL_MINE + ("escondida", "centinela"), 8)),
    Rule("LAB-STRIKE-THR", 1.0, needs_anchor=True, near=(
        ("strike", "industrial action", "walkout"),
        ("reject*", "vote*", "ballot*", "paving way", "looms", "looming", "avert*", "avoid*",
         "threat*", "dispute"), 5)),
    Rule("LAB-STRIKE", 1.0, terms=(
        "mining strike", "mine strike", "on strike", "strike action", "general strike", "greve miniere",
        "huelga minera", "greve mineira", "mgomo wa wachimbaji", "mgodi kufungwa")),
    Rule("LAB-STRIKE-THR", 1.0, needs_anchor=True, terms=(
        "labor dispute", "labour dispute", "strike threat", "strike notice", "strike ballot", "workers threaten", "menace de greve",
        "preavis de greve", "ameaca de greve", "amenaza de huelga")),
    Rule("LAB-STRIKE", 0.9, needs_anchor=True, direction=-1, terms=(
        "strike ended", "strike called off", "workers return to work", "ends strike", "strike ends",
        "greve terminee", "huelga terminada", "greve encerrada", "agreement reached with union")),
    # --- Logística ---
    Rule("LOG-PORT", 1.0, near=(_PORT, ("strike*", "clos*", "shut*", "halt*", "blockad*", "paralys*",
                                        "greve", "huelga", "cierre", "fermeture", "kufungwa",
                                        "cyber*"), 4)),
    Rule("LOG-PORT", 0.7, near=(_PORT, ("congest*", "backlog*", "gridlock", "queue*", "delays",
                                        "crisis", "bottleneck*"), 3)),
    Rule("LOG-PORT", 0.7, direction=-1, near=(_PORT, ("reopen*", "back to normal", "fully operational",
                                                      "restor*", "resum*"), 5)),
    Rule("LOG-RAIL", 1.0, near=(
        ("rail", "railway", "freight rail", "train", "chemin de fer", "ferroviair*", "ferroviari*"),
        ("disrupt*", "shutdown", "suspen*", "sabotage", "derail*", "cable theft", "halt*", "strike*",
         "perturbation", "interrup*", "sabotaje", "sabotagem"), 4)),
    Rule("LOG-ROAD", 1.0, near=(_ROUTE, _CUT, 5)),
    Rule("LOG-ROAD", 0.6, near=(("border", "kasumbalesa", "frontiere", "frontera"),
                                ("congest*", "queue*", "delays", "backlog*"), 4)),
    # --- Clima y energía ---
    Rule("FMA-FLOOD", 0.9, needs_anchor=True, terms=_WATER),
    Rule("FMA-FLOOD", 1.0, near=(_WATER, ("mine", "mines", "mining", "mina", "minas"), 5)),
    Rule("FMA-POWER", 0.9, needs_anchor=True, terms=(
        "power outage*", "power cut*", "load shedding", "hydroelectric shortage", "power shortage*",
        "power rationing", "delestage", "coupure d'electricite", "corte electrico", "blackout*")),
)

# ---------------------------------------------------------------------------
# Credibilidad de medios. Clave = nombre canónico (framework.sources.canonical).
# Un medio desconocido vale AssetConfig.default_credibility (0,55).
# ---------------------------------------------------------------------------

CREDIBILITY = {
    # Agencias y prensa económica de referencia
    "reuters": 1.00, "bloomberg": 1.00, "ap_news": 1.00, "associated_press": 1.00, "afp": 1.00,
    "financial_times": 1.00, "ft": 1.00, "wall_street_journal": 0.95, "wsj": 0.95, "economist": 0.95,
    "bbc": 0.90, "bbc_news": 0.90, "bbc_africa": 0.90, "guardian": 0.85, "le_monde": 0.90,
    "les_echos": 0.90, "cnbc": 0.85, "cnbc_commodities": 0.85, "france_24": 0.85, "dw": 0.85,
    "al_jazeera": 0.85, "nikkei_asia": 0.90, "south_china_morning_post": 0.80,
    # Especializados en minería y metales
    "fastmarkets": 0.95, "s_p_global": 0.95, "argus_media": 0.95, "benchmark_source": 0.90,
    "mining": 0.90, "mining_weekly": 0.90, "northern_miner": 0.85, "mining_technology": 0.85,
    "miningmx": 0.85, "australian_mining": 0.80, "international_mining": 0.80,
    "mining_and_business": 0.75, "copper_worldwide": 0.75, "rumbo_minero": 0.75,
    "mineria_chilena": 0.80, "deskeco": 0.70, "cobalt_institute": 0.90, "bnamericas": 0.85, "metal_tech_news": 0.75, "resource_world": 0.70,
    "investing_news_network": 0.65, "shanghai_metals_market": 0.80,
    # África
    "rfi": 0.85, "rfi_afrique": 0.85, "rfi_english": 0.85, "allafrica": 0.75, "jeune_afrique": 0.85,
    "agence_ecofin": 0.85, "africanews": 0.75, "business_insider_africa": 0.70, "actualite": 0.75,
    "acp_agence_congolaise_de_presse": 0.75, "radio_okapi": 0.85, "eastafrican": 0.80,
    "club_of_mozambique": 0.75, "lusaka_times": 0.70, "moneyweb": 0.80, "daily_maverick": 0.85,
    "business_day": 0.85, "zambia_monitor": 0.65, "news_diggers": 0.70,
    # Asia y otros
    "antara": 0.80, "mongabay": 0.80, "conversation": 0.80, "reliefweb": 0.85, "gdacs": 0.90,
    "splash247": 0.80, "loadstar": 0.85, "freight_news": 0.75, "yahoo_finance": 0.70,
    "oilprice": 0.65, "investing": 0.60, "seeking_alpha": 0.50, "crux_investor": 0.50,
    # Agregadores y webs poco fiables
    "biztoc": 0.40, "slashdot": 0.45, "msn": 0.50, "facebook": 0.10, "youtube": 0.20,
    "naturalnews": 0.10, "zerohedge": 0.30, "discoveryalert": 0.40, "ad_hoc_news": 0.40,
}
