"""One small interface over local (Ollama) and cloud LLM providers."""

from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import httpx

from ..config import LLMSettings, get_api_key


@dataclass(frozen=True)
class Provider:
    key: str
    name: str
    kind: str  # "ollama" | "antigravity" | "openai" | "anthropic"
    base_url: str = ""
    models: list[str] = field(default_factory=list)
    needs_key: bool = True
    key_url: str = ""


PROVIDERS: dict[str, Provider] = {p.key: p for p in [
    Provider("ollama", "Ollama (local)", "ollama", "http://localhost:11434", needs_key=False),
    Provider(
        "antigravity",
        "Google Antigravity (Gemini 4)",
        "antigravity",
        "",
        [
            "gemini-4-carbon-high",
            "gemini-4-neon-high",
            "gemini-4-neon-xhigh",
            "gemini-4-hydrogen-medium",
            "gemini-4-hydrogen-low",
        ],
        needs_key=False,
    ),
    Provider("anthropic", "Anthropic Claude", "anthropic", "",
             ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"],
             key_url="https://console.anthropic.com/settings/keys"),
    Provider("openai", "OpenAI", "openai", "https://api.openai.com/v1",
             ["gpt-5", "gpt-5-mini"], key_url="https://platform.openai.com/api-keys"),
    Provider("gemini", "Google Gemini", "openai", "https://generativelanguage.googleapis.com/v1beta/openai/",
             ["gemini-2.5-pro", "gemini-2.5-flash"], key_url="https://aistudio.google.com/apikey"),
    Provider("mistral", "Mistral", "openai", "https://api.mistral.ai/v1",
             ["mistral-large-latest", "mistral-medium-latest"], key_url="https://console.mistral.ai/api-keys"),
    Provider("groq", "Groq", "openai", "https://api.groq.com/openai/v1",
             ["llama-3.3-70b-versatile"], key_url="https://console.groq.com/keys"),
    Provider("deepseek", "DeepSeek", "openai", "https://api.deepseek.com/v1",
             ["deepseek-chat", "deepseek-reasoner"], key_url="https://platform.deepseek.com/api_keys"),
    Provider("openrouter", "OpenRouter (any model)", "openai", "https://openrouter.ai/api/v1",
             ["openrouter/auto"], key_url="https://openrouter.ai/keys"),
    Provider("custom", "Custom (OpenAI-compatible)", "openai", "", [], needs_key=False),
]}

CLOUD_PROVIDERS = [k for k in PROVIDERS if k not in ("ollama", "antigravity")]

# Claude models that support the server-side refusal fallback.
_CLAUDE_FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-opus-5", "claude-fable-5-2",
                           "claude-fable-5-1"}


class LLMError(RuntimeError):
    pass


@dataclass
class ModelScan:
    """Result of checking which models an API key can actually call."""

    usable: list[str] = field(default_factory=list)
    unchecked: list[str] = field(default_factory=list)  # rate-limited, could not verify
    checked: int = 0  # number of candidate models looked at
    note: str = ""  # extra info for the user (e.g. OpenRouter free-only)


# Model ids that are not chat models (embeddings, audio, images, moderation, ...).
_NON_CHAT = {
    "openai": re.compile(r"embedding|whisper|tts|dall-e|gpt-image|image|moderation|realtime|audio|transcribe"
                         r"|search|davinci|babbage|computer-use|instruct|codex|sora", re.I),
    "gemini": re.compile(r"embedding|aqa|imagen|veo|tts|image|live|native-audio|lyria", re.I),
    "groq": re.compile(r"whisper|tts|playai|guard|orpheus", re.I),
}

# Parallel probes per provider (free tiers have tight per-second/minute limits).
_PROBE_CONCURRENCY = {"mistral": 1, "groq": 2, "gemini": 2}
_PROBE_RETRIES = 2


class Cancelled(RuntimeError):
    pass


def ollama_models(base_url: str = "http://localhost:11434", timeout: float = 2.0) -> list[str] | None:
    """Installed Ollama models, or None if Ollama isn't reachable."""
    try:
        r = httpx.get(base_url.rstrip("/") + "/api/tags", timeout=timeout)
        r.raise_for_status()
        return sorted(m["name"] for m in r.json().get("models", []))
    except Exception:
        return None


