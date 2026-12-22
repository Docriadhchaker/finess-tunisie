"""Générer le contrat avec python -m outils.openapi depuis la racine du dépôt."""

import json
from pathlib import Path

from api import app

if __name__ == "__main__":
    destination = Path(__file__).resolve().parents[1] / "openapi.json"
    contrat = json.dumps(app.openapi(), ensure_ascii=False, indent=2)
    destination.write_text(contrat + "\n", encoding="utf-8", newline="\n")
