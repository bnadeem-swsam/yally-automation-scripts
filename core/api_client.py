"""Thin HTTP wrapper. Holds the token and attaches it to every request."""
import requests

from utils.logger import get_logger

log = get_logger(__name__)


class ApiClient:
    def __init__(self, base_url: str, timeout: int = 30, auth_cfg: dict | None = None):
        self.base_url = (base_url or "").rstrip("/")
        self.timeout = timeout
        self.auth_cfg = auth_cfg or {}
        self.session = requests.Session()
        self._token = None

    def set_token(self, token: str) -> None:
        self._token = token
        header_name = self.auth_cfg.get("header_name", "Authorization")
        prefix = self.auth_cfg.get("header_prefix", "Bearer ")
        self.session.headers[header_name] = f"{prefix}{token}"

    def set_auth(self, auth_context) -> None:
        """Apply token + tenant + session headers, matching the web client."""
        self.set_token(auth_context.token)
        if auth_context.tenant_id:
            self.session.headers["X-Tenant-Id"] = auth_context.tenant_id
        if auth_context.session_id:
            self.session.headers["Session-Id"] = auth_context.session_id
        self.session.headers["Accept-Language"] = self.auth_cfg.get("locale", "en")

    @property
    def token(self) -> str | None:
        return self._token

    def _url(self, path: str) -> str:
        return path if path.startswith("http") else f"{self.base_url}{path}"

    def request(self, method: str, path: str, **kwargs) -> requests.Response:
        url = self._url(path)
        kwargs.setdefault("timeout", self.timeout)
        log.info("%s %s", method.upper(), url)
        resp = self.session.request(method, url, **kwargs)
        log.info("-> %s (%s bytes)", resp.status_code, len(resp.content))
        return resp

    def get(self, path: str, **kwargs) -> requests.Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs) -> requests.Response:
        return self.request("POST", path, **kwargs)
