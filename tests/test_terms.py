from swiss_pii_anonymizer import names_to_pseudonyms, replace_terms, restore_terms, with_legal_form_variants

TABLE = {"Alpha Software AG": "Lieferant 1", "Beta Systems GmbH": "Lieferant 2"}


def test_names_become_pseudonyms_in_any_case_and_spacing():
    result = replace_terms("Die ALPHA  Software AG und Beta Systems GmbH bieten an.", TABLE)
    assert result.text == "Die Lieferant 1 und Lieferant 2 bieten an."
    assert [item.pseudonym for item in result.replacements] == ["Lieferant 1", "Lieferant 2"]
    assert result.replacements[0].term == "ALPHA  Software AG"


def test_short_form_variants_are_added():
    terms = with_legal_form_variants(TABLE)
    assert terms["Alpha Software"] == "Lieferant 1" and terms["Beta Systems"] == "Lieferant 2"
    assert replace_terms("Alpha Software liefert, Beta Systems nicht.", terms).text == "Lieferant 1 liefert, Lieferant 2 nicht."


def test_short_core_is_not_added_and_existing_core_wins():
    assert "Ab" not in with_legal_form_variants({"Ab AG": "Lieferant 1"})
    both = with_legal_form_variants({"Delta AG": "Lieferant 1", "Delta": "Lieferant 2"})
    assert both["Delta"] == "Lieferant 2"


def test_whole_words_only_and_longest_first():
    terms = {"Alpha": "Lieferant 1", "Alpha Software AG": "Lieferant 9"}
    assert replace_terms("Alphabet, Alpha Software AG, Alpha.", terms).text == "Alphabet, Lieferant 9, Lieferant 1."


def test_domain_and_email_part_can_be_hidden():
    text = replace_terms("Kontakt: info@alpha.example.org", {"alpha.example.org": "Lieferant 1"}).text
    assert "alpha" not in text


def test_special_characters_are_escaped():
    assert replace_terms("Muster (Schweiz) AG+Co", {"Muster (Schweiz) AG+Co": "Lieferant 3"}).text == "Lieferant 3"


def test_empty_inputs():
    assert replace_terms("", TABLE).text == ""
    assert replace_terms("Text", {}).text == "Text"
    assert replace_terms("Text", {"": "x", "  ": "y"}).text == "Text"


def test_numbering_and_restore_do_not_confuse_one_and_ten():
    table = names_to_pseudonyms([f"Firma {n:02d} AG" for n in range(1, 12)])
    assert table["Firma 01 AG"] == "Lieferant 1" and table["Firma 10 AG"] == "Lieferant 10"
    back = {pseudonym: name for name, pseudonym in table.items()}
    assert restore_terms("Lieferant 10 und Lieferant 1.", back) == "Firma 10 AG und Firma 01 AG."


def test_numbering_ignores_duplicates_and_blanks():
    assert names_to_pseudonyms(["A AG", "", "A AG", "B AG"]) == {"A AG": "Lieferant 1", "B AG": "Lieferant 2"}
