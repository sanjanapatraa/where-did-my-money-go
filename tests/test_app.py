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
