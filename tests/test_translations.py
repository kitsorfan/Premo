"""The app in Greek and French: every text the window shows has both translations, with the same fields,
and the window, Qt's own buttons and the numbers come out in the language chosen.

Run with:  python -m pytest
"""

from __future__ import annotations

import ast
import os
import string
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QLocale, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QAbstractButton,
    QAbstractItemView,
    QApplication,
    QComboBox,
    QLabel,
    QMessageBox,
    QScrollArea,
    QWidget,
)

import compress_mp4  # noqa: E402
import translations  # noqa: E402
import translations_el  # noqa: E402
import translations_fr  # noqa: E402
import video_compressor_app as app_module  # noqa: E402
from translations import N_, ntr, number, percent, pick_language, tr  # noqa: E402

CATALOGS = {"el": translations_el.TRANSLATIONS, "fr": translations_fr.TRANSLATIONS}


# ---------------------------------------------------------------- what the code marks for translation


class Marked:
    """Every text the app's modules mark for translation, as their code reads."""

    def __init__(self) -> None:
        self.texts: set[str] = set()
        self.plurals: dict[str, str] = {}  # ntr's singular: its plural
        self.counted: set[str] = set()  # given to tr() with n=, so the translation can depend on it
        self.uncounted: set[str] = set()  # given to tr() without n=
        for path in sorted(ROOT.glob("*.py")):
            if not path.name.startswith("translations"):
                self._read(ast.parse(path.read_text(encoding="utf-8-sig")))

    def _read(self, tree: ast.Module) -> None:
        constants: dict[str, list[str]] = {}  # NAME = {...: N_("..."), ...}: the texts it holds
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        constants[target.id] = [text for value in node.value.values if (text := self._marked(value))]
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            func = node.func
            name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None
            if name not in ("tr", "ntr", "N_", "tr_in"):
                continue
            arg = node.args[1] if name == "tr_in" else node.args[0]
            counted = any(keyword.arg == "n" for keyword in node.keywords)
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                texts = [arg.value]
            elif isinstance(arg, ast.Subscript) and isinstance(arg.value, ast.Name):
                texts = constants.get(arg.value.id, [])  # tr(CONSTANT[key])
            else:
                continue
            self.texts.update(texts)
            if name == "ntr":
                self.plurals[arg.value] = node.args[1].value
            elif name == "tr":
                (self.counted if counted else self.uncounted).update(texts)

    @staticmethod
    def _marked(node: ast.expr) -> str | None:
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "N_":
            return node.args[0].value
        return None


MARKED = Marked()


def fields(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}


def forms(translation: str | tuple[str, str]) -> tuple[str, ...]:
    return translation if isinstance(translation, tuple) else (translation,)


def test_the_code_marks_the_texts_it_shows() -> None:
    assert len(MARKED.texts) > 300
    assert "Start" in MARKED.texts  # tr("...")
    assert "Recycle Bin" in MARKED.texts  # N_("...")
    assert MARKED.plurals["{n} video"] == "{n} videos"  # ntr("...", "...", n)
    assert "Found {files}, but only videos are compressed now." in MARKED.counted  # tr(CONSTANT[key], n=...)


@pytest.mark.parametrize("language", CATALOGS)
def test_every_text_is_translated(language: str) -> None:
    catalog = CATALOGS[language]
    assert sorted(MARKED.texts - catalog.keys()) == [], "not translated"
    assert sorted(catalog.keys() - MARKED.texts) == [], "translated, but the code no longer has it"


@pytest.mark.parametrize("language", CATALOGS)
def test_translations_have_the_fields_of_the_english(language: str) -> None:
    wrong = []
    for english, translation in CATALOGS[language].items():
        plural = MARKED.plurals.get(english)
        allowed = fields(english) | fields(plural or "") | ({"n"} if english in MARKED.counted else set())
        needed = fields(english) - {"n"}  # the count can be in words, as "one file"
        for form in forms(translation):
            if not needed <= fields(form) <= allowed:
                wrong.append((english, form))
    assert wrong == []


