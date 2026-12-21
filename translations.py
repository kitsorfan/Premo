"""The app in English, Greek or French: its words in the language in use, and that language's numbers.

Text the window shows is marked where it's written. tr("...") gives it in the language in use,
and N_("...") marks text kept in a constant, which tr() then translates where it's shown.
ntr() picks the singular or the plural for a count. Fields in braces are filled in after
translating, as with str.format, so a translation can put them in its own order.
A translation can also depend on a count the English doesn't show, passed to tr() as n=:
then it's a pair, (for one, for any other number), as with ntr().

The translations are in translations_el.py and translations_fr.py, keyed by the English.
tests/test_translations.py checks that every marked text has both, with the same fields.

Everything is in English until set_language() is called, which the app's main() does with the
language the user chose, or the system's. The command-line tool and the tests stay in English.
"""

from __future__ import annotations

import re

import translations_el
import translations_fr

SYSTEM = "system"  # the setting that follows the system's language
LANGUAGES = {"en": "English", "el": "Ελληνικά", "fr": "Français"}  # each in its own words

# (decimal point, thousands separator, percent), as each language writes them
_NUMBERS = {
    "en": (".", ",", "{}%"),
    "el": (",", ".", "{}%"),
    "fr": (",", "\u202f", "{}\u202f%"),
}

Catalog = dict[str, "str | tuple[str, str]"]

_language = "en"
_catalog: Catalog = {}


def _french_spacing(text: str) -> str:
    """French puts a space before : ; ? ! and » and after «: make it one that never breaks the line."""
    text = re.sub(r" ([:;?!»])", "\u00a0\\1", text)
    return text.replace("« ", "«\u00a0")


def _load(language: str) -> Catalog:
    if language == "el":
        return dict(translations_el.TRANSLATIONS)
    if language == "fr":
        return {
            key: tuple(map(_french_spacing, value)) if isinstance(value, tuple) else _french_spacing(value)
            for key, value in translations_fr.TRANSLATIONS.items()
        }
    return {}


_catalogs: dict[str, Catalog] = {}


def catalog(language: str) -> Catalog:
    """The translations into a language, keyed by the English: empty for English."""
    if language not in _catalogs:
        _catalogs[language] = _load(language)
    return _catalogs[language]


def set_language(language: str) -> None:
    """Use one of LANGUAGES, by its code: anything else is English."""
    global _language, _catalog
    _language = language if language in LANGUAGES else "en"
    _catalog = catalog(_language)


def language() -> str:
    """The code of the language in use."""
    return _language


def N_(text: str) -> str:
    """Mark text kept in a constant: tr() translates it where it's shown."""
    return text


def _is_one(n: int) -> bool:
    """Whether n takes the singular: French says 0 photo, as it says 1 photo."""
    return n < 2 if _language == "fr" else n == 1


def tr(text: str, /, **fields: object) -> str:
    """text in the language in use, with its fields filled in: a count n is written as number() does."""
    translated = _catalog.get(text, text)
    n = fields.get("n")
    if isinstance(translated, tuple):
        assert isinstance(n, int), f"{text!r} depends on a count: pass n="
        translated = translated[0 if _is_one(n) else 1]
    if isinstance(n, int):
        fields["n"] = number(n)
    return translated.format(**fields) if fields else translated


def tr_in(language: str, text: str, /) -> str:
    """text in a language other than the one in use, as for a message about switching to it."""
    translated = catalog(language).get(text, text)
    return translated if isinstance(translated, str) else text


def ntr(singular: str, plural: str, n: int, /, **fields: object) -> str:
    """The singular or the plural, as the language uses them for n, with {n} and the fields filled in."""
    forms = _catalog.get(singular, (singular, plural))
    assert isinstance(forms, tuple), f"{singular!r} has no plural in the translation"
    return forms[0 if _is_one(n) else 1].format(n=number(n), **fields)


def number(value: float, decimals: int = 0, grouping: bool = True) -> str:
    """A number as the language in use writes it: 1,234.5 in English, 1.234,5 in Greek, 1 234,5 in French."""
    point, group, _ = _NUMBERS[_language]
    text = f"{value:,.{decimals}f}" if grouping else f"{value:.{decimals}f}"
    return text.translate(str.maketrans({",": group, ".": point}))


def percent(fraction: float, decimals: int = 0, signed: bool = False) -> str:
    """0.72 as 72%, or as French writes it, 72 %. Signed, it's +72% or −72%, with a real minus sign."""
    size = round(abs(fraction) * 100, decimals)
    sign = "−" if fraction < 0 and size else "+" if signed else ""
    return _NUMBERS[_language][2].format(sign + number(size, decimals))


def pick_language(ui_languages: list[str]) -> str:
    """The first of LANGUAGES in the system's list of preferred languages ("el-GR", "fr_CA", ...), or English."""
    for tag in ui_languages:
        code = tag.replace("_", "-").split("-")[0].lower()
        if code in LANGUAGES:
            return code
    return "en"


def system_language() -> str:
    """The language the system's own menus are in, if it's one of LANGUAGES, or English."""
    from PySide6.QtCore import QLocale

    return pick_language(QLocale.system().uiLanguages())


def resolve(choice: str) -> str:
    """The language a setting means: one of LANGUAGES, or SYSTEM for the system's."""
    return choice if choice in LANGUAGES else system_language()
