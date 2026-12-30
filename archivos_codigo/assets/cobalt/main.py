"""assets.cobalt.main — Compatibilidad con el cron de la VM.

El cron instalado ejecuta `python3 -m assets.cobalt.main`. Este archivo lo redirige al
ciclo general para que un `git pull` baste. En un cron nuevo: `python3 -m run ciclo`.
"""

import os
import sys


def main() -> int:
    if os.environ.get("COBALT_TEST_MODE") == "1":
        # Costumbre de la v1. Los tests ya no tocan red, correo ni archivos.
        import unittest
        suite = unittest.defaultTestLoader.discover("tests", top_level_dir=".")
        return 0 if unittest.TextTestRunner().run(suite).wasSuccessful() else 1
    from run import main as run_main
    return run_main(["ciclo"])


if __name__ == "__main__":
    sys.exit(main())