@pytest.mark.parametrize("language", CATALOGS)
def test_only_counted_texts_have_a_singular_and_a_plural(language: str) -> None:
    for english, translation in CATALOGS[language].items():
        if english in MARKED.plurals:
            assert isinstance(translation, tuple) and len(translation) == 2, english
        elif isinstance(translation, tuple):
            assert len(translation) == 2, english
            assert english in MARKED.counted and english not in MARKED.uncounted, f"{english!r} needs n= wherever it's used"


@pytest.mark.parametrize("language", CATALOGS)
def test_translations_are_not_left_in_english(language: str) -> None:
    # Words that are the same in both languages: names, formats, and some technical words.
    same = {
        "el": {"{size} KB", "{size} MB", "{size} GB", "{size} TB", "Codec", "GPU (VA-API) · H.265"},
        "fr": {
            "Codec", "Format", "Photos", "Photos ({patterns})", "Photo · {format}", "{n} photo", "Version {version}",
            "{seconds} s", "{minutes} min", "{hours} h {minutes} min", "GPU (VA-API) · H.265", "Original · {size}", "Pause",
        },
    }[language]
    untranslated = {english for english, translation in CATALOGS[language].items() if english in forms(translation)}
    assert untranslated == same


def test_french_spaces_dont_break_the_line() -> None:
    catalog = translations.catalog("fr")
    assert catalog["Theme: {theme}"] == "Thème\u00a0: {theme}"
    assert catalog["Replace {files} with compressed versions?"][1].endswith("compressées\u00a0?")
    for translation in catalog.values():
        for form in forms(translation):
            assert not any(f" {mark}" in form for mark in ":;?!»"), form
            assert "« " not in form, form


# ---------------------------------------------------------------- the language in use


@contextmanager
def language_in_use(language: str):
    translations.set_language(language)
    try:
        yield
    finally:
        translations.set_language("en")


@pytest.mark.parametrize(
    "languages, expected",
    [
        (["el-GR", "en-US"], "el"),
        (["de-DE", "fr-CA", "el"], "fr"),
        (["fr_BE"], "fr"),
        (["EL"], "el"),
        (["de-DE", "es"], "en"),
        ([], "en"),
    ],
)
def test_the_systems_language_is_the_first_one_the_app_has(languages: list[str], expected: str) -> None:
    assert pick_language(languages) == expected


