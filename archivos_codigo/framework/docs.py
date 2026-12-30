"""framework.docs — Tablas de referencia generadas desde el código.

En la v1 se copiaban a mano en los .md y acababan mintiendo. Un test falla si estas no
coinciden con el diccionario.
"""

from pathlib import Path
from typing import Dict, List

from framework.models import AssetConfig

_FAMILIES = ("NACIONAL", "SITIO", "TRANSITO")


def render(cfg: AssetConfig) -> str:
    out = [f"# {cfg.display} — valores del modelo", "",
           "> Generado con `python -m run docs`. No editar a mano: cambiar",
           f"> `archivos_codigo/assets/{cfg.name}/dictionary.py` o `assets/common.py`.", "",
           "## Tipos de evento", "",
           "| Categoría | Qué es | Impacto | Alcance | Evento | Vida media (d) | SSC | SMC |",
           "|---|---|---|---|---|---|---|---|"]
    for c in cfg.categories.values():
        out.append(f"| `{c.code}` | {c.label} | {c.impact:.2f} | {c.family} | {c.group} "
                   f"| {c.half_life_days:g} | {c.short:g} | {c.macro:g} |")
    out += ["", "## Exposición por zona", "",
            "Cuánto importa la zona según el alcance del evento. Las que no salen usan "
            f"{cfg.exposure['SITIO'].get('*', 0):g}.", "",
            "| Zona | " + " | ".join(f.capitalize() for f in _FAMILIES) + " |", "|---|---|---|---|"]
    codes = {z for f in _FAMILIES for z in cfg.exposure[f] if z != "*"}
    for code in sorted(codes, key=lambda z: (-max(cfg.exposure[f].get(z, 0) for f in _FAMILIES), z)):
        zone = cfg.zone(code)
        label = f"{zone.label} (`{code}`)" if zone else "Global, sin zona (`GLOBAL`)"
        out.append(f"| {label} | " + " | ".join(
            f"{cfg.exposure[f][code]:.2f}" if code in cfg.exposure[f] else "—" for f in _FAMILIES) + " |")
    out += ["", "## Relevancia mínima sin nombrar el mineral", "", "| Alcance | Zona | Mínimo |", "|---|---|---|"]
    out += [f"| {f} | `{z}` | {v:.2f} |" for (f, z), v in cfg.relevance_floor.items()]
    out += ["", "## Reglas de detección", "",
            "`A ~ B (n)` = un término de A a n palabras o menos de uno de B, en cualquier orden.", "",
            "| Categoría | Fuerza | Dirección | Exige | Patrón |", "|---|---|---|---|---|"]
    for r in cfg.rules:
        needs = "mineral" if r.needs_strong else "mineral, sector o zona crítica" if r.needs_anchor else "—"
        patterns = []
        if r.terms:
            patterns.append(_terms(r.terms))
        if r.near:
            patterns.append(f"{_terms(r.near[0])} **~** {_terms(r.near[1])} ({r.near[2]})")
        out.append(f"| `{r.category}` | {r.strength:.1f} | {'aprieta' if r.direction > 0 else 'alivia'} "
                   f"| {needs} | {' · '.join(patterns)} |")
    out += ["", "## Instrumentos seguidos", "", "| Ticker | Nombre | Tesis | Vínculo | Paper trading |", "|---|---|---|---|---|"]
    out += [f"| {i.ticker} | {i.name} | {i.thesis} | {i.fit:.1f} | {'sí' if i.tradable else 'no'} |" for i in cfg.instruments]
    out += ["", "## Fuentes RSS y búsquedas", "", ", ".join(f"`{s.name}`" for s in cfg.sources), ""]
    return "\n".join(out)


def _terms(terms, limit: int = 8) -> str:
    shown = ", ".join(terms[:limit])
    return shown + (f"… (+{len(terms) - limit})" if len(terms) > limit else "")


def write_docs(assets: Dict[str, AssetConfig], folder: Path) -> List[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, cfg in assets.items():
        path = folder / f"{name}.md"
        path.write_text(render(cfg), encoding="utf-8", newline="\n")
        paths.append(path)
    return paths
