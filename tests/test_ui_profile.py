import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from mark_document.ui.main_window import MainWindow  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src" / "mark_document" / "assets"


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    yield application


@pytest.fixture
def window(app):
    win = MainWindow()
    yield win
    win.close()


def _set_pair(window, pre: str, post: str) -> None:
    window.reference_pre_edit.setText(str(pre))
    window.reference_post_edit.setText(str(post))


def test_default_profile_is_auto(window):
    options = window._resolve_options(show_errors=False)
    assert options is not None
    assert options.page_mode == "auto"
    assert "autodetección" in window.profile_label.text()


def test_reference_pair_first_family(window):
    _set_pair(window, ASSETS / "example_pre.pdf", ASSETS / "example_post.pdf")
    options = window._resolve_options(show_errors=False)
    assert options is not None
    assert options.page_mode == "reference"
    assert round(options.band) == 144
    assert "144" in window.profile_label.text()
    assert "reference" in window.profile_label.text()


def test_reference_pair_second_family(window):
    _set_pair(
        window,
        ASSETS / "pre_second_document.pdf",
        ASSETS / "post_second_document.pdf",
    )
    options = window._resolve_options(show_errors=False)
    assert options is not None
    assert options.page_mode == "extend"
    assert round(options.band) == 72
    assert abs(options.stamp_right_margin - 92.041) < 0.01
    assert "extend" in window.profile_label.text()


def test_incomplete_pair_returns_none(window):
    _set_pair(window, ASSETS / "example_pre.pdf", "")
    assert window._resolve_options(show_errors=False) is None
    assert "incompleta" in window.profile_label.text().lower()


def test_invalid_pair_returns_none(window):
    _set_pair(window, ASSETS / "example_pre.pdf", ASSETS / "example_pre.pdf")
    assert window._resolve_options(show_errors=False) is None
    assert "inválida" in window.profile_label.text().lower()
