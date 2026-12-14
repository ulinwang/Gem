"""OpenAI-compatible endpoints, optional OS keyring and a per-run token ceiling."""

import hashlib
import json
import os
import time
from urllib.parse import urlsplit

import httpx
from cryptography.fernet import Fernet
from pydantic import BaseModel, Field, model_validator

from .storage import HOME, write


class Endpoint(BaseModel):
    url: str = Field("", max_length=600)
    model: str = Field("", max_length=200)
    key: str = Field("", max_length=3000)
    forget: bool = False

    @model_validator(mode="after")
    def validate_url(self):
        if not self.url and not self.model:
            return self
        u = urlsplit(self.url)
        if (
            not self.model.strip()
            or not u.hostname
            or u.username
            or u.password
            or u.query
            or u.fragment
            or (
                u.scheme != "https"
                and not (
                    u.scheme == "http"
                    and u.hostname in {"localhost", "127.0.0.1", "::1", "host.docker.internal"}
                )
            )
        ):
            raise ValueError("Use HTTPS or local HTTP, a model name and no inline credentials.")
        return self


class Settings(BaseModel):
    chat: Endpoint = Endpoint()
    embed: Endpoint = Endpoint()
    openalex: str = Field("", max_length=256)
    forget_openalex: bool = False


def cipher():
    keyfile = HOME / "machine.key"
    if not keyfile.exists():
        try:
            with keyfile.open("xb") as out:
                os.chmod(keyfile, 0o600)
                out.write(Fernet.generate_key())
        except FileExistsError:
            pass
    return Fernet(keyfile.read_bytes())


def config():
    path = HOME / "settings.json"
    val = json.loads(path.read_text()) if path.exists() else {}
    secret = val.pop("secrets", {})
    settings = Settings.model_validate(val)
    for name, entry in secret.items():
        if entry.startswith("os:"):
            import keyring

            key = keyring.get_password("gem-research", entry[3:])
            if not key:
                raise RuntimeError("Unable to unlock system credentials")
        else:
            key = cipher().decrypt(entry.encode()).decode()
        if name == "openalex":
            settings.openalex = key
        else:
            getattr(settings, name).key = key
    return settings


def public(s):
    return {
        k: dict(url=e.url, model=e.model, configured=bool(e.key))
        for k, e in [("chat", s.chat), ("embed", s.embed)]
    } | {"openalex_set": bool(s.openalex)}


def merge(s, old):
    for name in ("chat", "embed"):
        e = getattr(s, name)
        prev = getattr(old, name)
        # Never forward a stored credential to a newly entered base URL.
        if not e.key and not e.forget and e.url.rstrip("/") == prev.url.rstrip("/"):
            e.key = prev.key
    if not s.openalex and not s.forget_openalex:
        s.openalex = old.openalex
    return s


def persist(s):
    val = public(s)
    secret = {}
    for name, key in (("chat", s.chat.key), ("embed", s.embed.key), ("openalex", s.openalex)):
        slot = hashlib.sha256(str(HOME).encode()).hexdigest()[:16] + ":" + name
        try:
            import keyring

            if key:
                keyring.set_password("gem-research", slot, key)
                secret[name] = "os:" + slot
            elif keyring.get_password("gem-research", slot):
                keyring.delete_password("gem-research", slot)
        except Exception:
            if key:
                secret[name] = cipher().encrypt(key.encode()).decode()
    val["secrets"] = secret
    write(HOME / "settings.json", json.dumps(val).encode())


class ModelClient:
    def __init__(self, settings, budget, used=0, notify=lambda n: None):
        self.s = settings
        self.budget = budget
        self.used = used
        self.notify = notify

    def _send(self, e, path, payload):
        if not e.model or not e.url:
            raise RuntimeError("Model endpoint is not configured")
        prompt = payload.get("messages", payload.get("input"))
        approx = len(json.dumps(prompt, ensure_ascii=False).encode()) // 2 + payload.get("max_tokens", 0)
        if self.used + approx > self.budget:
            raise RuntimeError("Token budget reached · increase the run budget")
        for attempt in range(3):
            try:
                r = httpx.post(
                    e.url.rstrip("/") + "/" + path,
                    json=dict(payload, model=e.model),
                    headers={"Authorization": "Bearer " + e.key} if e.key else {},
                    timeout=120,
                    follow_redirects=False,
                )
                if r.is_success:
                    data = r.json()
                    count = (data.get("usage") or {}).get("total_tokens") or approx
                    self.used += int(count)
                    self.notify(self.used)
                    return data
                if r.status_code not in (429, 502, 503, 504):
                    raise RuntimeError(
                        f"{path} · HTTP {r.status_code} · check model, endpoint and API key"
                    )
            except httpx.HTTPError:
                pass
            time.sleep(2**attempt)
        raise RuntimeError("Model service unavailable · retry later")

    def chat(self, system, user):
        result = self._send(
            self.s.chat,
            "chat/completions",
            dict(
                messages=[dict(role="system", content=system), dict(role="user", content=user)],
                max_tokens=3200,
            ),
        )
        try:
            message = result["choices"][0]["message"]["content"]
            if not isinstance(message, str) or not message.strip():
                raise ValueError
            return message.strip()
        except (IndexError, KeyError, TypeError, ValueError):
            raise RuntimeError("Empty or invalid chat response") from None

    def embed(self, texts):
        import numpy as np

        data = self._send(self.s.embed, "embeddings", {"input": texts}).get("data", [])
        if sorted(item["index"] for item in data) != list(range(len(texts))):
            raise RuntimeError("Embedding batch mismatch")
        arr = np.array(
            [i["embedding"] for i in sorted(data, key=lambda item: item["index"])], dtype=np.float32
        )
        if arr.ndim != 2 or not np.isfinite(arr).all() or (np.linalg.norm(arr, axis=1) == 0).any():
            raise RuntimeError("Invalid embedding vectors")
        return arr

    def strategy(self, text):
        return self.chat(
            "Return only a concise English OpenAlex Boolean query. Use AND/OR, parentheses and quoted phrases. Preserve key concepts, expand synonyms. No markdown or explanations.",
            text,
        )[:2000]
