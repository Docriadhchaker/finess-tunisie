import hashlib
import subprocess

import pytest

from outils.empreintes import MANIFESTE, verifier


def git(depot, *args):
    subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=depot, check=True)


@pytest.fixture
def depot(tmp_path, monkeypatch):
    for cle in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(cle, raising=False)
    git(tmp_path, "init", "-q")
    lignes = []
    for nom in ["README.md", "data/fiches.csv", "sources/identifiants.json"]:
        fichier = tmp_path / nom
        fichier.parent.mkdir(exist_ok=True)
        contenu = nom.encode()
        fichier.write_bytes(contenu)
        lignes.append(f"{hashlib.sha256(contenu).hexdigest()}  {nom}\n")
    (tmp_path / MANIFESTE).write_bytes("".join(lignes).encode())
    git(tmp_path, "add", ".")
    return tmp_path


def test_actualiser_code_et_documentation(depot):
    verifier(depot)
    manifeste = depot / MANIFESTE
    initial = manifeste.read_bytes()
    (depot / "note locale.txt").write_bytes(b"hors du depot")
    (depot / "README.md").write_bytes(b"nouvelle version\r\n")
    (depot / "test.py").write_bytes(b"")
    git(depot, "add", "test.py")
    with pytest.raises(ValueError, match="README.md, test.py"):
        verifier(depot)
    assert manifeste.read_bytes() == initial

    verifier(depot, actualiser=True)
    verifier(depot)
    contenu = manifeste.read_bytes()
    assert b"\r" not in contenu and contenu.endswith(b"\n")
    noms = [ligne[66:] for ligne in contenu.decode().splitlines()]
    assert noms == [
        "README.md",
        "data/fiches.csv",
        "sources/identifiants.json",
        "test.py",
    ]
    assert contenu.startswith(
        hashlib.sha256(b"nouvelle version\r\n").hexdigest().encode()
    )


@pytest.mark.parametrize(
    "nom", ["sources/identifiants.json", "data/nouveau.csv", "data/fiches.csv"]
)
def test_refuser_une_modification_un_ajout_ou_un_retrait_du_lot(depot, nom):
    manifeste = depot / MANIFESTE
    initial = manifeste.read_bytes()
    if nom == "data/fiches.csv":
        (depot / nom).unlink()
    else:
        (depot / nom).write_bytes(b"contenu modifie")
    git(depot, "add", nom)
    with pytest.raises(ValueError, match="Lot protégé"):
        verifier(depot, actualiser=True)
    assert manifeste.read_bytes() == initial


def test_manifeste_sans_lecture_de_chemins_externes(depot):
    manifeste = depot / MANIFESTE
    externe = b"0" * 64 + b"  ../absent\n"
    manifeste.write_bytes(manifeste.read_bytes() + externe)
    with pytest.raises(ValueError, match="actualiser"):
        verifier(depot)


def test_refuser_une_sortie_du_depot(depot, monkeypatch):
    monkeypatch.setattr(
        subprocess, "check_output", lambda *a, **kw: b"SHA256.txt\0../absent\0"
    )
    with pytest.raises(ValueError, match="chemin incompatible"):
        verifier(depot, actualiser=True)
