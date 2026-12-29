"""anonymize() mit Begriffsersetzung; Analyzer durch einen Fake ersetzt (kein Modell nötig)."""
from presidio_analyzer import RecognizerResult

from swiss_pii_anonymizer import anonymize, engine


class _FakeAnalyzer:
    def analyze(self, text, entities, language, score_threshold):
        i = text.find("Maria Muster")
        return [RecognizerResult("PERSON", i, i + len("Maria Muster"), 0.9)] if i >= 0 else []


def test_terms_then_pii(monkeypatch):
    monkeypatch.setattr(engine, "get_analyzer", lambda *a, **k: _FakeAnalyzer())
    result = anonymize("Alpha Software AG, Ansprechperson Maria Muster.", terms={"Alpha Software AG": "Lieferant 1"})
    assert result.text == "Lieferant 1, Ansprechperson [PERSON]."
    assert [r.pseudonym for r in result.term_replacements] == ["Lieferant 1"]
    assert result.findings[0].text == "Maria Muster"


def test_terms_only_when_no_pii_found(monkeypatch):
    monkeypatch.setattr(engine, "get_analyzer", lambda *a, **k: _FakeAnalyzer())
    result = anonymize("Angebot der Alpha Software AG.", terms={"Alpha Software AG": "Lieferant 1"})
    assert result.text == "Angebot der Lieferant 1." and result.findings == []
    assert len(result.term_replacements) == 1


def test_without_terms_unchanged(monkeypatch):
    monkeypatch.setattr(engine, "get_analyzer", lambda *a, **k: _FakeAnalyzer())
    assert anonymize("Alpha Software AG liefert.").text == "Alpha Software AG liefert."
