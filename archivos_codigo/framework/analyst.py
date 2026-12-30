"""framework.analyst — De una alerta a una tesis auditable (Fase 3 de la hoja de ruta).

Siempre produce el mismo JSON, lo escriba el motor de reglas o el LLM. El de reglas no
"razona": ordena lo que el sistema ya sabe, y permite que el resto del circuito funcione
y se mida sin depender de una clave.
"""

import json
from typing import Dict, Optional

from framework.events import EventBook, confidence
from framework.models import AssetConfig
from framework.store import Store, iso, now, parse

_KIND = {"GEO": "geopolitical", "REG": "regulatory", "FMA": "weather", "DEM": "demand_surge",
         "MKT": "demand_surge", "LOG": "supply_disruption", "LAB": "supply_disruption",
         "OPS": "supply_disruption"}

_TEXT = {"type": "string"}
_PROB = {"type": "number", "minimum": 0, "maximum": 1}


def _object(**properties) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties)}


def _list(item) -> dict:
    return {"type": "array", "items": item}


SCHEMA = _object(
    evento_detectado=_TEXT,
    categoria_evento={"type": "string", "enum": ["supply_disruption", "demand_surge", "regulatory",
                                                 "geopolitical", "weather"]},
    asset_principal=_TEXT,
    horizonte_estimado={"type": "string", "enum": ["dias", "semanas", "meses"]},
    probabilidad_materializacion=_PROB,
    factores_alcistas=_list(_object(factor=_TEXT, peso=_PROB)),
    factores_bajistas=_list(_object(factor=_TEXT, peso=_PROB)),
    escenarios=_list(_object(nombre={"type": "string", "enum": ["base", "alcista", "bajista"]},
                             probabilidad=_PROB, implicacion=_TEXT)),
    activos_afectados=_list(_object(ticker=_TEXT, direccion={"type": "string",
                                                             "enum": ["alcista", "bajista"]},
                                    conviccion=_PROB, razon=_TEXT)),
    riesgos_clave=_list(_TEXT),
    necesita_seguimiento={"type": "boolean"},
    que_invalidaria_esta_lectura=_TEXT)


def validate(value, schema: dict = SCHEMA, path: str = "raiz") -> None:
    """Comprueba la forma del JSON. Lanza ValueError con el campo que falla."""
    kinds = {"object": dict, "array": list, "string": str, "number": (int, float), "boolean": bool}
    kind = schema["type"]
    if not isinstance(value, kinds[kind]) or (kind == "number" and isinstance(value, bool)):
        raise ValueError(f"{path}: se esperaba {kind}")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(f"{path}: valor no permitido {value!r}")
    if kind == "number" and not schema.get("minimum", value) <= value <= schema.get("maximum", value):
        raise ValueError(f"{path}: fuera de rango")
    for key in schema.get("required", ()):
        if key not in value:
            raise ValueError(f"{path}.{key}: falta")
        validate(value[key], schema["properties"][key], f"{path}.{key}")
    if kind == "array":
        for i, item in enumerate(value):
            validate(item, schema["items"], f"{path}[{i}]")


def build_input(store: Store, cfg: AssetConfig, alert) -> dict:
    """Todo lo que el analista puede usar. Se guarda junto a su respuesta."""
    book = EventBook(store, cfg)
    event = store.one("SELECT * FROM events WHERE id=?", alert["event_id"])
    evidence = [e for e, _ in book.evidence(event["id"])
                if e.direction == alert["phase"] and e.published >= parse(event["phase_start"])]
    evidence.sort(key=lambda e: -(e.severity * e.credibility))
    category, zone = cfg.categories[event["category"]], cfg.zone(event["zone"])
    prices = {}
    for i in cfg.instruments:
        rows = store.all("SELECT date, close FROM prices WHERE ticker=? ORDER BY date DESC LIMIT 6", i.ticker)
        if rows:
            prices[i.ticker] = {"cierre": rows[0]["close"], "fecha": rows[0]["date"],
                                "cambio_5_sesiones": round(rows[0]["close"] / rows[-1]["close"] - 1, 4)}
    return {
        "asset": cfg.name,
        "evento": {"titular": event["title"], "categoria": category.code, "tipo": category.label,
                   "zona": zone.label if zone else "global", "direccion": alert["phase"],
                   "score": alert["score"], "nivel": alert["level"], "motivo": alert["reason"],
                   "confianza": round(confidence(evidence), 2), "abierto": event["opened"]},
        "evidencia": [{"fuente": e.source, "titular": e.title, "fecha": iso(e.published),
                       "severidad": e.severity, "credibilidad": e.credibility} for e in evidence[:10]],
        "otros_eventos": [{"titular": o["title"], "categoria": o["category"], "zona": o["zone"],
                           "direccion": o["phase"], "score": o["score"]}
                          for o in store.all("SELECT * FROM events WHERE asset=? AND id<>? AND score>=10"
                                             " AND last_evidence>=datetime(?, '-30 days')"
                                             " ORDER BY score DESC LIMIT 8", cfg.name, event["id"],
                                             alert["created"].replace("T", " ").rstrip("Z"))],
        "instrumentos": [{"ticker": i.ticker, "nombre": i.name, "sentido_si_falta_oferta": i.sign,
                          "vinculo": i.fit, "tesis": i.thesis} for i in cfg.instruments],
        "precios": prices,
        "posiciones_abiertas": [{"ticker": t["ticker"], "sentido": t["side"]} for t in store.all(
            "SELECT ticker, side FROM trades WHERE exit IS NULL AND asset=?", cfg.name)],
    }


