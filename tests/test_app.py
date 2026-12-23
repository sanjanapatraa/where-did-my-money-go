"""Render every page headlessly with both demo statements: no exceptions, real content."""
import pytest
from streamlit.testing.v1 import AppTest

PAGES = ["home", "dashboard", "merchants", "alerts", "forecast", "personality", "transactions", "model_lab",
         "data_page"]


@pytest.mark.parametrize("demo", ["india", "berka"])
@pytest.mark.parametrize("page", PAGES)
def test_page_renders(demo, page):
    src = f"""
import streamlit as st
from ui import pages, state
from ui.theme import inject_css
inject_css()
if "source" not in st.session_state:
    state.load_demo("{demo}")
pages.{page}()
"""
    at = AppTest.from_string(src, default_timeout=300).run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.markdown) > 0


def test_entrypoint_runs():
    at = AppTest.from_file("../app.py", default_timeout=300).run()
    assert not at.exception


def test_motion_layer_survives_streamlit_sanitiser():
    """Streamlit drops <script>/<style> whose text has "<" + letter or "/"; the motion layer must not."""
    from ui.fx import FX_CSS, FX_JS, _check
    assert _check(FX_CSS) and _check(FX_JS)
    import inspect, ui.fx
    assert "unsafe_allow_javascript=True" in inspect.getsource(ui.fx.install)
    from ui.fx_show import SHOW_CSS, SHOW_JS
    assert _check(SHOW_CSS) and _check(SHOW_JS)
    assert "fx_show.install()" in inspect.getsource(ui.fx.install)
    # calm mode is a class the script sets (OS setting or the switch), so the switch can override the OS
    assert "html.fx-calm" in FX_CSS and "wdmmg-motion" in FX_JS and "wdmmg-motion" in SHOW_JS


def test_kpi_sparkline_is_numbers_only():
    from ui.theme import sparkline
    svg = sparkline([3, 5, float("nan"), 4])
    assert svg.startswith("<svg") and "<script" not in svg and sparkline([1]) == ""
