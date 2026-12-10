import time

import reacton
import reacton.ipywidgets as w
from IPython.display import display

import playwright.sync_api
from playwright.sync_api import Page, expect

from karibdis.Application import *
from .ui_test_utils import display_with_toasts, assert_error_handled

def test_app_runs(solara_test, page_session: Page):
    app = JupyterApplication()
    display(app.base_view())
    tablist = page_session.get_by_role('tablist')
    expect(tablist.get_by_text('Knowledge Modeling')).to_be_visible(timeout=10000)
    expect(tablist.get_by_text('Decisionmaking')).to_be_visible()
    expect(tablist.get_by_text('Task Execution')).to_be_visible()
    expect(tablist.get_by_text('Explore Graph')).to_be_visible() # TODO when running headed, is completely misplaced
    
def test_load_pkg_shows_error(solara_test, page_session: Page, tmp_path):
    system = KnowledgeGraphBPMS()
    invalid = tmp_path / "invalid.ttl"
    invalid.write_text("This is not valid Turtle.", encoding="utf-8")

    display_with_toasts(SystemActionsView(system))

    upload = page_session.get_by_role("button", name="Load PKG from Disk")
    reload = page_session.get_by_role("button", name="Reload Downloads")
    title = page_session.get_by_text("System Actions", exact=True)
    expect(title).to_be_visible()

    def trigger_error():
        with page_session.expect_file_chooser() as chooser:
            upload.click()
        chooser.value.set_files(str(invalid))

    assert_error_handled(
        page_session, trigger_error,
        "Could not load PKG:", [upload, reload]
    )
    expect(title).to_be_visible()
    
def test_reload_downloads_shows_error(solara_test, page_session: Page, monkeypatch):
    system = KnowledgeGraphBPMS()
    display_with_toasts(SystemActionsView(system))

    upload = page_session.get_by_role("button", name="Load PKG from Disk")
    reload = page_session.get_by_role("button", name="Reload Downloads")
    title = page_session.get_by_text("System Actions", exact=True)
    expect(title).to_be_visible()

    def trigger_error():
        original = system.pkg.serialize

        def fail(*args, **kwargs):
            monkeypatch.setattr(system.pkg, "serialize", original)
            raise RuntimeError("Intentional test error")

        monkeypatch.setattr(system.pkg, "serialize", fail)
        reload.click()

    assert_error_handled(
        page_session, trigger_error,
        "Could not reload downloads: Intentional test error",
        [upload, reload]
    )
    expect(title).to_be_visible()