def by_rules(data: dict) -> dict:
    """Lectura determinista: misma entrada, misma salida."""
    event = data["evento"]
    tight = event["direccion"] > 0
    probability = round(event["confianza"], 2)
    half = 0.0 if not data["precios"] else max(
        abs(p["cambio_5_sesiones"]) for p in data["precios"].values())
    main = [{"factor": f"{e['fuente']}: {e['titular'][:120]}",
             "peso": round(min(1.0, e["severidad"] * e["credibilidad"] / 100), 2)}
            for e in data["evidencia"][:4]]
    contrary = [{"factor": f"{o['categoria']} en {o['zona']}: {(o['titular'] or '')[:100]}",
                 "peso": round(min(1.0, o["score"] / 100), 2)}
                for o in data["otros_eventos"] if o["direccion"] != event["direccion"]]
    same = [{"factor": f"{o['categoria']} en {o['zona']}: {(o['titular'] or '')[:100]}",
             "peso": round(min(1.0, o["score"] / 100), 2)}
            for o in data["otros_eventos"] if o["direccion"] == event["direccion"]]
    pushing, resisting = main + same[:3], contrary[:4]
    base = round(probability * 0.7, 2)
    strong = round(probability - base, 2)
    against = round(1 - base - strong, 2)
    effect = "menos oferta disponible" if tight else "más oferta disponible"
    scenarios = {"base": (base, f"El evento se confirma y supone {effect}, en parte ya descontado."),
                 "a_favor": (strong, f"Se prolonga o se extiende: {effect} durante más tiempo."),
                 "en_contra": (against, "No se materializa, se revierte pronto o el mercado lo ignora.")}
    up, down = ("a_favor", "en_contra") if tight else ("en_contra", "a_favor")
    assets = [{"ticker": i["ticker"],
               "direccion": "alcista" if i["sentido_si_falta_oferta"] * event["direccion"] > 0 else "bajista",
               "conviccion": round(min(1.0, event["score"] / 100 * i["vinculo"]), 2), "razon": i["tesis"]}
              for i in data["instrumentos"]]
    risks = ["El vínculo entre el suministro y estos valores no está demostrado estadísticamente."]
    if len({e["fuente"] for e in data["evidencia"]}) < 2:
        risks.append("Lo cuenta una sola fuente.")
    if half > 0.08:
        risks.append("Algún instrumento ya se ha movido más de un 8% en cinco sesiones.")
    if resisting:
        risks.append("Hay eventos recientes que empujan en sentido contrario.")
    horizon = "dias" if event["categoria"][:3] in ("LOG", "FMA", "MKT") else \
        "meses" if event["categoria"][:3] == "REG" else "semanas"
    return {
        "evento_detectado": f"{event['tipo']} · {event['zona']}: {(event['titular'] or '')[:140]}",
        "categoria_evento": _KIND[event["categoria"][:3]], "asset_principal": data["asset"],
        "horizonte_estimado": horizon, "probabilidad_materializacion": probability,
        "factores_alcistas": pushing if tight else resisting,
        "factores_bajistas": resisting if tight else pushing,
        "escenarios": [{"nombre": "base", "probabilidad": base, "implicacion": scenarios["base"][1]},
                       {"nombre": "alcista", "probabilidad": scenarios[up][0], "implicacion": scenarios[up][1]},
                       {"nombre": "bajista", "probabilidad": scenarios[down][0], "implicacion": scenarios[down][1]}],
        "activos_afectados": sorted(assets, key=lambda a: -a["conviccion"]),
        "riesgos_clave": risks, "necesita_seguimiento": True,
        "que_invalidaria_esta_lectura": (
            "Que se levante o suavice la medida, o que una fuente de primer nivel la desmienta."
            if tight else "Que la restricción se reimponga o la reapertura se retrase."),
    }


def analyze(store: Store, assets: Dict[str, AssetConfig], alert_ids, llm: Optional[object] = None) -> None:
    """Guarda un análisis por alerta. Con LLM en `shadow` guarda los dos y manda el de reglas."""
    for alert_id in alert_ids:
        alert = store.one("SELECT a.*, e.asset FROM alerts a JOIN events e ON e.id=a.event_id"
                          " WHERE a.id=?", alert_id)
        data = build_input(store, assets[alert["asset"]], alert)
        outputs = [("reglas", by_rules(data))]
        if llm is not None:
            answer = llm.analyst(data)
            if answer is not None:
                # El último guardado es el que se usa en el correo y en el papel.
                outputs = outputs + [(llm.model, answer)] if llm.mode == "on" else \
                    [(f"{llm.model} (sombra)", answer)] + outputs
        for engine, output in outputs:
            validate(output)
            store.insert("analyses", alert_id=alert_id, engine=engine, created=iso(now()),
                         input=json.dumps(data, ensure_ascii=False),
                         output=json.dumps(output, ensure_ascii=False))
    store.db.commit()
