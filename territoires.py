"""Recherche bilingue et codes des gouvernorats communs à l’API et aux imports."""

import re
import unicodedata

ARABE = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ـ": None})


def fold(v):
    t = unicodedata.normalize("NFKD", str(v or "").translate(ARABE)).casefold()
    return " ".join(
        re.sub(
            r"[_\W]+", " ", "".join(c for c in t if not unicodedata.combining(c))
        ).split()
    )


def code(s):
    return fold(s).replace(" ", "")


def index_gouvernorats(regions):
    codes = {
        code(v[k]): v["code_gouv_sante"]
        for v in regions
        for k in ("code_gouv_sante", "nom_fr", "nom_ar")
    }
    codes.update(
        lariana="12",
        mannouba="14",
        lamanouba="14",
        lamannouba="14",
        kef="33",
        elkef="33",
        seliana="34",
        karaouan="41",
        mednine="82",
    )
    return codes
