"""Model discovery: only chat models the API key can actually use."""

import threading
import types

import pytest

from cv_maker.config import LLMSettings
from cv_maker.llm import client as C
from cv_maker.llm.client import LLMClient, LLMError, ModelScan, classify_probe_error


def make(provider, **kw):
    return LLMClient(LLMSettings(mode="cloud", provider=provider, model="x"), api_key="k-test", **kw)


def fake_json(routes):
    def get(self, url, headers=None, params=None):
        for suffix, payload in routes.items():
            if url.endswith(suffix):
                if isinstance(payload, Exception):
                    raise payload
                return payload
        raise AssertionError(f"unexpected url {url}")
    return get


def test_openai_drops_non_chat(monkeypatch):
    monkeypatch.setattr(LLMClient, "_get_json", fake_json({"/models": {"data": [
        {"id": "gpt-5"}, {"id": "gpt-5-mini"}, {"id": "text-embedding-3-large"}, {"id": "tts-1"},
        {"id": "whisper-1"}, {"id": "dall-e-3"}, {"id": "omni-moderation-latest"},
        {"id": "gpt-4o-realtime-preview"},
    ]}}))
    assert make("openai").list_models() == ["gpt-5", "gpt-5-mini"]


def test_gemini_keeps_generate_content_and_strips_prefix(monkeypatch):
    pages = [
        {"models": [
            {"name": "models/gemini-2.5-pro", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]},
        ], "nextPageToken": "p2"},
        {"models": [
            {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ["generateContent", "countTokens"]},
            {"name": "models/imagen-4", "supportedGenerationMethods": ["generateContent"]},
        ]},
    ]
    calls = []

    def get(self, url, headers=None, params=None):
        calls.append(params)
        return pages[len(calls) - 1]

    monkeypatch.setattr(LLMClient, "_get_json", get)
    assert make("gemini").list_models() == ["gemini-2.5-flash", "gemini-2.5-pro"]
    assert calls[1]["pageToken"] == "p2"


def test_mistral_uses_completion_chat_and_deprecation(monkeypatch):
    monkeypatch.setattr(LLMClient, "_get_json", fake_json({"/models": {"data": [
        {"id": "mistral-large-latest", "capabilities": {"completion_chat": True}},
        {"id": "mistral-large-latest", "capabilities": {"completion_chat": True}},
        {"id": "mistral-embed", "capabilities": {"completion_chat": False}},
        {"id": "old-model", "capabilities": {"completion_chat": True}, "deprecation": "2020-01-01T00:00:00Z"},
    ]}}))
    assert make("mistral").list_models() == ["mistral-large-latest"]


def test_groq_drops_inactive_and_audio(monkeypatch):
    monkeypatch.setattr(LLMClient, "_get_json", fake_json({"/models": {"data": [
        {"id": "llama-3.3-70b-versatile", "active": True},
        {"id": "retired", "active": False},
        {"id": "whisper-large-v3", "active": True},
        {"id": "meta-llama/llama-guard-4-12b", "active": True},
    ]}}))
    assert make("groq").list_models() == ["llama-3.3-70b-versatile"]


OR_MODELS = {"data": [
    {"id": "paid/model", "pricing": {"prompt": "0.000001", "completion": "0.000002"},
     "architecture": {"output_modalities": ["text"]}},
    {"id": "free/model:free", "pricing": {"prompt": "0", "completion": "0"},
     "architecture": {"output_modalities": ["text"]}},
    {"id": "img/model", "pricing": {"prompt": "0", "completion": "0"},
     "architecture": {"output_modalities": ["image"]}},
]}


def test_openrouter_free_only_without_credits(monkeypatch):
    monkeypatch.setattr(LLMClient, "_get_json", fake_json({
        "/models/user": OR_MODELS,
        "/key": {"data": {"limit_remaining": None, "is_free_tier": True}},
        "/credits": {"data": {"total_credits": 0, "total_usage": 0}},
    }))
    scan = make("openrouter").usable_models()
    assert scan.usable == ["free/model:free"]
    assert "free models only" in scan.note


def test_openrouter_all_text_models_with_credits(monkeypatch):
    monkeypatch.setattr(LLMClient, "_get_json", fake_json({
        "/models/user": OR_MODELS,
        "/key": {"data": {"limit_remaining": None, "is_free_tier": False}},
        "/credits": {"data": {"total_credits": 10, "total_usage": 1.5}},
    }))
    monkeypatch.setattr(LLMClient, "_probe", lambda self, m: pytest.fail("OpenRouter must not probe"))
    assert make("openrouter").usable_models().usable == ["free/model:free", "paid/model"]


def err(status, msg, name="APIStatusError"):
    return type(name, (Exception,), {"status_code": status})(msg)


@pytest.mark.parametrize("exc,verdict", [
    (err(401, "invalid api key", "AuthenticationError"), "auth"),
    (err(403, "Your organization must be verified to use the model"), "no"),
    (err(404, "The model `gpt-x` does not exist or you do not have access to it."), "no"),
    (err(429, "Quota exceeded for metric: generate_content_free_tier_requests, limit: 0"), "quota"),
    (err(429, "You exceeded your current quota, please check your plan and billing details."), "quota"),
    (err(429, "Rate limit reached, please try again in 2s", "RateLimitError"), "retry"),
    (err(503, "overloaded"), "retry"),
    (type("APITimeoutError", (Exception,), {})("timed out"), "retry"),
    (err(400, "model requires terms acceptance"), "no"),
])
def test_classify_probe_error(exc, verdict):
    assert classify_probe_error(exc) == verdict


def candidates(models):
    return lambda self: list(models)


