"""AI chat page object. Drives the multi-turn conversation in the browser."""
from pages.base_page import BasePage
from utils.logger import get_logger

log = get_logger(__name__)


class ChatPage(BasePage):
    def send(self, message: str) -> None:
        log.info("UI chat <- %r", message)
        self.fill(self.sel["input"], message)
        self.click(self.sel["send"])

    def message_count(self) -> int:
        return self.page.locator(self.sel["messages"]).count()

    def last_reply(self, timeout_ms: int = 15000) -> str:
        """Return the text of the latest AI message bubble.

        Waits for at least one message to be present so we don't read too early.
        """
        locator = self.page.locator(self.sel["messages"])
        locator.last.wait_for(timeout=timeout_ms)
        return locator.last.text_content() or ""

    def wait_for_new_reply(self, previous_count: int, timeout_ms: int = 20000) -> str:
        """Wait until a new AI bubble appears beyond previous_count, return it."""
        self.page.wait_for_function(
            "([sel, n]) => document.querySelectorAll(sel).length > n",
            arg=[self.sel["messages"], previous_count],
            timeout=timeout_ms,
        )
        return self.last_reply(timeout_ms=timeout_ms)