_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_SUBPROCESS_FLAGS: dict = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if sys.platform == "win32" else {}


def _sanitized_host_env() -> dict[str, str]:
    """Return a subprocess environment stripped of PyInstaller/AppImage overrides."""
    env = dict(os.environ)
    for ld_var in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH", "DYLD_FALLBACK_LIBRARY_PATH"):
        orig_var = f"{ld_var}_ORIG"
        if orig_var in env:
            if env[orig_var]:
                env[ld_var] = env[orig_var]
            else:
                env.pop(ld_var, None)
        elif ld_var in env:
            parts = [
                p for p in env[ld_var].split(os.pathsep)
                if p and "_MEI" not in p and "AppDir" not in p and "/usr/lib/cv-maker" not in p and ".app/Contents/" not in p
            ]
            if parts:
                env[ld_var] = os.pathsep.join(parts)
            else:
                env.pop(ld_var, None)
    for var in ("PYTHONHOME", "PYTHONPATH", "QT_PLUGIN_PATH", "QML2_IMPORT_PATH"):
        env.pop(var, None)

    extra_bins = [str(Path.home() / ".local" / "bin")]
    if sys.platform == "darwin":
        extra_bins.extend([
            str(Path.home() / ".antigravity" / "antigravity" / "bin"),
            "/Applications/Antigravity.app/Contents/Resources/app/bin",
            "/opt/homebrew/bin",
            "/usr/local/bin",
        ])
    elif sys.platform == "win32":
        local_app = env.get("LOCALAPPDATA")
        if local_app:
            extra_bins.append(str(Path(local_app) / "Programs" / "Antigravity" / "bin"))

    path_parts = env.get("PATH", "").split(os.pathsep) if env.get("PATH") else []
    for b in reversed(extra_bins):
        if b not in path_parts:
            path_parts.insert(0, b)
    if path_parts:
        env["PATH"] = os.pathsep.join(path_parts)
    return env


def agy_binary(custom_path: str = "") -> str | None:
    """Locate the Antigravity CLI (`agy`) binary on the host."""
    c = custom_path.strip()
    if c:
        p = Path(c).expanduser()
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
        found = shutil.which(c, path=_sanitized_host_env().get("PATH"))
        return found
    env_path = _sanitized_host_env().get("PATH")
    found = shutil.which("agy", path=env_path)
    if found:
        return found
    candidates = [Path.home() / ".local" / "bin" / "agy"]
    if sys.platform == "darwin":
        candidates.extend([
            Path.home() / ".antigravity" / "antigravity" / "bin" / "agy",
            Path("/Applications/Antigravity.app/Contents/Resources/app/bin/agy"),
            Path("/opt/homebrew/bin/agy"),
            Path("/usr/local/bin/agy"),
        ])
    elif sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            candidates.extend([
                Path(local_app) / "Programs" / "Antigravity" / "bin" / "agy.cmd",
                Path(local_app) / "Programs" / "Antigravity" / "bin" / "agy.exe",
            ])
    for cand in candidates:
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    return None


def agy_auth_status(binary: str | None = None, timeout: float = 10.0) -> tuple[bool, str]:
    """Return (is_authenticated, status_message) from `agy login --status`."""
    exe = binary or agy_binary()
    if not exe:
        return False, "Antigravity CLI (`agy`) not found. Install it or set its path."
    try:
        res = subprocess.run(
            [exe, "login", "--status"],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=_sanitized_host_env(),
            **_SUBPROCESS_FLAGS,
        )
        msg = (res.stdout or res.stderr or "").strip()
        if res.returncode == 0:
            return True, msg or "Signed in to Antigravity."
        return False, msg or "Not signed in. Run `agy login` in your terminal."
    except Exception as e:
        return False, f"Could not check Antigravity login: {e}"


