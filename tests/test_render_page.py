"""``Catalog.render_page``: the GUI rendering six bricks used to copy.

The four rendering tests that ``/test-audit`` (2026-12-20) found duplicated in
each brick's ``test_gui_i18n.py`` live here once: an escaped apostrophe, the
toggle to the other language, an unknown language, the script's strings.
"""

from __future__ import annotations

import json
import sys

import os_helper as osh
from os_helper import gui

_TEMPLATE = (
    '<html lang="{{LANG}}"><a href="{{LANG_HREF}}" aria-label="{{LANG_ARIA}}">{{LANG_FLAG}}</a>'
    '<input placeholder="{{_("Search")}}"><script>const T = {{T_JSON}};</script>{{EXTRA}}</html>'
)


def _page(lang: str, **kwargs) -> str:
    return gui._catalog().render_page(_TEMPLATE, {"search": "Search"}, lang, **kwargs)


def test_the_toggle_points_at_the_other_language() -> None:
    page = _page("fr")
    assert '<html lang="fr">' in page
    assert 'href="/gui?lang=en"' in page and "🇬🇧" in page and 'aria-label="English version"' in page


def test_an_unknown_language_serves_the_default() -> None:
    assert _page("tlh") == _page(gui._catalog().default_language)


def test_the_script_strings_arrive_as_json() -> None:
    page = _page("en")
    table = json.loads(page.split("const T = ")[1].split(";</script>")[0])
    assert table == {"search": "Search"}


def test_a_translated_site_is_escaped_for_an_attribute() -> None:
    cat = gui._catalog()
    quote = cat.render_page('<i title="{{_("Run")}}">', {}, "en")
    assert '"' not in quote.split('title="')[1].rstrip('">')


def test_extra_fills_the_bricks_own_placeholders_before_the_json() -> None:
    page = _page("en", extra=lambda p, t: p.replace("{{EXTRA}}", t("Search")))
    assert page.endswith("Search</html>")


def test_console_never_refuses_a_character_switches_to_replace(monkeypatch) -> None:
    class Stream:
        errors = "strict"

        def reconfigure(self, errors: str) -> None:
            self.errors = errors

    out, err = Stream(), Stream()
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    osh.console_never_refuses_a_character()
    assert out.errors == err.errors == "replace"
