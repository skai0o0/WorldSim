import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
LOCAL = "http://127.0.0.1:8765/v1"
PUBLIC = "https://inference.skai0o0.id.vn/v1"
MODEL = "google/gemma-4-26B-A4B-it"


def database_url(test=False):
    name = "worldsim_test" if test else "worldsim"
    override = os.getenv("WORLDSIM_TEST_DATABASE_URL" if test else "WORLDSIM_DATABASE_URL")
    if override:
        from sqlalchemy.engine import make_url

        url = make_url(override)
        if url.get_backend_name() != "postgresql" or (test and url.database != name):
            raise ValueError("Expected PostgreSQL and an isolated worldsim_test database for tests")
        return url.set(drivername="postgresql+psycopg")
    return URL.create(
        "postgresql+psycopg",
        username="worldsim",
        password=(ROOT / ".local/db-password").read_text().strip(),
        host="127.0.0.1",
        port=55487,
        database=name,
    )


HOSTED = {
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "/models"),
    "venice": ("https://api.venice.ai/api/v1", "VENICE_API_KEY", "/models?type=text"),
    "google_ai_studio": (
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "GEMINI_API_KEY",
        None,
    ),
}
TEMPLATES = {
    "gemma4_template": ("off", "on", "default"),
    "qwen4_template": ("default", "off", "low", "high", "xhigh"),
    "deepseek_native": ("default", "off", "low", "high", "max"),
    "compatible": ("default",),
}


def approved_owner_bases() -> set[str]:
    allowed = {LOCAL, PUBLIC}
    if configured := os.getenv("WORLDSIM_INFERENCE_BASE_URL", "").strip().rstrip("/"):
        allowed.add(configured)
    for extra in os.getenv("WORLDSIM_OWNER_ALLOWED_URLS", "").split(","):
        if clean := extra.strip().rstrip("/"):
            allowed.add(clean)
    return allowed


@dataclass(frozen=True)
class Settings:
    """Immutable backend route. Only the profile projection may leave the server."""

    key: str = field(repr=False)
    base: str = LOCAL
    model: str = MODEL

    id: str = "owner_chat"
    endpoint: str = "owner_inference"
    codec: str = "gemma4_template"
    modes: tuple[str, ...] = TEMPLATES["gemma4_template"]
    reasoning: str = "off"
    budget: int | None = None
    max_tokens: int = 512
    allow_adult: bool | None = None
    tasks: tuple[str, ...] = ("chat", "writer", "logic", "decision")

    @property
    def allows_adult(self) -> bool:
        return (
            self.allow_adult
            if self.allow_adult is not None
            else self.endpoint in ("owner_inference", "custom")
        )

    def __post_init__(self):
        url = urlsplit(self.base)
        if self.endpoint == "owner_inference" and self.base not in approved_owner_bases():
            raise ValueError("Unapproved owner inference address")
        if self.endpoint in HOSTED and self.base != HOSTED[self.endpoint][0]:
            raise ValueError("Hosted credentials require the original API root")
        if not url.hostname or url.username is not None or url.query or url.fragment:
            raise ValueError("Invalid API root")
        if url.scheme != "https" and not (
            url.scheme == "http" and url.hostname in {"127.0.0.1", "::1", "localhost"}
        ):
            raise ValueError("Use HTTPS for remote inference")
        if self.reasoning not in self.modes:
            raise ValueError("Unsupported reasoning setting")
        if self.codec in TEMPLATES and not set(self.modes).issubset(TEMPLATES[self.codec]):
            raise ValueError("Unsupported template controls")
        if not 64 <= self.max_tokens <= 4096:
            raise ValueError("Invalid output limit")
        if self.reasoning == "budget":
            if self.budget is None or not 1 <= self.budget <= self.max_tokens - 64:
                raise ValueError("Leave space for the public answer")
        elif self.budget is not None:
            raise ValueError("Unexpected reasoning budget")

    @classmethod
    def load(cls):
        model = os.getenv("WORLDSIM_INFERENCE_MODEL") or MODEL
        codec = os.getenv("WORLDSIM_INFERENCE_CODEC") or (
            "gemma4_template" if model == MODEL else "compatible"
        )
        modes = TEMPLATES[codec]
        return cls(
            os.getenv("WORLDSIM_INFERENCE_API_KEY", "").strip(),
            os.getenv("WORLDSIM_INFERENCE_BASE_URL", LOCAL).rstrip("/"),
            model,
            codec=codec,
            modes=modes,
            reasoning=modes[0],
        )

    @property
    def profile(self):
        return {
            "id": self.id,
            "endpoint": self.endpoint,
            "model": self.model,
            "location": "loopback"
            if urlsplit(self.base).hostname in {"127.0.0.1", "::1", "localhost"}
            else "remote",
            "configured": bool(self.key),
            "max_tokens": self.max_tokens,
            "codec": self.codec,
            "modes": self.modes,
            "reasoning": self.reasoning,
            "budget": self.budget,
            "thinking": None if self.reasoning == "default" else self.reasoning != "off",
        }
