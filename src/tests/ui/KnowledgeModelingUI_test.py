import importlib.resources
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import MagicMock

from IPython.display import HTML
from playwright.sync_api import Page, expect
from rdflib import Graph, Namespace

from karibdis.KnowledgeImporter import (
    KnowledgeImporter, TextualImporter, SimpleEventLogImporter,
    ExistingOntologyImporter, read_event_log,
)
from karibdis.ProcessKnowledgeGraph import ProcessKnowledgeGraph
from karibdis.ui.KnowledgeModelingUI import (
    KnowledgeModelingUI, DiscoveryUI, ExistingOntologyExtractionUI,
    QueryView, AlignmentUI, ValidationView,
)
from karibdis.ui.ui_util import TextEditor
from .ui_test_utils import display_with_toasts, assert_error_handled

modeling_ui = import_module("karibdis.ui.KnowledgeModelingUI")
ui_util = import_module("karibdis.ui.ui_util")

DATA = importlib.resources.files("tests").joinpath("data")
EX = Namespace("http://example.org/modeling_test/")
IMPORT_TIMEOUT = 30000
ERROR = "Intentional test error"


def _raise_error(*args, **kwargs):
    raise RuntimeError(ERROR)


def _execute(executable):
    return executable()


def _ignore(*args, **kwargs):
    pass


def _upload(page: Page, button_name, path):
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name=button_name).click()
    chooser.value.set_files(str(path))


def _open_text_import(page: Page, monkeypatch):
    pkg = ProcessKnowledgeGraph()

    importer = TextualImporter(pkg, llm=object())
    monkeypatch.setattr(modeling_ui, "TextualImporter", lambda pkg: importer)
    display_with_toasts(KnowledgeModelingUI(pkg))
    page.get_by_role("button", name="Text", exact=True).click()
    expect(page.get_by_role("button", name="Load Rules", exact=True)).to_be_visible()
    return importer


def _open_discovery():
    importer = SimpleEventLogImporter(ProcessKnowledgeGraph())
    log = read_event_log(DATA.joinpath("repair_log.csv"))
    display_with_toasts(DiscoveryUI(importer, log, _execute))
    return importer


def _open_ontology():
    importer = ExistingOntologyImporter(ProcessKnowledgeGraph())
    display_with_toasts(ExistingOntologyExtractionUI(importer, _ignore, _execute, _execute))


def _graph():
    graph = Graph()
    graph.add((EX.A, EX.relatedTo, EX.B))
    return graph


def _fail_state_update(monkeypatch, initial_value, rejected_value):
  
    original = modeling_ui.reacton.use_state
    armed = False

    def use_state(initial, *args, **kwargs):
        value, setter = original(initial, *args, **kwargs)
        if initial is not initial_value:
            return value, setter

        def set_value(new_value):
            nonlocal armed
            if armed and new_value is rejected_value:
                armed = False
                raise RuntimeError(ERROR)
            return setter(new_value)

        return value, set_value

    def arm():
        nonlocal armed
        armed = True

    monkeypatch.setattr(modeling_ui, "reacton", SimpleNamespace(use_state=use_state))
    return arm


