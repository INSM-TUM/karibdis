import string
import pytest

from IPython.display import display
from playwright.sync_api import Page, expect
from rdflib import RDF, URIRef

from karibdis.KGProcessEngine import KGProcessEngine, Decision
from karibdis.ProcessKnowledgeGraph import ProcessKnowledgeGraph
from karibdis.ui.DecisionUI import DecisionBody, DecisionUI
from karibdis.utils import BASE_PROCESS_ONTOLOGY as BPO
from .ui_test_utils import wait_for, display_with_toasts, assert_error_handled



def test_select_right_option(solara_test, page_session: Page):
    engine = KGProcessEngine(ProcessKnowledgeGraph())
    for letter in list(string.ascii_uppercase)[:5]:
        engine.pkg.add((URIRef(f'http://example.org/Activity_{letter}'), RDF.type, BPO.Activity))
    engine.open_new_case()
    engine.deduce() # Creates new task
    decision = next(engine.open_decisions())
    display(DecisionBody(engine, decision, lambda : None))
    second_option = page_session.get_by_text('Activity').nth(2) # Take the third of five options
    activity = second_option.inner_text().split(' ')[0]
    second_botton = page_session.locator(f'button:below(:text("{activity}"))').first # Take the button below that option
    second_botton.click() 
    print(f'Selected activity: {activity}')
    def assert_correct_option_selected():
        assert (decision.bindings['task'], BPO.instanceOf, engine.pkg.namespace_manager.expand_curie(activity)) in engine.pkg

    wait_for(assert_correct_option_selected)

class TestErrorHandling:
    @pytest.mark.parametrize("operation, button_name, message", [
        ("open_new_case", "Open new case", "Could not open new case"),
        ("open_decisions", "Reload Decisions", "Could not reload Decisions"),
        ("get_top_k_results", "Reload Decisions", "Could not calculate decision scores"),
        ("handle_decision", "Confirm", "Could not confirm decision"),
        ("close_case", "Close Case", "Could not close case"),
    ])    
    def test_error_handling(self, solara_test, page_session: Page, monkeypatch, operation, button_name, message):
        engine = KGProcessEngine(ProcessKnowledgeGraph())
    
        engine.pkg.add((URIRef('http://example.org/Activity_A'), RDF.type, BPO.Activity))
        engine.open_new_case()
        engine.deduce()
    
        display_with_toasts(DecisionUI(engine))
    
        controls = [
            page_session.get_by_role('button', name="Open new case"),
            page_session.get_by_role('button', name="Reload Decisions"),
            page_session.get_by_role('button', name="Confirm"),
            page_session.get_by_role('button', name="Close Case"),
        ]
    
        button = page_session.get_by_role('button', name = button_name, exact=True)
    
        def trigger_error():
            target = Decision if operation == 'get_top_k_results' else engine
            original = getattr(target, operation)
            def fail(*args, **kwargs):
                monkeypatch.setattr(target, operation, original)
                raise RuntimeError("Intentional test error")
            monkeypatch.setattr(target, operation, fail)
            button.click()
    
        assert_error_handled(
            page_session, 
            trigger_error, 
            f'{message}: Intentional test error',
            controls
        )
    


    