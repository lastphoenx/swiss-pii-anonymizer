"""Bekannte Begriffe (z.B. Firmennamen) durch feste Pseudonyme ersetzen.

Firmennamen erkennt kein NER-Modell zuverlässig, und oft will man sie
trotzdem verbergen (z.B. Lieferantennamen in Offerten). Hier gibt der
Aufrufer die Namen vor, die Ersetzung ist deterministisch, ohne Modell und
ohne Abhängigkeit von Presidio. Die Übersetzungstabelle (Name -> Pseudonym)
bleibt beim Aufrufer.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Mapping

# Rechtsformen, die für eine Kurzform abgetrennt werden (am Ende des Namens).
LEGAL_FORMS = (
    "AG", "GmbH", "SA", "Sàrl", "Sarl", "S.A.", "S.à r.l.", "KG", "Ltd", "Ltd.", "Inc", "Inc.", "LLC", "SE", "e.V.",
    "GmbH & Co. KG", "AG & Co. KG",
)
MIN_CORE = 4


@dataclass(frozen=True)
class TermReplacement:
    term: str  # die im Text gefundene Schreibweise
    pseudonym: str
    start: int  # Position im Ausgangstext
    end: int


@dataclass
class TermsResult:
    text: str
    replacements: list[TermReplacement]


def with_legal_form_variants(terms: Mapping[str, str]) -> dict[str, str]:
    """Ergänzt je Name die Kurzform ohne Rechtsform ("Alpha Software AG" -> "Alpha Software").

    Kurzformen unter 4 Zeichen werden nicht ergänzt (zu viele Fehltreffer).
    Eine Kurzform, die schon als eigener Name mit anderem Pseudonym vorkommt, bleibt unangetastet.
    """
    result = dict(terms)
    lowered = {key.casefold() for key in result}
    for name, pseudonym in terms.items():
        for form in sorted(LEGAL_FORMS, key=len, reverse=True):
            if name.casefold().endswith(" " + form.casefold()):
                core = name[: -(len(form) + 1)].rstrip(" ,")
                if len(core) >= MIN_CORE and core.casefold() not in lowered:
                    result[core] = pseudonym
                    lowered.add(core.casefold())
                break
    return result


def _pattern(term: str) -> str:
    parts = [re.escape(part) for part in term.split()]
    return r"\s+".join(parts)


def replace_terms(text: str, terms: Mapping[str, str]) -> TermsResult:
    """Ersetzt jede Schreibweise (Schlüssel) durch ihr Pseudonym (Wert).

    Gross- und Kleinschreibung egal, beliebige Leerraum-Folgen, nur ganze Wörter
    ("Alpha" trifft nicht "Alphabet"). Bei mehreren Treffern an derselben Stelle gewinnt die längste Schreibweise.
    """
    clean = {key.strip(): value for key, value in terms.items() if key and key.strip()}
    if not text or not clean:
        return TermsResult(text=text or "", replacements=[])
    lookup = {" ".join(key.split()).casefold(): value for key, value in clean.items()}
    alternatives = sorted((" ".join(key.split()) for key in clean), key=len, reverse=True)
    regex = re.compile(r"(?<!\w)(?:" + "|".join(_pattern(key) for key in alternatives) + r")(?!\w)", re.IGNORECASE)
    replacements: list[TermReplacement] = []
    pieces: list[str] = []
    cursor = 0
    for match in regex.finditer(text):
        pseudonym = lookup[" ".join(match.group(0).split()).casefold()]
        pieces.append(text[cursor : match.start()])
        pieces.append(pseudonym)
        replacements.append(TermReplacement(match.group(0), pseudonym, match.start(), match.end()))
        cursor = match.end()
    pieces.append(text[cursor:])
    return TermsResult(text="".join(pieces), replacements=replacements)


def restore_terms(text: str, table: Mapping[str, str]) -> str:
    """Kehrt die Ersetzung um: Pseudonym -> Klartextname (z.B. für die Anzeige einer KI-Antwort).

    `table` ist pseudonym -> Name. "Lieferant 1" trifft nicht "Lieferant 10".
    """
    if not text or not table:
        return text or ""
    keys = sorted((key for key in table if key), key=len, reverse=True)
    regex = re.compile(r"(?<!\w)(?:" + "|".join(_pattern(key) for key in keys) + r")(?!\w)", re.IGNORECASE)
    lookup = {" ".join(key.split()).casefold(): value for key, value in table.items()}
    return regex.sub(lambda match: lookup[" ".join(match.group(0).split()).casefold()], text)


def names_to_pseudonyms(names: Iterable[str], prefix: str = "Lieferant") -> dict[str, str]:
    """Nummeriert Namen in der gegebenen Reihenfolge: "Lieferant 1", "Lieferant 2", ..."""
    result: dict[str, str] = {}
    for name in names:
        if name and name not in result:
            result[name] = f"{prefix} {len(result) + 1}"
    return result
