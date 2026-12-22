"""Vérifier SHA256.txt ou l'actualiser après une modification du code ou des documents."""

import argparse
import hashlib
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

MANIFESTE = "SHA256.txt"


def inventaire(racine: Path) -> dict[str, str]:
    # Les chemins à lire viennent uniquement de Git, jamais de SHA256.txt.
    sortie = subprocess.check_output(["git", "ls-files", "-z"], cwd=racine)
    noms = sortie.decode("utf-8").split("\0")[:-1]
    if MANIFESTE not in noms or len(set(noms)) != len(noms):
        raise ValueError("Manifeste hors de l'index Git ou conflit de fusion.")
    empreintes = {}
    for nom in sorted(noms):
        fichier = racine / nom
        if (
            not fichier.is_relative_to(racine)
            or fichier.resolve() != fichier
            or not fichier.is_file()
            or any(c in nom for c in "\r\n\\")
        ):
            raise ValueError(f"Fichier absent, lien ou chemin incompatible {nom!r}")
        if nom != MANIFESTE:
            with fichier.open("rb") as flux:
                empreintes[nom] = hashlib.file_digest(flux, "sha256").hexdigest()
    return empreintes


def verifier(racine: Path, actualiser: bool = False) -> None:
    racine = racine.resolve()
    actuelles = inventaire(racine)
    manifeste = racine / MANIFESTE
    contenu = manifeste.read_bytes()
    anciennes = {}
    for numero, ligne in enumerate(contenu.decode("utf-8").splitlines(), 1):
        empreinte, _, nom = ligne.partition("  ")
        if not re.fullmatch("[0-9a-f]{64}", empreinte) or not nom or nom in anciennes:
            raise ValueError(f"Ligne {numero} invalide ou dupliquée dans {MANIFESTE}.")
        anciennes[nom] = empreinte

    ecarts = [
        nom
        for nom in sorted(anciennes.keys() | actuelles.keys())
        if anciennes.get(nom) != actuelles.get(nom)
    ]
    proteges = [n for n in ecarts if n.startswith(("data/", "sources/"))]
    if proteges:
        raise ValueError(
            "Lot protégé modifié, ajouté ou retiré — " + ", ".join(proteges)
        )
    attendu = "".join(f"{h}  {n}\n" for n, h in actuelles.items()).encode("utf-8")
    if contenu != attendu:
        if not actualiser:
            detail = ", ".join(ecarts) or "ordre des lignes ou fins de ligne"
            raise ValueError(f"{MANIFESTE} à actualiser — {detail}")
        # Remplacer le manifeste seulement une fois l'écriture terminée.
        with TemporaryDirectory(dir=racine) as dossier:
            temporaire = Path(dossier) / MANIFESTE
            temporaire.write_bytes(attendu)
            temporaire.replace(manifeste)
        print(f"{MANIFESTE} actualisé pour {len(ecarts)} fichier(s).")
    print(f"{len(actuelles)} empreintes conformes.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--mettre-a-jour",
        action="store_true",
        help="Actualiser les fichiers suivis par Git, sauf data/ et sources/.",
    )
    args = cli.parse_args()
    try:
        verifier(Path(__file__).resolve().parents[1], args.mettre_a_jour)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        cli.exit(1, f"Échec du contrôle — {exc}\n")
