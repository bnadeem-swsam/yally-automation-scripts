"""Login page object. Selectors come from config (web.selectors.login)."""
from playwright.sync_api import expect

from pages.base_page import BasePage
from utils.logger import get_logger

log = get_logger(__name__)


class LoginPage(BasePage):
    def open(self, login_path: str = "/login") -> "LoginPage":
        self.goto(login_path)
        return self

    def login(self, email: str, password: str) -> None:
        log.info("UI login as %s", email)
        self.fill(self.sel["email"], email)
        self.fill(self.sel["password"], password)
        self.click(self.sel["submit"])

    def wait_until_logged_in(self, timeout_ms: int = 15000) -> None:
        """Block until the post-login marker is visible (proves auth worked)."""
        marker = self.sel.get("logged_in_marker")
        if marker:
            expect(self.page.locator(marker)).to_be_visible(timeout=timeout_ms)
