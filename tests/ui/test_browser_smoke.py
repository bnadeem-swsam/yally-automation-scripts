"""Browser-stack smoke test. Proves Playwright can launch a real browser and
interact with the DOM WITHOUT needing the Yalle site URL or credentials.
"""
import pytest


@pytest.mark.smoke
def test_browser_launches_and_renders(ui_page):
    # Load a self-contained page so no network/site is required.
    ui_page.set_content(
        "<html><body>"
        "<h1 id='title'>Yalle UI automation ready</h1>"
        "<input id='box'/>"
        "</body></html>"
    )
    assert ui_page.text_content("#title") == "Yalle UI automation ready"

    # Prove we can drive inputs the same way the real tests will.
    ui_page.fill("#box", "hello")
    assert ui_page.input_value("#box") == "hello"
