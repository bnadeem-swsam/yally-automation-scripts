"""Manages a multi-turn AI conversation.

Holds the conversation/session id and the message history so each turn is
sent with the same context. Field names are driven by config/settings.yaml,
so this works regardless of the exact AI API shape.
"""
from dataclasses import dataclass, field

from core.config import dig
from utils.logger import get_logger

log = get_logger(__name__)


@dataclass
class Turn:
    role: str           # "user" or "ai"
    text: str
    raw: dict = field(default_factory=dict)


class AiSession:
    def __init__(self, api_client, ai_cfg: dict):
        self.api = api_client
        self.cfg = ai_cfg
        self.conversation_id = None
        self.history: list[Turn] = []

    def send(self, message: str) -> Turn:
        """Send one user message, return the AI's reply as a Turn."""
        chat_path = self.cfg.get("chat_path")
        payload = {self.cfg.get("message_field", "message"): message}

        # Include conversation id after the first turn so context is kept
        conv_field = self.cfg.get("conversation_id_field", "conversation_id")
        if self.conversation_id is not None:
            payload[conv_field] = self.conversation_id

        self.history.append(Turn("user", message))
        log.info("AI <- %r", message)

        resp = self.api.post(chat_path, json=payload)
        if resp.status_code >= 400:
            raise RuntimeError(f"AI chat failed: {resp.status_code} {resp.text[:300]}")
        body = resp.json()

        # Capture / refresh conversation id from the response
        resp_conv_field = self.cfg.get(
            "response_conversation_id_field", "conversation_id"
        )
        new_conv = dig(body, resp_conv_field)
        if new_conv is not None:
            self.conversation_id = new_conv

        reply_text = dig(body, self.cfg.get("reply_field", "reply"), default="")
        turn = Turn("ai", reply_text or "", raw=body)
        self.history.append(turn)
        log.info("AI -> %r", (reply_text or "")[:200])
        return turn

    @property
    def last_reply(self) -> str:
        for turn in reversed(self.history):
            if turn.role == "ai":
                return turn.text
        return ""
