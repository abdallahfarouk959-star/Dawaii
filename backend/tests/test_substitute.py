from app.engines.substitute import find_alternatives
from app.models import Drug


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
