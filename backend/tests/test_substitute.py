from app.engines.substitute import find_alternatives
from app.models import Drug, DrugDuplicateAlias
from tests.conftest import make_drug


def ids(items):
    return [i.id for i in items]


def test_grade_a_requires_same_key_and_is_sorted_cheapest_first_missing_last(db):
    res = find_alternatives(db, db.get(Drug, 1))
    assert ids(res.equivalents) == [7, 2, 3]  # compare price 1.0, 2.45, missing last
    assert all(i.match_grade == "A" for i in res.equivalents)
    assert 1 not in ids(res.equivalents)  # never its own equivalent


def test_xr_never_mixed_with_ir_in_grade_a(db):
    a = find_alternatives(db, db.get(Drug, 1))
    assert 5 not in ids(a.equivalents)
    xr = find_alternatives(db, db.get(Drug, 5))
    assert 1 not in ids(xr.equivalents)
    assert 5 in ids(find_alternatives(db, db.get(Drug, 1)).related)  # shown as grade C


def test_b_and_c_and_d(db):
    res = find_alternatives(db, db.get(Drug, 1))
    grades = {i.id: i.match_grade for i in res.related}
    assert grades[4] == "B" and grades[6] == "C" and grades[5] == "C"
    assert ids(res.therapeutic) == [8] and res.therapeutic[0].match_grade == "D"
    assert 10 not in ids(res.therapeutic)  # different category


def test_excluded_rows_are_never_suggested(db):
    allids = ids(find_alternatives(db, db.get(Drug, 1)).equivalents + find_alternatives(db, db.get(Drug, 1)).related)
    assert 11 not in allids


def test_insufficient_data_is_not_an_empty_list(db):
    res = find_alternatives(db, db.get(Drug, 9))
    assert res.note == "INSUFFICIENT_DATA" and res.reason == "STRENGTH_UNPARSED"
    assert res.equivalents == [] and res.related == [] and res.therapeutic == []


def test_none_found_differs_from_insufficient(db):
    res = find_alternatives(db, db.get(Drug, 10))
    assert res.note == "NONE_FOUND" and res.reason is None


def test_savings_only_when_both_prices_are_fresh_and_present(db):
    by_id = {i.id: i for i in find_alternatives(db, db.get(Drug, 1)).equivalents}
    assert by_id[2].price_difference_egp == -0.75 and by_id[2].is_cheaper is True
    assert by_id[7].price_difference_egp is None and by_id[7].price_note == "STALE_PRICE"
    assert by_id[3].price_difference_egp is None and by_id[3].price_note == "PRICE_MISSING"


def test_every_graded_item_has_evidence_and_flags(db):
    res = find_alternatives(db, db.get(Drug, 1))
    for item in res.equivalents + res.related + res.therapeutic:
        assert item.evidence.bioequivalence == "NOT_VERIFIED"
        assert item.evidence.verification_status == "PRELIMINARY"
    xr = next(i for i in res.related if i.id == 5)
    assert [f.type for f in xr.safety_flags] == ["DO_NOT_CRUSH"]


def test_confirmed_duplicate_aliases_are_hidden_from_every_alternative_grade(db):
    # A possible-duplicate flag alone must not hide an otherwise valid product.
    for canonical_id in (2, 4, 6, 8):
        db.get(Drug, canonical_id).possible_duplicate = True
    db.add_all([
        make_drug(201, "BrandB 500 legacy"),
        make_drug(
            202, "BrandD 1000 legacy", strength_display="1000 mg", strength_key="1000mg",
            equivalence_key="paracetamol|1000mg|TABLET|IMMEDIATE|ORAL",
        ),
        make_drug(
            203, "BrandF 500 syrup legacy", dosage_form="SYRUP",
            equivalence_key="paracetamol|500mg|SYRUP|IMMEDIATE|ORAL",
        ),
        make_drug(
            204, "Ibuprofen 400 legacy", active_ingredient_key="ibuprofen",
            active_ingredients=["ibuprofen"], strength_key="400mg",
            equivalence_key="ibuprofen|400mg|TABLET|IMMEDIATE|ORAL",
        ),
    ])
    db.flush()
    before = find_alternatives(db, db.get(Drug, 1))
    before_grades = {
        item.id: item.match_grade
        for item in before.equivalents + before.related + before.therapeutic
    }
    assert {drug_id: before_grades[drug_id] for drug_id in (201, 202, 203, 204)} == {
        201: "A", 202: "B", 203: "C", 204: "D",
    }

    db.add_all([
        DrugDuplicateAlias(
            duplicate_drug_id=duplicate_id,
            canonical_drug_id=canonical_id,
            reason="reviewed duplicate product",
        )
        for duplicate_id, canonical_id in ((201, 2), (202, 4), (203, 6), (204, 8))
    ])
    db.commit()

    result = find_alternatives(db, db.get(Drug, 1))
    grades = {
        item.id: item.match_grade
        for item in result.equivalents + result.related + result.therapeutic
    }
    assert not {201, 202, 203, 204} & grades.keys()
    assert {drug_id: grades[drug_id] for drug_id in (2, 4, 6, 8)} == {
        2: "A", 4: "B", 6: "C", 8: "D",
    }