class TestErrorHandling:
    def test_importer_initialization_shows_error(self, solara_test, page_session: Page, monkeypatch):
        display_with_toasts(KnowledgeModelingUI(ProcessKnowledgeGraph()))
        text = page_session.get_by_role("button", name="Text", exact=True)
        event_log = page_session.get_by_role("button", name="Event Log", exact=True)
        ontology = page_session.get_by_role("button", name="Existing Ontology", exact=True)

        def trigger_error():
            monkeypatch.setattr(modeling_ui, "TextualImporter", _raise_error)
            text.click()

        assert_error_handled(
            page_session, trigger_error,
            f"Could not initialize importer from Text: {ERROR}",
            [text, event_log, ontology]
        )

    def test_cancel_knowledge_import_shows_error(self, solara_test, page_session: Page, monkeypatch):
        # terminate() first calls set_count(0). Fail before changing the view.
        arm = _fail_state_update(monkeypatch, initial_value=0, rejected_value=0)
        display_with_toasts(KnowledgeModelingUI(ProcessKnowledgeGraph()))
        page_session.get_by_role("button", name="Event Log", exact=True).click()
        upload = page_session.get_by_role("button", name="Upload Event Log File")
        cancel = page_session.get_by_role("button", name="Cancel Knowledge Import")

        def trigger_error():
            arm()
            cancel.click()

        assert_error_handled(
            page_session, trigger_error,
            f"Could not cancel knowledge import: {ERROR}", [upload, cancel]
        )

    def test_load_entities_shows_error(self, solara_test, page_session: Page, monkeypatch):
        importer = _open_text_import(page_session, monkeypatch)
        entities = page_session.get_by_role("button", name="Load Entities")
        rules = page_session.get_by_role("button", name="Load Rules")
        cancel = page_session.get_by_role("button", name="Cancel Knowledge Import")

        def trigger_error():
            monkeypatch.setattr(importer, "import_content_from_statement", _raise_error)
            entities.click()

        assert_error_handled(
            page_session, trigger_error,
            f"Could not load entities: {ERROR}", [entities, rules, cancel]
        )
        expect(page_session.get_by_text("PROCESSING", exact=True)).not_to_be_visible()

    def test_load_rules_shows_error(self, solara_test, page_session: Page, monkeypatch):
        importer = _open_text_import(page_session, monkeypatch)
        entities = page_session.get_by_role("button", name="Load Entities")
        rules = page_session.get_by_role("button", name="Load Rules")

        def trigger_error():
            monkeypatch.setattr(importer, "import_rules_from_statement", _raise_error)
            rules.click()

        assert_error_handled(
            page_session, trigger_error,
            f"Could not load rules: {ERROR}", [entities, rules]
        )

    # "Could not read event log" is covered by EventLogImportUI_test.py::test_unreadable_csv_shows_error.

    def test_upload_event_log_shows_error(self, solara_test, page_session: Page, monkeypatch):
        display_with_toasts(KnowledgeModelingUI(ProcessKnowledgeGraph()))
        page_session.get_by_role("button", name="Event Log", exact=True).click()
        upload = page_session.get_by_role("button", name="Upload Event Log File")
        cancel = page_session.get_by_role("button", name="Cancel Knowledge Import")

        def trigger_error():
            monkeypatch.setattr(modeling_ui, "open", _raise_error, raising=False)
            _upload(page_session, "Upload Event Log File", DATA.joinpath("repair_log.csv"))

        assert_error_handled(
            page_session, trigger_error,
            f"Could not upload event log: {ERROR}", [upload, cancel]
        )
        expect(page_session.get_by_text("Upload Event Log to be Extracted From")).to_be_visible()

    def test_discover_constraints_shows_error(self, solara_test, page_session: Page, monkeypatch):
        importer = _open_discovery()
        discover = page_session.get_by_role("button", name="Discover", exact=True)
        templates = page_session.locator(".v-select")

        def trigger_error():
            monkeypatch.setattr(importer, "discover_declare", _raise_error)
            discover.click()

        assert_error_handled(
            page_session, trigger_error,
            f"Could not discover constraints: {ERROR}", [discover, templates]
        )

    def test_load_constraints_shows_error(self, solara_test, page_session: Page, monkeypatch):
        importer = _open_discovery()
        page_session.get_by_role("button", name="Discover", exact=True).click()
        load = page_session.get_by_role("button", name="Load Constraints")
        adapt = page_session.get_by_role("button", name="Adapt Parameters")
        expect(load).to_be_visible(timeout=IMPORT_TIMEOUT)

        def trigger_error():
            monkeypatch.setattr(importer, "import_declare", _raise_error)
            load.click()

        assert_error_handled(
            page_session, trigger_error,
            f"Could not load constraints: {ERROR}", [load, adapt]
        )

    def test_adapt_parameters_shows_error(self, solara_test, page_session: Page, monkeypatch):
        arm = _fail_state_update(monkeypatch, initial_value=None, rejected_value=None)
        _open_discovery()
        page_session.get_by_role("button", name="Discover", exact=True).click()
        load = page_session.get_by_role("button", name="Load Constraints")
        adapt = page_session.get_by_role("button", name="Adapt Parameters")
        expect(load).to_be_visible(timeout=IMPORT_TIMEOUT)

        def trigger_error():
            arm()
            adapt.click()

        assert_error_handled(
            page_session, trigger_error,
            f"Could not adapt parameters: {ERROR}", [load, adapt]
        )

    def test_upload_ontology_shows_error(self, solara_test, page_session: Page, tmp_path):
        invalid = tmp_path / "invalid.ttl"
        invalid.write_text("This is not valid Turtle.", encoding="utf-8")
        _open_ontology()
        upload = page_session.get_by_role("button", name="Upload Ontology File")
        url = page_session.get_by_role("button", name="Load from URL", exact=True)

        assert_error_handled(
            page_session,
            lambda: _upload(page_session, "Upload Ontology File", invalid),
            "Could not upload ontology:", [upload, url]
        )

    def test_open_url_form_shows_error(self, solara_test, page_session: Page, monkeypatch):
        arm = _fail_state_update(monkeypatch, initial_value=False, rejected_value=True)
        _open_ontology()
        upload = page_session.get_by_role("button", name="Upload Ontology File")
        url = page_session.get_by_role("button", name="Load from URL", exact=True)

        def trigger_error():
            arm()
            url.click()

        assert_error_handled(
            page_session, trigger_error,
            f"Could not load ontology from URL: {ERROR}", [upload, url]
        )

    def test_load_ontology_from_url_shows_error(self, solara_test, page_session: Page, tmp_path):
        _open_ontology()
        page_session.get_by_role("button", name="Load from URL", exact=True).click()
        url = page_session.get_by_placeholder("Ontology URL:")
        load = page_session.get_by_role("button", name="Load", exact=True)
        missing = (tmp_path / "missing.ttl").as_uri()
        url.fill(missing)

        assert_error_handled(
            page_session, load.click,
            "Could not load ontology from this URL:", [url, load]
        )

    def test_load_data_shows_error(self, solara_test, page_session: Page):
        display_with_toasts(QueryView(_graph(), _execute, callback_accept=_raise_error))
        page_session.get_by_role("button", name="Test Query").click()
        load = page_session.get_by_role("button", name="Load Data")
        query = page_session.locator("textarea:visible")

        assert_error_handled(
            page_session, load.click,
            f"Could not load data: {ERROR}", [load, query]
        )

    def test_test_query_shows_error(self, solara_test, page_session: Page, monkeypatch):
        graph = _graph()
        display_with_toasts(QueryView(graph, _execute))
        test_query = page_session.get_by_role("button", name="Test Query")
        query = page_session.locator("textarea:visible")

        def trigger_error():
            result = MagicMock()
            result.__len__.side_effect = RuntimeError(ERROR)
            monkeypatch.setattr(graph, "query", lambda *args, **kwargs: result)
            test_query.click()

        assert_error_handled(
            page_session, trigger_error,
            f"Could not test query: {ERROR}", [test_query, query]
        )

    def test_automated_alignment_shows_error(self, solara_test, page_session: Page, monkeypatch):
        importer = KnowledgeImporter(ProcessKnowledgeGraph())
        display_with_toasts(AlignmentUI(importer, _ignore, _execute))
        align = page_session.get_by_role("button", name="Automated Alignment")
        accept = page_session.get_by_role("button", name="Accept", exact=True)

        def trigger_error():
            monkeypatch.setattr(importer, "determine_alignment", _raise_error)
            align.click()

        assert_error_handled(
            page_session, trigger_error,
            f"Error in determining alignment: {ERROR}", [align, accept]
        )

    def test_accept_knowledge_shows_error(self, solara_test, page_session: Page):
        importer = KnowledgeImporter(ProcessKnowledgeGraph())
        display_with_toasts(ValidationView(importer, _raise_error))
        accept = page_session.get_by_role("button", name="Accept", exact=True)
        edit = page_session.get_by_role("button", name="Edit", exact=True)

        assert_error_handled(
            page_session, accept.click,
            f"Unexpected error in accepting knowledge: {ERROR}", [accept, edit]
        )

    def test_visualize_knowledge_shows_error(self, solara_test, page_session: Page, monkeypatch):
        importer = KnowledgeImporter(ProcessKnowledgeGraph())
        importer.addition_graph.add((EX.A, EX.relatedTo, EX.B))
        monkeypatch.setattr(modeling_ui, "visualize_addition_graph", _raise_error)


        display_with_toasts(ValidationView(importer, _ignore))
        expect(page_session.locator(
            ".v-alert", has_text=f"Could not visualize imported knowledge: {ERROR}"
        )).to_be_visible()
        for name in ("Accept", "Edit"):
            button = page_session.get_by_role("button", name=name, exact=True)
            expect(button).to_be_visible()
            expect(button).to_be_enabled()