def parse_agy_models_output(raw: str) -> list[dict[str, str]]:
    """Parse `agy models` stdout into [{'id': slug, 'name': label}, ...], Gemini 4 first."""
    cleaned = _ANSI_RE.sub("", raw or "")
    models: list[dict[str, str]] = []
    seen: set[str] = set()
    for seg in cleaned.replace("\r", "\n").splitlines():
        line = seg.strip()
        if not line or line.startswith(("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")):
            continue
        if "Fetching available models" in line:
            continue
        m = re.match(r"^([a-zA-Z0-9._-]+)\s{2,}(.+)$", line)
        if not m:
            continue
        slug, label = m.group(1).strip(), m.group(2).strip()
        if slug in seen:
            continue
        seen.add(slug)
        models.append({"id": slug, "name": f"{label} ({slug})"})
    gemini4 = [m for m in models if m["id"].startswith("gemini-4-")]
    others = [m for m in models if not m["id"].startswith("gemini-4-")]
    return gemini4 + others


def agy_models(binary: str | None = None, timeout: float = 15.0) -> list[dict[str, str]] | None:
    """Discover available Antigravity models, or None if `agy` is unavailable."""
    exe = binary or agy_binary()
    if not exe:
        return None
    try:
        res = subprocess.run(
            [exe, "models"],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=_sanitized_host_env(),
            **_SUBPROCESS_FLAGS,
        )
        if res.returncode != 0:
            return None
        return parse_agy_models_output(res.stdout)
    except Exception:
        return None


