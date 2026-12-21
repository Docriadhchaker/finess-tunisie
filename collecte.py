"""Collecte de contrôle des 24 gouvernorats. Aucune modification du registre publié."""

import argparse
import csv
import datetime
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup


def parse_page(body, lang, url):
    page = BeautifulSoup(body, "html.parser")
    rows = []
    for rank, tag in enumerate(page.select('div[class="item"]'), 1):
        title = tag.select_one(".field-content.title-5")
        vs = [n.get_text(" ", strip=True) for n in tag.select(".field-content.adresse")]
        if not title:
            raise ValueError("Nom manquant sur " + url)
        rows.append(
            {
                "Nom_FR": title.get_text(" ", strip=True) if lang == "fr" else "",
                "Nom_AR": title.get_text(" ", strip=True) if lang == "ar" else "",
                "Categorie": vs[1] if len(vs) > 1 else "",
                "Gouvernorat": vs[0] if vs else "",
                "Delegation": "",
                "Adresse_ou_GPS": "",
                "Source_URL": url,
                "rang": rank,
            }
        )
    targets = [
        int(t)
        for a in page.select(".pager a[href]")
        for t in parse_qs(urlparse(a["href"]).query).get("page", [])
        if t.isdigit()
    ]
    return rows, max(targets, default=0)


def run(dest, cache=None):
    dest.mkdir(parents=True, exist_ok=False)
    src = Path(__file__).resolve().parent / "sources"
    cfg = json.loads((src / "gouv_portail.json").read_text("utf8"))
    if len(cfg) != 24:
        raise ValueError("Découpage inattendu")
    log = []

    def fetch(url, key):
        if cache is None:
            time.sleep(0.35)
            r = requests.get(
                url, timeout=(8, 35), headers={"User-Agent": "Finess-TN-review/1.1"}
            )
            r.raise_for_status()
            raw = r.content
        else:
            raw = (cache / key).read_bytes()
        log.append(
            {
                "url": url,
                "fichier": key,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "mode": "cache" if cache else "web",
                "lecture": datetime.datetime.now(datetime.UTC).isoformat(),
            }
        )
        return raw.decode("utf8")

    try:
        for code, gov in cfg.items():
            out = []
            for lang in ["fr", "ar"]:
                n = last = 0
                while n <= last:
                    url = (
                        f"https://www.sante.tn/{lang}/etablissements-publiques?field_gouvernorat_target_id={gov}"
                        + (f"&page={n}" if n else "")
                    )
                    raw = fetch(url, f"stn_{lang}_g{gov}_{n:02}.html")
                    rows, maxn = parse_page(raw, lang, url)
                    if not rows or maxn > 100:
                        raise RuntimeError("Pagination à examiner " + url)
                    out.extend(rows)
                    n += 1
                    last = max(last, maxn)
            with (dest / (code + ".csv")).open(
                "w", encoding="utf-8-sig", newline=""
            ) as f:
                w = csv.DictWriter(f, fieldnames=out[0], delimiter=";")
                w.writeheader()
                for r in out:
                    w.writerow(
                        {
                            k: (
                                "'" + v
                                if isinstance(v, str)
                                and v.lstrip().startswith(("=", "+", "-", "@"))
                                else v
                            )
                            for k, v in r.items()
                        }
                    )
    finally:
        (dest / "journal.json").write_text(json.dumps(log, indent=1), "utf8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("destination", type=Path)
    cli.add_argument("--cache", type=Path)
    a = cli.parse_args()
    run(a.destination, a.cache)
