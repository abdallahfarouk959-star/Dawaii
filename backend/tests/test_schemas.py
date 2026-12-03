import pytest
from pydantic import ValidationError

from app.config import DEFAULT_ALLOWED_IMAGE_HOST
from app.engines.serializers import detail_fields
from app.errors import AppError
from app.schemas import (
    ChatRequest,
    ChatState,
    DrugSummary,
    HealthData,
    SafetyFlagOut,
    SearchQueryParams,
    sanitize_image_url,
    sanitize_search_query,
    validate_drug_id,
)
from tests.conftest import make_drug


def test_request_models_forbid_extra_fields():
    with pytest.raises(ValidationError):
        ChatRequest(message="hello", extra_field="bad")
    with pytest.raises(ValidationError):
        ChatState(symptom_id="headache", unknown_key=1)
    with pytest.raises(ValidationError):
        SearchQueryParams(q="panadol", limit=10, offset=5)


@pytest.mark.parametrize("identifiers", [[0], [-1], [2**53], [True], [1.5], [1] * 21])
def test_recommended_drug_context_is_a_bounded_list_of_catalog_ids(identifiers):
    with pytest.raises(ValidationError):
        ChatRequest(message="الأعراض الجانبية بتاعته", recommended_drug_ids=identifiers)


def test_literal_enums_reject_invalid_values():
    with pytest.raises(ValidationError):
        DrugSummary(
            id=1,
            name_en="Test",
            name_ar=None,
            active_ingredients=[],
            strength_display=None,
            dosage_form=None,
            release_type="FAST",
            price_egp=None,
            price_updated_at=None,
            price_stale=True,
            manufacturer=None,
            in_core=True,
        )
    with pytest.raises(ValidationError):
        SafetyFlagOut(
            type="UNKNOWN",
            severity="CAUTION",
            message_ar="a",
            message_en="b",
            source="s",
            verification_status="PRELIMINARY",
        )
    with pytest.raises(ValidationError):
        HealthData(
            status="broken",
            database=False,
            drug_count=0,
            data_version=None,
            data_source=None,
            data_updated_at=None,
        )


def test_sanitize_search_query_nfkc_control_zw_bidi_and_length():
    # NFKC full-width + control + zero-width + bidi stripped
    raw = "\u200b\u202e \x00Ｐａｎａｄｏｌ\x1f 500\ufeff\u2066 "
    assert sanitize_search_query(raw) == "Panadol 500"

    # Exactly 2 and 100 chars accepted
    assert sanitize_search_query("ab") == "ab"
    assert len(sanitize_search_query("a" * 100)) == 100

    # Only spaces / zero-width / bidi / too short -> 422 QUERY_TOO_SHORT
    for short_q in ("", "   ", "\u200b\u200c\u200d", "\u202a\u202e\u2066\u2069\ufeff", "a\u200b"):
        with pytest.raises(AppError) as exc_info:
            sanitize_search_query(short_q)
        assert exc_info.value.status == 422
        assert exc_info.value.code == "QUERY_TOO_SHORT"

    # 101 chars and >1000 chars -> 422 VALIDATION_ERROR with field="q"
    for long_q in ("a" * 101, "a" * 2000):
        with pytest.raises(AppError) as exc_info:
            sanitize_search_query(long_q)
        assert exc_info.value.status == 422
        assert exc_info.value.code == "VALIDATION_ERROR"
        assert exc_info.value.details[0]["field"] == "q"


def test_validate_drug_id_bounds():
    assert validate_drug_id(1) == 1
    assert validate_drug_id(2**53 - 1) == 2**53 - 1
    for bad_id in (0, -1, -999, 2**53, 2**53 + 1, 2**80):
        with pytest.raises(AppError) as exc_info:
            validate_drug_id(bad_id)
        assert exc_info.value.status == 404
        assert exc_info.value.code == "DRUG_NOT_FOUND"


def test_sanitize_image_url_strict_rules():
    r2_host = DEFAULT_ALLOWED_IMAGE_HOST
    valid_url = f"https://{r2_host}/drugs/panadol-500.webp"

    # Disabled by default -> None
    assert sanitize_image_url(valid_url, expose=False, allowed_hosts=[r2_host]) is None

    # Allowed exact host (case-insensitive) over HTTPS -> kept
    assert sanitize_image_url(valid_url, expose=True, allowed_hosts=[r2_host]) == valid_url
    upper_url = f"HTTPS://{r2_host.upper()}/drugs/panadol-500.webp"
    assert sanitize_image_url(upper_url, expose=True, allowed_hosts=[r2_host]) == upper_url

    # Rejected cases: http, creds, wrong host, subdomain spoof, port, wildcard allowlist, >500 chars
    assert sanitize_image_url(f"http://{r2_host}/a.webp", expose=True, allowed_hosts=[r2_host]) is None
    assert (
        sanitize_image_url(f"https://user:cred@{r2_host}/a.webp", expose=True, allowed_hosts=[r2_host])
        is None
    )
    assert (
        sanitize_image_url(f"https://evil.{r2_host}/a.webp", expose=True, allowed_hosts=[r2_host])
        is None
    )
    assert (
        sanitize_image_url(f"https://{r2_host}.evil.com/a.webp", expose=True, allowed_hosts=[r2_host])
        is None
    )
    assert (
        sanitize_image_url(f"https://{r2_host}:8443/a.webp", expose=True, allowed_hosts=[r2_host])
        is None
    )
    assert sanitize_image_url(valid_url, expose=True, allowed_hosts=["*"]) is None

    max_len_url = f"https://{r2_host}/" + "a" * (500 - len(f"https://{r2_host}/"))
    assert len(max_len_url) == 500
    assert sanitize_image_url(max_len_url, expose=True, allowed_hosts=[r2_host]) == max_len_url
    assert sanitize_image_url(max_len_url + "x", expose=True, allowed_hosts=[r2_host]) is None


def test_detail_fields_gates_image_url():
    r2_host = DEFAULT_ALLOWED_IMAGE_HOST
    url = f"https://{r2_host}/drugs/branda.webp"
    drug = make_drug(1, "BrandA 500", image_url=url)

    assert detail_fields(drug)["image_url"] is None
    assert (
        detail_fields(drug, expose_image_urls=True, allowed_image_hosts=[r2_host])["image_url"]
        == url
    )
    assert (
        detail_fields(drug, expose_image_urls=True, allowed_image_hosts=["other.example.com"])[
            "image_url"
        ]
        is None
    )