def agy_usage_summary(binary: str | None = None, timeout: float = 10.0) -> str:
    """Return a concise Gemini quota summary from `agy usage --output-format json`."""
    exe = binary or agy_binary()
    if not exe:
        return ""
    try:
        res = subprocess.run(
            [exe, "usage", "--output-format", "json"],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=_sanitized_host_env(),
            **_SUBPROCESS_FLAGS,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return ""
        data = json.loads(res.stdout)
        groups = ((data.get("command") or {}).get("data") or {}).get("groups") or []
        parts: list[str] = []
        for g in groups:
            gname = str(g.get("name") or "")
            if "gemini" not in gname.lower():
                continue
            buckets = g.get("buckets") or []
            b_strs: list[str] = []
            for b in buckets:
                bname = str(b.get("name") or "")
                pct = b.get("remaining_percent")
                if pct is None:
                    # Fallback: parse from response table if present
                    continue
                short = "5h" if "five" in bname.lower() or "5" in bname else ("weekly" if "week" in bname.lower() else bname)
                b_strs.append(f"{pct}% ({short})")
            if b_strs:
                parts.append(" · ".join(b_strs))
        if parts:
            return "Gemini 4 Quota: " + " | ".join(parts)
        resp_text = str(data.get("response") or "").strip()
        lines = [ln for ln in resp_text.splitlines() if "gemini" in ln.lower()]
        if lines:
            chunks = []
            for ln in lines:
                cols = ln.split("\t")
                if len(cols) >= 3:
                    short = "5h" if "five" in cols[1].lower() else ("weekly" if "week" in cols[1].lower() else cols[1])
                    chunks.append(f"{cols[2]} ({short})")
            if chunks:
                return "Gemini 4 Quota: " + " · ".join(chunks)
        return ""
    except Exception:
        return ""


class LLMClient:
    def __init__(self, settings: LLMSettings, api_key: str | None = None) -> None:
        if settings.provider not in PROVIDERS:
            raise LLMError(f"Unknown provider {settings.provider!r}")
        self.settings = settings
        self.provider = PROVIDERS[settings.provider]
        self.base_url = (settings.base_url or self.provider.base_url).rstrip("/")
        self.model = settings.model
        self.api_key = api_key if api_key is not None else get_api_key(settings.provider)
        if not self.model:
            raise LLMError("No model selected. Open Settings → AI and choose a model.")
        if self.provider.needs_key and not self.api_key:
            raise LLMError(f"No API key stored for {self.provider.name}. Open Settings → AI.")
        if self.provider.kind == "openai" and not self.base_url:
            raise LLMError("No base URL set for the custom provider.")

    @property
    def label(self) -> str:
        return f"{self.provider.name} · {self.model}"

    # ----------------------------------------------------------- public API

    def chat(self, system: str, user: str, *, json_mode: bool = True, max_tokens: int = 8000,
             cancel: threading.Event | None = None) -> str:
        try:
            if self.provider.kind == "ollama":
                return self._ollama(system, user, json_mode, cancel)
            if self.provider.kind == "antigravity":
                return self._antigravity(system, user, json_mode, cancel)
            if self.provider.kind == "anthropic":
                return self._anthropic(system, user, max_tokens)
            return self._openai(system, user, json_mode, max_tokens)
        except (Cancelled, LLMError):
            raise
        except httpx.ConnectError as e:
            raise LLMError(f"Cannot reach {self.provider.name} at {self.base_url or 'its API'}: {e}") from e
        except Exception as e:  # SDK errors -> readable message
            raise LLMError(_friendly(e)) from e

    def chat_json(self, system: str, user: str, *, cancel: threading.Event | None = None,
                  max_tokens: int = 8000) -> dict:
        text = self.chat(system, user, json_mode=True, max_tokens=max_tokens, cancel=cancel)
        return extract_json(text)

    def test(self) -> str:
        out = self.chat("Reply with JSON only.", 'Return {"ok": true}.', json_mode=True, max_tokens=50)
        extract_json(out)
        return "Connection works."

    def list_models(self) -> list[str]:
        """Chat-capable models the provider lists for this key (metadata only, no test calls)."""
        if self.provider.kind == "ollama":
            models = ollama_models(self.base_url)
            if models is None:
                raise LLMError("Ollama is not running.")
            return models
        if self.provider.kind == "antigravity":
            exe = agy_binary(self.base_url)
            if not exe:
                raise LLMError("Antigravity CLI (`agy`) not found.")
            models = agy_models(exe)
            if models is None:
                raise LLMError("Could not list Antigravity models. Check `agy login --status`.")
            return [m["id"] for m in models]
        try:
            return self._candidates()
        except (LLMError, Cancelled):
            raise
        except Exception as e:
            raise LLMError(_friendly(e)) from e

    def usable_models(self, progress: Callable[[str], None] | None = None,
                      cancel: threading.Event | None = None) -> ModelScan:
        """Only the models this key can really call: list, filter, then probe each with a tiny request."""
        progress = progress or (lambda _msg: None)
        progress("Loading model list…")
        self._scan_note = ""
        candidates = self.list_models()
        if self.provider.kind in ("ollama", "antigravity") or self.provider.key == "openrouter":
            # Ollama/Antigravity: listed means usable (avoid burning quota on probes).
            # OpenRouter: hundreds of models and a ~50 requests/day free tier.
            return ModelScan(usable=candidates, checked=len(candidates), note=self._scan_note)
        if not candidates:
            return ModelScan()

        verdicts: dict[str, str] = {}
        n = len(candidates)
        progress(f"Checking which models your key can use… 0/{n}")
        workers = _PROBE_CONCURRENCY.get(self.provider.key, 4)
        pool = ThreadPoolExecutor(max_workers=workers)
        try:
            futures = {pool.submit(self._probe_with_retry, m, cancel): m for m in candidates}
            for i, fut in enumerate(as_completed(futures), 1):
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
                verdicts[futures[fut]] = fut.result()
                progress(f"Checking which models your key can use… {i}/{n}")
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

        values = list(verdicts.values())
        if values and all(v == "auth" for v in values):
            raise LLMError("The API key was rejected (401). Check the key in Settings → AI.")
        if values and all(v in ("quota", "auth") for v in values):
            raise LLMError("Your key has no usable quota or credit. Check your plan or billing.")
        return ModelScan(
            usable=[m for m in candidates if verdicts.get(m) == "ok"],
            unchecked=[m for m in candidates if verdicts.get(m) == "retry"],
            checked=n,
        )

    # ----------------------------------------------------- model discovery

    def _get_json(self, url: str, headers: dict | None = None, params: dict | None = None) -> dict:
        r = httpx.get(url, headers=headers or {}, params=params, timeout=20)
        if r.status_code >= 400:
            raise _HTTPError(r.status_code, r.text[:300])
        return r.json()

    def _bearer(self) -> dict:
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def _candidates(self) -> list[str]:
        key = self.provider.key
        if self.provider.kind == "anthropic":
            import anthropic

            client = anthropic.Anthropic(api_key=self.api_key)
            return sorted((m.id for m in client.models.list(limit=1000)), reverse=True)
        if key == "gemini":
            return self._gemini_candidates()
        if key == "openrouter":
            return self._openrouter_candidates()

        data = self._get_json(self.base_url + "/models", self._bearer()).get("data", [])
        ids: list[str] = []
        for m in data:
            mid = m.get("id", "")
            if not mid:
                continue
            if key == "mistral":
                if not (m.get("capabilities") or {}).get("completion_chat", False):
                    continue
                if _is_past(m.get("deprecation")):
                    continue
            if key == "groq" and m.get("active") is False:
                continue
            pat = _NON_CHAT.get(key)
            if pat is not None and pat.search(mid):
                continue
            ids.append(mid)
        return sorted(set(ids))

    def _gemini_candidates(self) -> list[str]:
        url = "https://generativelanguage.googleapis.com/v1beta/models"
        headers = {"x-goog-api-key": self.api_key}
        ids: list[str] = []
        token = None
        for _ in range(20):  # pagination guard
            params = {"pageSize": 1000}
            if token:
                params["pageToken"] = token
            data = self._get_json(url, headers, params)
            for m in data.get("models", []):
                name = m.get("name", "").removeprefix("models/")
                if "generateContent" not in m.get("supportedGenerationMethods", []):
                    continue
                if not name or _NON_CHAT["gemini"].search(name):
                    continue
                ids.append(name)
            token = data.get("nextPageToken")
            if not token:
                break
        return sorted(set(ids))

    def _openrouter_candidates(self) -> list[str]:
        try:
            data = self._get_json(self.base_url + "/models/user", self._bearer()).get("data", [])
        except _HTTPError as e:
            if e.status_code == 401:
                raise
            data = self._get_json(self.base_url + "/models", self._bearer()).get("data", [])
        free_only = self._openrouter_free_only()
        ids = []
        for m in data:
            mid = m.get("id", "")
            out = (m.get("architecture") or {}).get("output_modalities") or ["text"]
            if not mid or "text" not in out:
                continue
            if free_only and not _is_free(m.get("pricing") or {}):
                continue
            ids.append(mid)
        if free_only:
            self._scan_note = "free models only — this key has no credits"
        return sorted(set(ids))

    def _openrouter_free_only(self) -> bool:
        """True when the key can only call free models (no credits / limit used up)."""
        try:
            info = self._get_json(self.base_url + "/key", self._bearer()).get("data", {})
        except _HTTPError as e:
            if e.status_code == 401:
                raise
            info = {}
        except Exception:
            info = {}
        remaining = info.get("limit_remaining")
        if remaining is not None and remaining <= 0:
            return True
        try:
            c = self._get_json(self.base_url + "/credits", self._bearer()).get("data", {})
            return float(c.get("total_credits", 0)) - float(c.get("total_usage", 0)) <= 0
        except Exception:
            return bool(info.get("is_free_tier", False))

    # --------------------------------------------------------- model probes

    def _probe_with_retry(self, model: str, cancel: threading.Event | None) -> str:
        verdict = "retry"
        for attempt in range(_PROBE_RETRIES + 1):
            if cancel is not None and cancel.is_set():
                return "retry"
            verdict, wait = self._probe(model)
            if verdict != "retry":
                return verdict
            if attempt < _PROBE_RETRIES:
                time.sleep(min(wait if wait is not None else 2.0 * (attempt + 1), 15.0))
        return verdict

    def _probe(self, model: str) -> tuple[str, float | None]:
        """One tiny request. Returns (verdict, retry_after) with verdict ok|no|retry|auth|quota."""
        msgs = [{"role": "user", "content": "Hi"}]
        try:
            if self.provider.kind == "anthropic":
                import anthropic

                client = anthropic.Anthropic(api_key=self.api_key, max_retries=0, timeout=30)
                client.messages.create(model=model, max_tokens=16, messages=msgs)
                return "ok", None
            import openai

            client = openai.OpenAI(api_key=self.api_key or "none", base_url=self.base_url, max_retries=0,
                                   timeout=30)
            params = ["max_tokens", "max_completion_tokens"]
            if self.provider.key == "openai":
                params.reverse()  # gpt-5 / o-series reject max_tokens
            try:
                client.chat.completions.create(model=model, messages=msgs, **{params[0]: 16})
            except Exception as e:
                if getattr(e, "status_code", None) == 400 and params[0] in str(e):
                    client.chat.completions.create(model=model, messages=msgs, **{params[1]: 16})
                else:
                    raise
            return "ok", None
        except Exception as e:
            return classify_probe_error(e), _retry_after(e)

    # ------------------------------------------------------------ backends

    def _ollama(self, system: str, user: str, json_mode: bool, cancel) -> str:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "stream": True,
            "think": False,
            "options": {"num_ctx": 16384, "temperature": 0.4},
        }
        if json_mode:
            body["format"] = "json"
        for attempt in range(2):
            chunks: list[str] = []
            with httpx.stream("POST", self.base_url + "/api/chat", json=body,
                              timeout=httpx.Timeout(900, connect=5)) as r:
                if r.status_code >= 400:
                    msg = r.read().decode(errors="replace")
                    if attempt == 0 and "think" in msg.lower():
                        body.pop("think", None)  # model doesn't support the flag
                        continue
                    raise LLMError(f"Ollama error {r.status_code}: {msg[:300]}")
                for line in r.iter_lines():
                    if cancel is not None and cancel.is_set():
                        raise Cancelled()
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("error"):
                        raise LLMError(f"Ollama: {data['error']}")
                    chunks.append(data.get("message", {}).get("content", ""))
                    if data.get("done"):
                        break
            return "".join(chunks)
        raise LLMError("Ollama request failed.")

    def _anthropic(self, system: str, user: str, max_tokens: int) -> str:
        import anthropic

        client = anthropic.Anthropic(api_key=self.api_key, max_retries=2, timeout=600)
        kwargs = {}
        if self.model in _CLAUDE_FALLBACK_MODELS:
            kwargs["extra_headers"] = {"anthropic-beta": "server-side-fallback-2026-07-01"}
            kwargs["extra_body"] = {"fallbacks": "default"}
        resp = client.messages.create(
            model=self.model,
            max_tokens=max(max_tokens, 1024),
            system=system,
            messages=[{"role": "user", "content": user}],
            **kwargs,
        )
        if resp.stop_reason == "refusal":
            raise LLMError("The model declined this request. Try again or pick another model.")
        return "".join(b.text for b in resp.content if b.type == "text")

    def _openai(self, system: str, user: str, json_mode: bool, max_tokens: int) -> str:
        import openai

        client = openai.OpenAI(api_key=self.api_key or "none", base_url=self.base_url, max_retries=2,
                               timeout=600)
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        kwargs = {"model": self.model, "messages": messages}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        try:
            resp = client.chat.completions.create(**kwargs)
        except openai.BadRequestError as e:
            if json_mode and "response_format" in str(e):
                kwargs.pop("response_format")  # provider doesn't support JSON mode
                resp = client.chat.completions.create(**kwargs)
            else:
                raise
        return resp.choices[0].message.content or ""

    def _antigravity(self, system: str, user: str, json_mode: bool, cancel) -> str:
        exe = agy_binary(self.base_url)
        if not exe:
            raise LLMError("Antigravity CLI (`agy`) not found. Install it or set its path in Settings → AI.")
        json_guard = "\n\nCRITICAL: Do not call any tools. Reply with valid JSON only, no markdown fences or commentary." if json_mode else "\n\nCRITICAL: Do not call any tools. Reply directly with the requested text."
        prompt = f"<system_instructions>\n{system}{json_guard}\n</system_instructions>\n\n{user}"
        session_settings = json.dumps({
            "toolPermission": "strict",
            "allowNonWorkspaceAccess": False,
            "useG1Credits": bool(self.settings.use_g1_credits),
        })
        cmd = [
            exe,
            "--input-format", "stream-json",
            "--output-format", "stream-json",
            "--disable-slash-commands",
            "--sandbox",
            "--settings", session_settings,
            "--model", self.model,
        ]
        payload = json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"
        with tempfile.TemporaryDirectory(prefix="cv-maker-agy-") as tmp_dir:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                cwd=tmp_dir,
                env=_sanitized_host_env(),
                **_SUBPROCESS_FLAGS,
            )
            assert proc.stdin is not None and proc.stdout is not None
            try:
                proc.stdin.write(payload)
                proc.stdin.flush()
                proc.stdin.close()
            except BrokenPipeError:
                pass

            result_obj: dict | None = None
            for line in proc.stdout:
                if cancel is not None and cancel.is_set():
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    raise Cancelled()
                s = line.strip()
                if not s:
                    continue
                try:
                    ev = json.loads(s)
                except json.JSONDecodeError:
                    continue
                if ev.get("event") == "result":
                    result_obj = ev.get("result") or {}
                    break

            stderr_text = proc.stderr.read().strip() if proc.stderr is not None else ""
            rc = proc.wait()

        if cancel is not None and cancel.is_set():
            raise Cancelled()
        if result_obj is None:
            detail = stderr_text or f"agy exited with code {rc}"
            if "auth" in detail.lower() or "login" in detail.lower():
                raise LLMError("Antigravity is not signed in. Run `agy login` in your terminal.")
            raise LLMError(f"Antigravity failed: {detail[:300]}")
        status = result_obj.get("status")
        if status != "SUCCESS":
            err = str(result_obj.get("error") or stderr_text or f"status={status}")
            if "auth" in err.lower() or "login" in err.lower():
                raise LLMError("Antigravity is not signed in. Run `agy login` in your terminal.")
            raise LLMError(f"Antigravity error: {err[:300]}")
        return str(result_obj.get("response") or "")


