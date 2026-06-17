"""Shared Pytest fixtures.

Scope summary:
  config      - session: loaded once
  api_client  - session: one authenticated HTTP client (logs in once)
  db_client   - session: one DB engine, disposed at the end
  ai_session  - function: a fresh conversation per test (isolation)
"""
import pytest

from core.config import load_config
from core.api_client import ApiClient
from core.auth import login
from core.ai_session import AiSession
from core.db_client import DbClient
from pages.login_page import LoginPage
from pages.chat_page import ChatPage
from utils.env_checks import is_api_configured, is_web_configured, writes_allowed


@pytest.fixture(scope="session")
def config() -> dict:
    return load_config()


@pytest.fixture(scope="session")
def auth_context(config):
    """Log in ONCE via the real Account/api/login endpoint; reuse for the run."""
    if not is_api_configured(config):
        pytest.skip(
            "API not configured: set LOGIN_USERNAME/LOGIN_PASSWORD in .env and "
            "auth_base_url/api_base_url for the active YALLE_ENV."
        )
    return login(
        config["auth_base_url"],
        config["auth"],
        config["credentials"],
        tenant_id=config.get("tenant_id"),
        timeout=config["timeouts"].get("request_seconds", 30),
        env=config["env"],
    )


@pytest.fixture(scope="session")
def api_client(config, auth_context):
    """Authenticated HTTP client against the Core API (token + tenant + session)."""
    client = ApiClient(
        base_url=config["api_base_url"],
        timeout=config["timeouts"].get("request_seconds", 30),
        auth_cfg=config["auth"],
    )
    client.set_auth(auth_context)
    return client


@pytest.fixture
def require_writes(config):
    """Skip a test unless writes are explicitly enabled (YALLE_ALLOW_WRITES).

    Guards AI chat (cost + creates conversations) and calendar writes so they
    can never run by accident — especially against the prod account.
    """
    if not writes_allowed(config):
        pytest.skip(
            f"Write/AI test skipped on env '{config['env']}' "
            "(set YALLE_ALLOW_WRITES=true to enable; avoid on prod)."
        )


@pytest.fixture(scope="session")
def db_client(config):
    client = DbClient(config["db"])
    yield client
    client.dispose()


@pytest.fixture
def ai_session(api_client, config, require_writes) -> AiSession:
    """A fresh AI conversation per test. Requires writes to be enabled."""
    return AiSession(api_client, config["ai"])


# --------------------------------------------------------------------------
# Browser UI (Playwright) fixtures
# --------------------------------------------------------------------------
@pytest.fixture(scope="session")
def _playwright():
    # Imported lazily so non-UI runs don't require playwright to be installed.
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        yield pw


@pytest.fixture(scope="session")
def ui_browser(_playwright, config):
    """Launch the configured browser once per session."""
    web = config["web"]
    browser_type = getattr(_playwright, web.get("browser", "chromium"))
    browser = browser_type.launch(
        headless=web.get("headless", True),
        slow_mo=web.get("slow_mo_ms", 0),
    )
    yield browser
    browser.close()


@pytest.fixture
def ui_page(ui_browser, config):
    """A fresh browser tab (isolated context) per test."""
    web = config["web"]
    context = ui_browser.new_context(viewport=web.get("viewport"))
    context.set_default_navigation_timeout(web.get("nav_timeout_ms", 30000))
    context.set_default_timeout(web.get("action_timeout_ms", 15000))
    page = context.new_page()
    yield page
    context.close()


@pytest.fixture
def login_page(ui_page, config) -> LoginPage:
    return LoginPage(
        ui_page, config["web_base_url"], config["web"]["selectors"]["login"]
    )


@pytest.fixture
def chat_page(ui_page, config) -> ChatPage:
    # Shares the same browser tab as login_page within a test.
    return ChatPage(
        ui_page, config["web_base_url"], config["web"]["selectors"]["chat"]
    )


@pytest.fixture
def logged_in_chat(login_page, chat_page, config, require_writes) -> ChatPage:
    """Perform a UI login and hand back the chat page, ready to converse.

    Driving the chat sends real AI messages, so this requires writes enabled.
    """
    if not is_web_configured(config):
        pytest.skip(
            "UI not configured: set web_base_url in environments.yaml and "
            "LOGIN_USERNAME/LOGIN_PASSWORD in .env, and confirm selectors."
        )
    web = config["web"]
    login_page.open(web.get("login_path", "/login"))
    login_page.login(
        config["credentials"]["username"], config["credentials"]["password"]
    )
    login_page.wait_until_logged_in(web.get("action_timeout_ms", 15000))
    return chat_page
