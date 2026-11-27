"""Phrase script tags follow the architecture rules."""

from app.services.script import script_tag


def test_devanagari_without_latin_is_devanagari() -> None:
    assert script_tag("नमस्ते") == "devanagari"


def test_latin_without_devanagari_is_latin() -> None:
    assert script_tag("hello") == "latin"


def test_both_scripts_are_mixed() -> None:
    assert script_tag("hello नमस्ते") == "mixed"


def test_neither_script_is_latin() -> None:
    assert script_tag("123") == "latin"