# ------------------------------------------------------------------ helpers


_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


def extract_json(text: str) -> dict:
    text = _THINK.sub("", text or "").strip()
    m = _FENCE.search(text)
    if m:
        text = m.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise LLMError("The model did not return JSON.")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError as e:
        raise LLMError(f"The model returned invalid JSON ({e.msg}).") from e


def _friendly(e: Exception) -> str:
    name = type(e).__name__
    status = getattr(e, "status_code", None)
    if status == 401 or "Authentication" in name or "API_KEY_INVALID" in str(e) or "API key not valid" in str(e):
        return "The API key was rejected (401). Check the key in Settings → AI."
    if status == 403 or "PermissionDenied" in name:
        return "Access denied (403). Your key may not have access to this model."
    if status == 404 or "NotFound" in name:
        return "Model or endpoint not found (404). Check the model name."
    if status == 429 or "RateLimit" in name:
        return "Rate limit or quota exceeded (429). Wait a moment or check your plan."
    if "Connection" in name or "Timeout" in name:
        return f"Network problem: {e}"
    return f"{name}: {e}"


class _HTTPError(RuntimeError):
    def __init__(self, status_code: int, text: str) -> None:
        super().__init__(f"HTTP {status_code}: {text}")
        self.status_code = status_code


_QUOTA_ZERO = re.compile(r"limit:\s*0\b|insufficient_quota|exceeded your current quota|billing|"
                         r"credit balance is too low|requires more credits|payment required", re.I)
