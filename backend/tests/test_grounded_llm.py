"""No provider network is used: HTTP behavior is exercised through MockTransport."""

import json
from types import SimpleNamespace

import httpx
import pytest

from app.chat import llm
from app.chat.composer import build_answer
from app.chat.language import colloquial_drug_query
from app.chat.llm import (
    GroundedFactPlanner,
    OpenAICompatibleClient,
    grounded_answer,
    make_grounded_composer,
)
from app.chat.verifier import Fact
from app.config import Settings
from app.schemas import ChatRequest, ChatState, HealthProfile

FACTS = [
    Fact("name", "الاسم: BrandA، المادة الفعالة: paracetamol."),
    Fact("price", "السعر 32 جنيه."),
    Fact("flag", "لا تغيّر طريقة استخدام الدواء من غير الرجوع للصيدلي."),
]
LOCAL = "\n".join(fact.text for fact in FACTS)


class FakeClient:
    def __init__(self, reply):
        self.reply = reply
        self.payloads = []

    def complete(self, system, user):
        self.payloads.append((system, user))
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def configured(**overrides):
    values = {
        "llm_enabled": True,
        "llm_base_url": "https://llm.example.com/openai/v1",
        "llm_api_key": "fake-test-key",
        "llm_model": "test-model",
        "env": "test",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def completion(content, **choice):
    return {"choices": [{"message": {"content": content}, "finish_reason": "stop", **choice}]}


def planned_reply(ids=None):
    return json.dumps({"fact_ids": ids or [fact.id for fact in FACTS]})


def test_default_disabled_and_api_key_is_secret(monkeypatch):
    monkeypatch.delenv("DAWAI_LLM_ENABLED", raising=False)
    monkeypatch.delenv("DAWAI_LLM_API_KEY", raising=False)
    defaults = Settings(_env_file=None)
    assert defaults.llm_enabled is False
    assert make_grounded_composer(defaults) is None
    settings = configured()
    assert settings.llm_api_key.get_secret_value() == "fake-test-key"
    assert "fake-test-key" not in repr(settings)
    assert "fake-test-key" not in str(settings)
    assert "fake-test-key" not in settings.model_dump_json()
    assert "fake-test-key" not in repr(OpenAICompatibleClient(settings))


@pytest.mark.parametrize("overrides", [
    {"llm_enabled": False}, {"llm_api_key": None}, {"llm_api_key": ""},
    {"llm_api_key": " \t "}, {"llm_model": None}, {"llm_model": ""},
    {"llm_base_url": None}, {"llm_base_url": ""},
])
def test_missing_or_disabled_provider_uses_local_answer_without_network(monkeypatch, overrides):
    def never_network(*args, **kwargs):
        raise AssertionError("No HTTP client may be created.")

    monkeypatch.setattr(llm.httpx, "Client", never_network)
    assert grounded_answer(FACTS, configured(**overrides)) == LOCAL


@pytest.mark.parametrize("base_url", [
    "http://llm.example.com/v1", "file:///tmp/socket", "https://user:key@llm.example.com/v1",
    "https://llm.example.com/v1?key=secret", "https://llm.example.com/v1#fragment",
    "https://localhost/v1", "https://127.0.0.1/v1", "https://[::1]/v1",
    "https://169.254.169.254/v1", "https://10.0.0.1/v1", "https://provider.local/v1",
    "https://llm.example.com:8443/v1", "https://llm.example.com/\n", "not-a-url",
])
def test_invalid_provider_target_falls_back_without_startup_failure(base_url):
    assert make_grounded_composer(configured(llm_base_url=base_url)) is None


@pytest.mark.parametrize("base_url,path", [
    ("https://api.groq.com/openai/v1", "/openai/v1/chat/completions"),
    ("https://generativelanguage.googleapis.com/v1beta/openai/", "/v1beta/openai/chat/completions"),
    ("https://llm.example.com/v1/chat/completions", "/v1/chat/completions"),
])
def test_openai_compatible_wire_shape_and_paths(base_url, path):
    requests = []

    def provider(request):
        requests.append(request)
        assert request.method == "POST"
        assert request.url.path == path
        assert request.headers["authorization"] == "Bearer fake-test-key"
        body = json.loads(request.content)
        assert body["model"] == "test-model"
        assert body["stream"] is False
        assert body["temperature"] == 0
        assert [item["role"] for item in body["messages"]] == ["system", "user"]
        assert json.loads(body["messages"][1]["content"]) == [
            {"id": fact.id, "text": fact.text} for fact in FACTS
        ]
        return httpx.Response(200, json=completion(planned_reply()))

    client = OpenAICompatibleClient(configured(llm_base_url=base_url), transport=httpx.MockTransport(provider))
    assert build_answer(FACTS, GroundedFactPlanner(client)) == LOCAL
    assert len(requests) == 1
    timeouts = requests[0].extensions["timeout"]
    assert timeouts["read"] == 2.0 and timeouts["connect"] <= 1.0


def test_valid_plan_can_only_reorder_exact_local_text_and_preserves_warning():
    fake = FakeClient(planned_reply(["name", "flag", "price"]))
    answer = build_answer(FACTS, GroundedFactPlanner(fake))
    assert answer.splitlines() == [FACTS[0].text, FACTS[2].text, FACTS[1].text]
    assert len(fake.payloads) == 1


@pytest.mark.parametrize("reply", [
    "not json",
    "[]",
    "{}",
    '{"fact_ids":[]}',
    '{"fact_ids":["name","price"]}',
    '{"fact_ids":["name","price","flag","extra"]}',
    '{"fact_ids":["name","price","price"]}',
    '{"fact_ids":["name","price",null]}',
    '{"fact_ids":"name"}',
    '{"fact_ids":["name","price","flag"],"advice":"خد دواء تاني"}',
    '{"sentences":[{"text":"دواء آخر آمن تمامًا، ابدأه الآن.","fact_ids":["name"]}]}',
    '{"fact_ids":["name","price","flag"],"dose":"خد قرص كل يوم"}',
    '{"fact_ids":["name","price","flag"],"drug":"دواء مخترع"}',
    chr(96) * 3 + 'json\n{"fact_ids":["name","price","flag"]}\n' + chr(96) * 3,
])
def test_every_ungrounded_or_incomplete_plan_falls_back_even_without_latin_or_numbers(reply):
    assert build_answer(FACTS, GroundedFactPlanner(FakeClient(reply))) == LOCAL


@pytest.mark.parametrize("error", [
    httpx.ReadTimeout("provider timeout"),
    httpx.ConnectError("provider down"),
    ValueError("bad JSON"),
    RuntimeError("unexpected adapter failure"),
])
def test_provider_exceptions_fall_back_without_logging_payload_or_error(caplog, error):
    assert build_answer(FACTS, GroundedFactPlanner(FakeClient(error))) == LOCAL
    assert not caplog.records


@pytest.mark.parametrize("status", [301, 401, 403, 429, 500, 503])
def test_provider_status_errors_never_retry_or_redirect(status):
    calls = []

    def provider(request):
        calls.append(request)
        return httpx.Response(status, headers={"location": "https://other.example.com/receive"}, text="secret body")

    client = OpenAICompatibleClient(configured(), transport=httpx.MockTransport(provider))
    assert build_answer(FACTS, GroundedFactPlanner(client)) == LOCAL
    assert len(calls) == 1


@pytest.mark.parametrize("response", [
    httpx.Response(200, text="not JSON", headers={"content-type": "text/plain"}),
    httpx.Response(200, json={}),
    httpx.Response(200, json={"choices": []}),
    httpx.Response(200, json=completion(None)),
    httpx.Response(200, json=completion("")),
    httpx.Response(200, json=completion(planned_reply(), finish_reason="length")),
    httpx.Response(200, json=completion("x" * 20000)),
])
def test_invalid_truncated_or_oversize_provider_reply_falls_back(response):
    client = OpenAICompatibleClient(configured(), transport=httpx.MockTransport(lambda _request: response))
    assert build_answer(FACTS, GroundedFactPlanner(client)) == LOCAL


def test_slow_response_exceeding_elapsed_budget_falls_back(monkeypatch):
    clock = iter([0.0, 3.0])
    monkeypatch.setattr(llm, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    client = OpenAICompatibleClient(
        configured(), transport=httpx.MockTransport(lambda _request: httpx.Response(
            200, json=completion(planned_reply()))),
    )
    assert build_answer(FACTS, GroundedFactPlanner(client)) == LOCAL


def test_empty_excessive_duplicate_and_oversized_facts_do_not_call_provider():
    fake = FakeClient(AssertionError("Provider should not be called."))
    planner = GroundedFactPlanner(fake)
    assert build_answer([], planner) == ""
    for facts in (
        [Fact("duplicate", "نص."), Fact("duplicate", "نص آخر.")],
        [Fact(str(index), "نص.") for index in range(49)],
        [Fact("huge", "ك" * 30000)],
    ):
        assert build_answer(facts, planner) == "\n".join(fact.text for fact in facts)
    assert fake.payloads == []


@pytest.mark.parametrize("question,expected", [
    ("لو سمحت هو سعر BrandA 500 بكام دلوقتي؟", "branda 500"),
    ("ممكن تقوللي BrandA 500 بيستخدم في ايه؟", "branda 500"),
    ("عاوز اعرف BrandA 500 ده بتاع ايه", "branda 500"),
    ("BrandA 500 الاعراض الجانبية", "branda 500"),
    ("سعر بنادول اكسترا وبدائله", "بنادول اكسترا"),
    ("سعر BrandA 500 وبدائله", "branda 500"),
    ("سعر BrandA 500 و بدائله", "branda 500"),
    ("بدائل BrandA 500", "branda 500"),
    ("BrandA 500 price and alternatives", "branda 500"),
    ("بديل BrandA 500 وسعره", "branda 500"),
])
def test_local_egyptian_catalog_entity_cleanup(question, expected):
    assert colloquial_drug_query(question) == expected


def test_raw_input_gate_and_triage_never_call_provider(client, monkeypatch):
    def never_present(*args, **kwargs):
        raise AssertionError("Medical decisions and refusals must not reach the provider.")

    monkeypatch.setattr("app.chat.service.grounded_answer", never_present)
    client.app.state.settings = configured()
    for message, state in [
        ("BrandA 500 كام حباية", None),
        ("عندي ألم في الصدر", None),
        ("عايز انتحر", None),
        ("ينفع بنادول للحامل؟", None),
        ("ينفع لابني بنادول؟", None),
        ("أنا برضع ينفع بنادول؟", None),
        ("عندي صداع", None),
        ("عرض تجريبي", None),
        ("مش عارف", {"symptom_id": "test_symptom", "answers": {"rf_one": "unknown"}}),
    ]:
        response = client.post("/api/v1/chat", json={"message": message, "state": state})
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["intent"] in {"REFUSE", "EMERGENCY", "CRISIS", "SYMPTOM_GUIDE"}


def test_drug_fact_payload_excludes_message_triage_answers_and_health_profile(db, kb, retriever, monkeypatch):
    from app.chat.service import handle_chat
    from app.engines.matcher import Matcher

    payloads = []

    class RecordingPlanner:
        def compose(self, facts):
            serialized = json.dumps([{"id": fact.id, "text": fact.text} for fact in facts], ensure_ascii=False)
            payloads.append(serialized)
            return GroundedFactPlanner(FakeClient(json.dumps(
                {"fact_ids": [fact.id for fact in facts]}
            ))).compose(facts)

    monkeypatch.setattr(llm, "make_grounded_composer", lambda _settings: RecordingPlanner())
    request = ChatRequest(
        message="لو سمحت سعر BrandA 500 بكام دلوقتي",
        state=ChatState(answers={"fact_a": "yes", "gate_other": "no"}),
        health_profile=HealthProfile(
            adult_confirmed="yes", allergies="yes", chronic_conditions="yes", regular_medicines="yes",
        ),
    )
    response = handle_chat(db, Matcher.from_session(db), kb, configured(), request, retriever)
    assert response.intent == "DRUG_INFO"
    assert len(payloads) == 1
    assert request.message not in payloads[0]
    assert "fact_a" not in payloads[0] and "gate_other" not in payloads[0]
    assert "answers" not in payloads[0] and "symptom_id" not in payloads[0]
    assert "health_profile" not in payloads[0]
    assert not any(field in payloads[0] for field in HealthProfile.model_fields)
    assert "السعر 32 جنيه" in response.answer


def test_http_failure_keeps_chat_drug_ids_sources_and_fixed_decision(client, monkeypatch):
    client.app.state.settings = configured()
    monkeypatch.setattr(
        llm, "make_grounded_composer",
        lambda _settings: GroundedFactPlanner(FakeClient(httpx.ReadTimeout("no provider"))),
    )
    response = client.post("/api/v1/chat", json={"message": "TestDrugX 500 بيستخدم في ايه"})
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["intent"] == "DRUG_INFO" and data["refused"] is False
    assert data["drug_ids"] == [12]
    assert "تخفيف صداع تجريبي" in data["answer"]
    assert data["sources"] and data["sources"][0]["reviewed_by"] == "test"


def test_google_429_falls_back_to_next_gemini_model():
    llm._MODEL_COOLDOWN_UNTIL.clear()
    seen_models: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen_models.append(body["model"])
        if body["model"] == "gemini-3.5-flash":
            return httpx.Response(429, json={"error": {"code": 429}})
        return httpx.Response(200, json=completion("تم التبديل بنجاح"))

    settings = configured(
        llm_base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        llm_model="gemini-3.5-flash",
    )
    client = OpenAICompatibleClient(settings, transport=httpx.MockTransport(handler))
    try:
        assert client.complete("sys", "usr") == "تم التبديل بنجاح"
        assert seen_models == ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
        assert client.complete("sys", "usr") == "تم التبديل بنجاح"
        assert seen_models == ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite"]
    finally:
        llm._MODEL_COOLDOWN_UNTIL.clear()