class TestSharedModelingUtilities:
    def test_accept_edit_shows_error(self, solara_test, page_session: Page):
        importer = KnowledgeImporter(ProcessKnowledgeGraph())
        display_with_toasts(TextEditor(importer, "", _ignore))
        text = page_session.locator("textarea:visible")
        accept = page_session.get_by_role("button", name="Accept Edit")
        cancel = page_session.get_by_role("button", name="Cancel Edit")
        text.fill("This is not valid Turtle.")

        assert_error_handled(
            page_session, accept.click,
            "Could not accept edit:", [accept, cancel, text]
        )

    def test_cancel_edit_shows_error(self, solara_test, page_session: Page):
        importer = KnowledgeImporter(ProcessKnowledgeGraph())
        display_with_toasts(TextEditor(importer, "", _raise_error))
        text = page_session.locator("textarea:visible")
        accept = page_session.get_by_role("button", name="Accept Edit")
        cancel = page_session.get_by_role("button", name="Cancel Edit")

        assert_error_handled(
            page_session, cancel.click,
            f"Could not cancel edit: {ERROR}", [accept, cancel, text]
        )

    def test_format_queries_shows_error(self, solara_test, page_session: Page, monkeypatch):
        importer = _open_text_import(page_session, monkeypatch)
        
        monkeypatch.setattr(importer, "import_rules_from_statement", _ignore)
        monkeypatch.setattr(ui_util, "Javascript", lambda source: HTML(""))
        rules = page_session.get_by_role("button", name="Load Rules")
        entities = page_session.get_by_role("button", name="Load Entities")
        rules.click()

        
        textareas = page_session.locator("textarea:visible")
        expect(textareas).to_have_count(2)
        bridge = textareas.nth(1)

        assert_error_handled(
            page_session, lambda: bridge.fill("not valid JSON"),
            "Could not format queries:", [rules, entities]
        )
