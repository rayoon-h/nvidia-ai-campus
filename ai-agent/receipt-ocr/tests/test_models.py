from app.logic import grand_total, parse_int, status_counts
from app.models import LineItem, Receipt, Status


def test_total_matches():
    r = Receipt(image_path="x.jpg", total=9400,
                items=[LineItem("a", 1, 4700), LineItem("b", 2, 2350)])
    assert r.items_total == 9400
    assert r.total_matches


def test_row_consistency_and_review():
    ok = LineItem("a", 2, 100)
    bad = LineItem("b", 2, 100, amount=300)
    assert ok.consistent and not bad.consistent
    r = Receipt(items=[bad], total=300)
    assert r.total_matches and r.needs_review


def test_parse_int():
    assert parse_int("1,200원", 0) == 1200
    assert parse_int("abc", 7) == 7


def test_summary_helpers():
    rs = [Receipt(total=100, status=Status.CONFIRMED), Receipt(total=50)]
    assert grand_total(rs) == 150
    assert status_counts(rs)[Status.PENDING] == 1


def test_missing_fields_and_review():
    ok = Receipt(store="A", date="2026-11-18", total=100, items=[LineItem("a", 1, 100)])
    assert ok.missing_fields == [] and not ok.needs_review
    for kw, key in (({"store": " "}, "store"), ({"date": "2026/11/18"}, "date"),
                    ({"date": "2026-13-40"}, "date"), ({"total": 0}, "total")):
        data = dict(store="A", date="2026-11-18", total=100, items=[LineItem("a", 1, 100)])
        data.update(kw)
        r = Receipt(**data)
        assert key in r.missing_fields and r.needs_review
