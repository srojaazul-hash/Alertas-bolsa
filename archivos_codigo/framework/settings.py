"""framework.settings — Rutas y configuración del `.env`.

Importar este módulo no crea carpetas ni archivos: la v1 creaba `~/cobalt-alert` con
solo importar `main.py`, incluso al pasar los tests.
"""

import os
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_FLAGS = {"1", "true", "yes", "si", "sí", "on"}


def load_env(path: Path) -> dict:
    """Pares KEY=VALUE de un `.env`. No se imprime ni registra ningún valor."""
    env = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                env[key.strip()] = value.strip().strip('"').strip("'")
    return env


@dataclass
class Settings:
    home: Path
    env: dict

    @classmethod
    def load(cls) -> "Settings":
        """Datos en `ALERT_HOME`, o en la raíz del repo (en la VM, `~/cobalt-alert`)."""
        home = Path(os.environ.get("ALERT_HOME") or REPO)
        return cls(home, {**load_env(home / ".env"), **os.environ})

    def get(self, key: str, default: str = "") -> str:
        return self.env.get(key) or default

    def flag(self, key: str) -> bool:
        return self.get(key).lower() in _FLAGS

    def names(self, key: str, default: str) -> list:
        return [x.strip() for x in self.get(key, default).split(",") if x.strip()]

    @property
    def db_path(self) -> Path:
        return Path(self.get("ALERT_DB") or self.home / "data" / "alertas.db")

    @property
    def log_path(self) -> Path:
        return self.home / "logs" / "scorer.log"