def test_a_setting_means_its_language_or_the_systems(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(translations, "system_language", lambda: "fr")
    assert translations.resolve("el") == "el"
    assert translations.resolve(translations.SYSTEM) == "fr"
    assert translations.resolve("klingon") == "fr"


@pytest.mark.parametrize(
    "language, big, share, change",
    [
        ("en", "1,234,567.9", "72%", ["−5%", "+12.5%"]),
        ("el", "1.234.567,9", "72%", ["−5%", "+12,5%"]),
        ("fr", "1\u202f234\u202f567,9", "72\u202f%", ["−5\u202f%", "+12,5\u202f%"]),
    ],
)
def test_numbers_are_written_as_the_language_writes_them(language: str, big: str, share: str, change: list[str]) -> None:
    with language_in_use(language):
        assert number(1234567.94, 1) == big
        assert number(1234.5, 1, grouping=False) == f"1234{big[-2]}5"
        assert percent(0.72) == share
        assert [percent(-0.05), percent(0.125, 1, signed=True)] == change
        assert percent(-0.001) == share.replace("72", "0")  # no minus sign before nothing


def test_english_is_used_until_a_language_is_set() -> None:
    assert translations.language() == "en"
    assert tr("Start") == "Start"
    assert tr("Found {files}.", n=2, files="2 videos") == "Found 2 videos."
    assert tr("{n} kept, as compressing saved too little", n=1234) == "1,234 kept, as compressing saved too little"
    assert ntr("{n} video", "{n} videos", 1) == "1 video"
    assert ntr("{n} video", "{n} videos", 0) == "0 videos"


def test_a_count_picks_the_greek_form() -> None:
    with language_in_use("el"):
        assert tr("Start") == "Έναρξη"
        assert tr("Found {files}.", n=1, files="1 βίντεο") == "Βρέθηκε 1 βίντεο."
        assert tr("Found {files}.", n=3, files="3 βίντεο") == "Βρέθηκαν 3 βίντεο."
        assert ntr("{n} photo", "{n} photos", 1) == "1 φωτογραφία"
        assert ntr("{n} photo", "{n} photos", 0) == "0 φωτογραφίες"
        assert ntr("{n} photo", "{n} photos", 1500) == "1.500 φωτογραφίες"
        assert tr("{videos} and {photos}", videos="2 βίντεο", photos="1 φωτογραφία") == "2 βίντεο και 1 φωτογραφία"


def test_a_count_picks_the_french_form() -> None:
    with language_in_use("fr"):
        assert tr("Found {files}.", n=1, files="1 vidéo") == "1 vidéo trouvée."
        assert tr("Found {files}.", n=2, files="2 vidéos") == "2 vidéos trouvées."
        assert ntr("{n} photo", "{n} photos", 0) == "0 photo"  # French counts 0 as it counts 1
        assert ntr("{n} new video", "{n} new videos", 1500) == "1\u202f500 nouvelles vidéos"
        assert tr("{n} failed (hover over it to see why)", n=2) == "2 fichiers ont échoué (survolez-les pour voir pourquoi)"


def test_a_message_can_be_in_a_language_not_in_use() -> None:
    text = "Premo will be in English the next time you open it."
    assert translations.tr_in("el", text) == "Το Premo θα είναι στα ελληνικά την επόμενη φορά που θα το ανοίξετε."
    assert translations.tr_in("fr", text).startswith("Premo sera en français")
    assert translations.tr_in("en", text) == text
    assert tr(text) == text


def test_marking_text_leaves_it_as_it_is() -> None:
    assert N_("Recycle Bin") == "Recycle Bin"


# ---------------------------------------------------------------- the window


@contextmanager
def app_in(language: str):
    """The app as main() sets it up for a language, and back to English after."""
    qapp = QApplication.instance() or QApplication([])
    locale = QLocale()
    installed = app_module.use_language(qapp, language)
    try:
        yield qapp
    finally:
        for translator in installed:
            qapp.removeTranslator(translator)
        translations.set_language("en")
        QLocale.setDefault(locale)


@contextmanager
def window_in(language: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    settings_file = str(tmp_path / "settings.ini")  # never the real settings
    monkeypatch.setattr(app_module, "QSettings", lambda *_: QSettings(settings_file, QSettings.Format.IniFormat))
    with app_in(language) as qapp:
        win = app_module.MainWindow(compress_mp4.resolve_ffmpeg_binary(), [])
        win.resize(1280, 860)
        win.show()
        qapp.processEvents()
        try:
            yield win
        finally:
            win.closing.set()
            win.scanner.shutdown(wait=True)
            win.pool.shutdown(wait=True)
            win.close()
            win.deleteLater()
            qapp.processEvents()


def shown_texts(win: QWidget) -> set[str]:
    """The words on the window's widgets, in its menus and combo boxes, and in their tooltips."""
    texts = set()
    for widget in [win, *win.findChildren(QWidget)]:
        texts.add(widget.toolTip())
        if isinstance(widget, (QLabel, QAbstractButton)):
            texts.add(widget.text())
        if isinstance(widget, QComboBox):
            for row in range(widget.count()):
                texts.add(widget.itemText(row))
                texts.add(widget.itemData(row, Qt.ItemDataRole.ToolTipRole) or "")
        for action in widget.actions():
            texts.update((action.text(), action.toolTip()))
        if isinstance(widget, QAbstractItemView) and (model := widget.model()) is not None:
            for column in range(model.columnCount()):
                for role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
                    texts.add(model.headerData(column, Qt.Orientation.Horizontal, role) or "")
    return texts - {""}


@pytest.mark.parametrize("language", CATALOGS)
def test_the_window_shows_no_english(language: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    catalog = translations.catalog(language)
    with window_in(language, tmp_path, monkeypatch) as win:
        english = {text for text in shown_texts(win) if text in catalog and text not in forms(catalog[text])}
        assert english == set()
        assert win.btn_start.text() == catalog["Start"]
        assert win.btn_language.text() == tr("Language: {language}", language=translations.LANGUAGES[language])


@pytest.fixture
def system_font():
    """The font the window has on the system, to measure words with.

    Qt's offscreen platform has no fonts of its own on Windows, so this gives it the one Windows has
    for apps. On Linux, it has the system's.
    """
    qapp = QApplication.instance() or QApplication([])
    before = qapp.font()
    if sys.platform == "win32":
        loaded = QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "segoeui.ttf"))
        families = QFontDatabase.applicationFontFamilies(loaded)
        if not families:
            pytest.skip("there's no Segoe UI to measure with")
        qapp.setFont(QFont(families[0], 9))
    yield
    qapp.setFont(before)


@pytest.mark.parametrize("language", ["en", *CATALOGS])
def test_the_settings_fit_their_card(language: str, system_font, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Check boxes and radio buttons don't wrap their words: a long one would be cut off at the card's edge."""
    with window_in(language, tmp_path, monkeypatch) as win:
        scroll = win.settings_card.findChild(QScrollArea, "settingsScroll")
        body = win.settings_card.findChild(QWidget, "settingsBody")
        widest = max(
            (widget for widget in body.findChildren(QAbstractButton) if widget.isVisibleTo(win)),
            key=lambda widget: widget.minimumSizeHint().width(),
        )
        assert body.minimumSizeHint().width() <= scroll.viewport().width(), f"widest: {widest.text()!r}"


@pytest.mark.parametrize("language, yes, no", [("en", "&Yes", "&No"), ("el", "&Ναι", "Ό&χι"), ("fr", "&Oui", "&Non")])
def test_qts_own_buttons_are_in_the_language(language: str, yes: str, no: str) -> None:
    with app_in(language):
        buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        box = QMessageBox(QMessageBox.Icon.Question, "", "", buttons)
        assert box.button(QMessageBox.StandardButton.Yes).text() == yes
        assert box.button(QMessageBox.StandardButton.No).text() == no
        box.deleteLater()


def test_the_language_menu_keeps_the_choice_for_next_time(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(translations, "system_language", lambda: "el")
    said = []
    monkeypatch.setattr(app_module.QMessageBox, "information", lambda parent, title, text: said.append(text))
    with window_in("en", tmp_path, monkeypatch) as win:
        assert list(win.language_actions) == [translations.SYSTEM, "en", "el", "fr"]
        assert win.language_actions[translations.SYSTEM].text() == "System (Ελληνικά)"
        assert win.language_actions[translations.SYSTEM].isChecked()
        assert win.btn_language.text() == "Language: English"

        win.language_actions["fr"].trigger()
        assert win.settings.value("language") == "fr"
        assert win.language_actions["fr"].isChecked()
        assert said == ["Premo sera en français la prochaine fois que vous l'ouvrirez."]

        win.language_actions["en"].trigger()  # the language in use: nothing to say
        assert win.settings.value("language") == "en"
        win.language_actions[translations.SYSTEM].trigger()
        assert win.settings.value("language") == translations.SYSTEM
        assert len(said) == 2 and said[1].endswith("θα το ανοίξετε.")
        assert win.btn_language.text() == "Language: English"  # until the app opens again

    with window_in("en", tmp_path, monkeypatch) as reopened:
        assert reopened.language_actions[translations.SYSTEM].isChecked()