_TRANSIENT = re.compile(r"rate.?limit|too many requests|overloaded|try again|temporarily", re.I)


def classify_probe_error(e: Exception) -> str:
    """Map a failed probe to: auth | quota | no | retry."""
    status = getattr(e, "status_code", None)
    name = type(e).__name__
    msg = str(e)
    if status == 401 or "Authentication" in name or "API_KEY_INVALID" in msg or "API key not valid" in msg:
        return "auth"
    if status == 402 or (status in (400, 403, 429) and _QUOTA_ZERO.search(msg)):
        return "quota"
    if status == 429 or "RateLimit" in name:
        return "retry"
    if status is not None and status >= 500:
        return "retry"
    if status is None and ("Timeout" in name or "Connection" in name):
        return "retry"
    if status == 400 and _TRANSIENT.search(msg):
        return "retry"
    return "no"  # 400/403/404/422: model not available to this key or not a chat model


def _retry_after(e: Exception) -> float | None:
    resp = getattr(e, "response", None)
    try:
        v = resp.headers.get("retry-after") if resp is not None else None
        return float(v) if v else None
    except Exception:
        return None


def _is_past(date: str | None) -> bool:
    if not date:
        return False
    try:
        return _dt.date.fromisoformat(str(date)[:10]) <= _dt.date.today()
    except ValueError:
        return False


def _is_free(pricing: dict) -> bool:
    try:
        return float(pricing.get("prompt", "1")) == 0 and float(pricing.get("completion", "1")) == 0
    except (TypeError, ValueError):
        return False
