"""Common page-object behaviour shared by all pages."""
from playwright.sync_api import Page

from utils.logger import get_logger

log = get_logger(__name__)


class BasePage:
    def __init__(self, page: Page, base_url: str, selectors: dict):
        self.page = page
        self.base_url = (base_url or "").rstrip("/")
        self.sel = selectors or {}

    def goto(self, path: str = "") -> None:
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        log.info("navigate -> %s", url)
        self.page.goto(url)

    def fill(self, selector: str, value: str) -> None:
        self.page.fill(selector, value)

    def click(self, selector: str) -> None:
        self.page.click(selector)

    def text_of(self, selector: str) -> str:
        return self.page.text_content(selector) or ""

    def is_visible(self, selector: str) -> bool:
        return self.page.is_visible(selector)
