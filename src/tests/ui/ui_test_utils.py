import time
import reacton
from IPython.display import display
from ipywidgets import VBox
from playwright.sync_api import expect
from karibdis.ui.toast import ToastHost
from karibdis.KGProcessEngine import KGProcessEngine, Decision

def wait_for(assertion_statement, timeout=5.0, poll_interval=0.05):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            assertion_statement()
        except AssertionError:
            pass
        finally:
            time.sleep(poll_interval)
            # continue
    assertion_statement()  # one last try, will raise if it fails

# ==== REGRESSION TESTING ====

    
def display_with_toasts(component):
    toast_host = reacton.render_fixed(ToastHost())[0]
    root = reacton.render_fixed(component)[0]
    display(VBox([root, toast_host]))


def assert_error_handled(page, action, message, controls):
    for control in controls:
        expect(control).to_be_visible()
        expect(control).to_be_enabled()

    action()
    
   
    expect(page.locator('.v-alert', has_text=message)).to_be_visible()

    for control in controls:
        expect(control).to_be_visible()
        expect(control).to_be_enabled()
    

        