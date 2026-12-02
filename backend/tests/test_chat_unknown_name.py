"""Strength overlap never supplies an invented identity in price/alternative chat."""

import pytest

from app.engines.matcher import Matcher
from app.engines.text_norm import normalize
from tests.conftest import make_drug


@pytest.mark.parametrize("message", [
    "سعر دواء كروكوديلول 500 مجم وبدائله",
    "سعر nonexistentzyx 500 mg وبدائله",
])
def test_unknown_name_does_not_offer_strength_matched_medicines(client, db, message):
    db.add_all([
        make_drug(21, "amoxicillin500mg 12 caps", name_ar="اموكسيسيللين 500 مجم 12 كبسوله",
                  name_ar_normalized=normalize("اموكسيسيللين 500 مجم 12 كبسوله"),
                  active_ingredient_key="amoxicillin", active_ingredients=["amoxicillin"]),
        make_drug(22, "i.v-globulin 50mg/ml 1g vial", name_ar="اي في جلوبيولين 50 مجم مل 1 جم فيال",
                  name_ar_normalized=normalize("اي في جلوبيولين 50 مجم مل 1 جم فيال")),
        make_drug(23, "mirabegron 50mg 30 tabs", name_ar="ميرابيجرون 50 مجم 30 اقراص",
                  name_ar_normalized=normalize("ميرابيجرون 50 مجم 30 اقراص")),
    ])
    db.commit()
    client.app.state.matcher = Matcher.from_session(db)
    response = client.post("/api/v1/chat", json={"message": message})
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["intent"] == "SEARCH"
    assert data["drug_ids"] == []
    assert "تقصد" not in data["answer"]
    assert not any(name in data["answer"] for name in ("amoxicillin", "globulin", "mirabegron"))