def test_usable_models_keeps_only_ok(monkeypatch):
    monkeypatch.setattr(C, "_PROBE_RETRIES", 0)
    monkeypatch.setattr(LLMClient, "_candidates", candidates(["a", "b", "c", "d"]))
    verdicts = {"a": "ok", "b": "no", "c": "retry", "d": "ok"}
    monkeypatch.setattr(LLMClient, "_probe", lambda self, m: (verdicts[m], None))
    msgs = []
    scan = make("deepseek").usable_models(msgs.append)
    assert scan == ModelScan(usable=["a", "d"], unchecked=["c"], checked=4)
    assert msgs[-1].endswith("4/4")


def test_usable_models_retries_rate_limits(monkeypatch):
    monkeypatch.setattr(C.time, "sleep", lambda s: None)
    monkeypatch.setattr(LLMClient, "_candidates", candidates(["a"]))
    calls = []

    def probe(self, m):
        calls.append(m)
        return ("retry", 0.1) if len(calls) < 2 else ("ok", None)

    monkeypatch.setattr(LLMClient, "_probe", probe)
    assert make("openai").usable_models().usable == ["a"]
    assert len(calls) == 2


def test_usable_models_all_auth_or_quota_raise(monkeypatch):
    monkeypatch.setattr(LLMClient, "_candidates", candidates(["a", "b"]))
    monkeypatch.setattr(LLMClient, "_probe", lambda self, m: ("auth", None))
    with pytest.raises(LLMError, match="401"):
        make("openai").usable_models()
    monkeypatch.setattr(LLMClient, "_probe", lambda self, m: ("quota", None))
    with pytest.raises(LLMError, match="quota"):
        make("openai").usable_models()


def test_usable_models_cancel(monkeypatch):
    monkeypatch.setattr(LLMClient, "_candidates", candidates(["a", "b"]))
    monkeypatch.setattr(LLMClient, "_probe", lambda self, m: ("ok", None))
    ev = threading.Event()
    ev.set()
    with pytest.raises(C.Cancelled):
        make("openai").usable_models(cancel=ev)


def test_probe_openai_swaps_token_param(monkeypatch):
    import openai

    seen = []

    def create(**kw):
        seen.append(kw)
        if "max_completion_tokens" in kw:
            raise err(400, "Unsupported parameter: 'max_completion_tokens'")
        return object()

    fake = types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create)))
    monkeypatch.setattr(openai, "OpenAI", lambda **kw: fake)
    assert make("openai")._probe("gpt-x") == ("ok", None)
    assert "max_completion_tokens" in seen[0] and "max_tokens" in seen[1]


def test_parse_agy_models_output_prioritizes_gemini4():
    raw = (
        "\r\x1b[2K⠋ Fetching available models...\r\x1b[2K"
        "claude-sonnet-5-5-high         Claude Sonnet 5.5 (High)\n"
        "gemini-4-neon-high             Gemini 4 Neon (High)\n"
        "gemini-4-carbon-high           Gemini 4 Carbon (High)\n"
        "gemini-4-hydrogen-medium       Gemini 4 Hydrogen (Medium)\n"
    )
    parsed = C.parse_agy_models_output(raw)
    assert [m["id"] for m in parsed] == [
        "gemini-4-neon-high",
        "gemini-4-carbon-high",
        "gemini-4-hydrogen-medium",
        "claude-sonnet-5-5-high",
    ]
    assert parsed[0]["name"] == "Gemini 4 Neon (High) (gemini-4-neon-high)"


def test_sanitized_host_env_strips_pyinstaller_paths(monkeypatch):
    monkeypatch.setenv("LD_LIBRARY_PATH", "/tmp/_MEI12345:/usr/lib")
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)
    monkeypatch.setenv("PYTHONHOME", "/tmp/_MEI12345")
    env = C._sanitized_host_env()
    assert "_MEI12345" not in env.get("LD_LIBRARY_PATH", "")
    assert "/usr/lib" in env.get("LD_LIBRARY_PATH", "")
    assert "PYTHONHOME" not in env


def test_antigravity_stream_json_roundtrip_and_cancel(monkeypatch):
    import io
    import json

    monkeypatch.setattr(C, "agy_binary", lambda custom="": "/usr/local/bin/agy")

    captured = {}

    class FakeProc:
        def __init__(self, cmd, **kw):
            captured["cmd"] = cmd
            captured["cwd"] = kw.get("cwd")
            self.stdin = io.StringIO()
            self.stdout = io.StringIO(
                '{"event":"init","init":{"permission_mode":"strict"}}\n'
                '{"event":"result","result":{"status":"SUCCESS","response":"{\\"ok\\": true}"}}\n'
            )
            self.stderr = io.StringIO("")
            self.terminated = False

        def wait(self, timeout=None):
            return 0

        def terminate(self):
            self.terminated = True

        def kill(self):
            self.terminated = True

    monkeypatch.setattr(C.subprocess, "Popen", FakeProc)

    client = LLMClient(LLMSettings(mode="antigravity", provider="antigravity", model="gemini-4-carbon-high", use_g1_credits=True))
    out = client.chat_json("System prompt", "User prompt")
    assert out == {"ok": True}
    assert "--disable-slash-commands" in captured["cmd"]
    assert "--sandbox" in captured["cmd"]
    assert "--model" in captured["cmd"] and "gemini-4-carbon-high" in captured["cmd"]
    idx = captured["cmd"].index("--settings")
    settings_json = json.loads(captured["cmd"][idx + 1])
    assert settings_json["toolPermission"] == "strict"
    assert settings_json["allowNonWorkspaceAccess"] is False
    assert settings_json["useG1Credits"] is True

    # Verify cancellation terminates subprocess cleanly
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(C.Cancelled):
        client.chat("Sys", "Usr", cancel=cancel)
