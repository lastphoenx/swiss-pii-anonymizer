"""Öffentliche API: analyze()/anonymize() für deutschsprachige Texte."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Iterable, Mapping, Optional

from .terms import TermReplacement, replace_terms

log = logging.getLogger(__name__)

DEFAULT_ENTITIES = (
    "PERSON",
    "EMAIL_ADDRESS",
    "IBAN_CODE",
    "CH_AHV_NR",
    "CH_PHONE_NUMBER",
)

_analyzer = None  # lazy Singleton — Modelle nur einmal pro Prozess laden


@dataclass
class Finding:
    entity_type: str
    start: int
    end: int
    text: str
    score: float


@dataclass
class AnonymizeResult:
    text: str
    findings: list[Finding]
    term_replacements: list[TermReplacement] = field(default_factory=list)


def _build_analyzer(flair_model: str):
    from presidio_analyzer import AnalyzerEngine, RecognizerRegistry
    from presidio_analyzer.nlp_engine import NlpEngineProvider
    from presidio_analyzer.predefined_recognizers import EmailRecognizer, IbanRecognizer

    from .nlp_flair import FlairPersonRecognizer
    from .recognizers_ch import ChAhvRecognizer, ChPhoneRecognizer

    configuration = {
        "nlp_engine_name": "spacy",
        "models": [{"lang_code": "de", "model_name": "de_core_news_lg"}],
    }
    nlp_engine = NlpEngineProvider(nlp_configuration=configuration).create_engine()

    registry = RecognizerRegistry(supported_languages=["de"])
    registry.add_recognizer(EmailRecognizer(supported_language="de"))
    registry.add_recognizer(IbanRecognizer(supported_language="de"))
    registry.add_recognizer(ChAhvRecognizer())
    registry.add_recognizer(ChPhoneRecognizer())
    registry.add_recognizer(FlairPersonRecognizer(model_name=flair_model))

    return AnalyzerEngine(
        registry=registry,
        nlp_engine=nlp_engine,
        supported_languages=["de"],
    )


def get_analyzer(flair_model: str = "flair/ner-german-large"):
    """Lazy-Singleton — Flair-/spaCy-Modelle werden erst beim ersten Aufruf geladen."""
    global _analyzer
    if _analyzer is None:
        _analyzer = _build_analyzer(flair_model)
    return _analyzer


def analyze(
    text: str,
    entities: Optional[Iterable[str]] = None,
    language: str = "de",
    score_threshold: float = 0.35,
) -> list[Finding]:
    """Nur Erkennung, keine Veränderung des Texts — z.B. für Vorschau/Bestätigung im UI."""
    if not text or not text.strip():
        return []
    analyzer = get_analyzer()
    ents = list(entities) if entities is not None else list(DEFAULT_ENTITIES)
    results = analyzer.analyze(
        text=text,
        entities=ents,
        language=language,
        score_threshold=score_threshold,
    )
    return [
        Finding(entity_type=r.entity_type, start=r.start, end=r.end, text=text[r.start : r.end], score=r.score)
        for r in results
    ]


def anonymize(
    text: str,
    entities: Optional[Iterable[str]] = None,
    language: str = "de",
    score_threshold: float = 0.35,
    terms: Optional[Mapping[str, str]] = None,
) -> AnonymizeResult:
    """Erkennt PII und ersetzt sie durch `[ENTITY_TYPE]`-Platzhalter.

    `terms` (Name -> Pseudonym, z.B. Firmennamen) werden zuerst ersetzt; die Positionen in `findings`
    beziehen sich dann auf den Text nach dieser Ersetzung. Siehe `terms.replace_terms`.
    """
    if not text or not text.strip():
        return AnonymizeResult(text=text or "", findings=[])
    replaced = replace_terms(text, terms) if terms else None
    if replaced is not None:
        text = replaced.text
    term_hits = replaced.replacements if replaced else []

    from presidio_analyzer import RecognizerResult
    from presidio_anonymizer import AnonymizerEngine
    from presidio_anonymizer.entities import OperatorConfig

    analyzer = get_analyzer()
    ents = list(entities) if entities is not None else list(DEFAULT_ENTITIES)
    raw_results = analyzer.analyze(
        text=text,
        entities=ents,
        language=language,
        score_threshold=score_threshold,
    )
    if not raw_results:
        return AnonymizeResult(text=text, findings=[], term_replacements=term_hits)

    operators = {
        e: OperatorConfig("replace", {"new_value": f"[{e}]"}) for e in ents
    }
    anonymizer = AnonymizerEngine()
    result = anonymizer.anonymize(text=text, analyzer_results=raw_results, operators=operators)

    findings = [
        Finding(entity_type=r.entity_type, start=r.start, end=r.end, text=text[r.start : r.end], score=r.score)
        for r in raw_results
    ]
    return AnonymizeResult(text=result.text, findings=findings, term_replacements=term_hits)
