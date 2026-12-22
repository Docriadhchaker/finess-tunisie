"""Garde-fous entre deux éditions, sur des copies temporaires du registre."""

import json
from shutil import copytree

import pytest

import pipeline


@pytest.fixture
def copie(tmp_path, monkeypatch):
    inputs = copytree(pipeline.ROOT, tmp_path / "entrees")
    (tmp_path / "schema").mkdir()
    monkeypatch.setattr(pipeline, "BASE", tmp_path)
    monkeypatch.setattr(pipeline, "ROOT", inputs)
    return inputs / "identifiants.json"


@pytest.mark.parametrize("new_ids", [False, True])
def test_registre_absent(tmp_path, monkeypatch, new_ids):
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="identifiants.json absent"):
        pipeline.build(tmp_path / "lot", new_ids=new_ids)
    assert not (tmp_path / "identifiants.json").exists()


@pytest.mark.parametrize("changement", ["suppression", "reattribution", "doublon"])
def test_identites_publiees_protegees(copie, tmp_path, changement):
    original = json.loads(copie.read_bytes())
    cle = "EG:HC-0060"
    if changement == "suppression":
        del original[cle]
    elif changement == "reattribution":
        original[cle] = "TN-FINESS-EG-00000000000040008000000000000000"
    texte = json.dumps(original)
    if changement == "doublon":
        texte = '{"EG:HC-0060":"autre",' + texte[1:]
    copie.write_text(texte, encoding="utf8")
    with pytest.raises(ValueError, match="identifiants.json"):
        pipeline.build(tmp_path / "lot", new_ids=True)
    assert copie.read_text("utf8") == texte
    assert not (tmp_path / "lot").exists()


def test_ajout_explicite_conserve_les_anciennes_cles(copie, tmp_path):
    ids = json.loads(copie.read_bytes())
    points = pipeline.load("points_osm.json")
    points[0]["osm"] = "node/999999999999"
    pipeline.save(pipeline.ROOT / "points_osm.json", points)
    sortie = tmp_path / "lot"
    with pytest.raises(ValueError, match="Nouvelle identité non approuvée"):
        pipeline.build(sortie)
    assert json.loads(copie.read_bytes()) == ids

    pipeline.build(sortie, new_ids=True)
    apres = pipeline.charger_identifiants(copie)
    cle = "SI:" + points[0]["osm"]
    assert apres.keys() - ids.keys() == {cle}
    assert ids.items() <= apres.items()
    sites = json.loads((sortie / "sites.geojson").read_bytes())["features"]
    assert sites[0]["properties"]["site_id"] == apres[cle]


@pytest.mark.parametrize("texte", ["2024-10000", "2030-1", None])
def test_texte_inconnu_sans_date_par_defaut(copie, tmp_path, texte):
    avant = copie.read_bytes()
    decisions = pipeline.load("decisions.json")
    decision = next(d for d in decisions if d["legal_status"])
    decision["texte"] = texte
    pipeline.save(pipeline.ROOT / "decisions.json", decisions)
    with pytest.raises(ValueError, match="Texte juridique non documenté"):
        pipeline.build(tmp_path / "lot", new_ids=True)
    assert copie.read_bytes() == avant
    assert not (tmp_path / "lot").exists()
