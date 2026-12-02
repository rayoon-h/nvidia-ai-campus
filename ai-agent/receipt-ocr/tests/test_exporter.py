import os
from datetime import date

import pytest
from openpyxl import load_workbook
from PIL import Image

from app import exporter
from app.models import LineItem, Receipt, Status


@pytest.fixture
def receipts(tmp_path):
    img = tmp_path / "r1.jpg"
    Image.new("RGB", (800, 1200), "white").save(img)
    a = Receipt(image_path=str(img), store="스타벅스 강남R점", business_no="211-86-50036",
                date="2026-11-18", payment="카드", vat=2018, total=22200, status=Status.CONFIRMED,
                items=[LineItem("아메리카노 T", 1, 4700), LineItem("카페라떼 T", 2, 5500),
                       LineItem("치즈케이크", 1, 6500)])
    b = Receipt(image_path=str(tmp_path / "missing.jpg"), store="한솥도시락", date="2026-11-19",
                payment="카드", vat=800, total=8800, status=Status.CONFIRMED,
                items=[LineItem("치킨마요 " * 20, 2, 4400)])
    return [a, b]


def test_eligible_and_filename():
    rs = [Receipt(status=Status.CONFIRMED), Receipt(status=Status.REVIEW), Receipt(status=Status.DONE)]
    assert len(exporter.eligible(rs)) == 1
    assert exporter.default_filename("pdf", date(2026, 12, 2)) == "영수증_정리_20261202.pdf"
    assert exporter.default_filename("excel", date(2026, 12, 2)).endswith("20261202.xlsx")


def test_export_excel(receipts, tmp_path):
    out = str(tmp_path / "o.xlsx")
    exporter.export_excel(receipts, out)
    wb = load_workbook(out)
    assert wb.sheetnames == ["요약", "품목 상세"]
    ws = wb["요약"]
    assert [c.value for c in ws[1]][:3] == ["날짜", "상호명", "사업자번호"]
    assert ws["F2"].value == 22200 and ws["F2"].number_format == "#,##0"
    assert ws["F4"].value == "=SUM(F2:F3)" and ws["A1"].font.bold and ws.freeze_panes == "A2"
    assert ws["G2"].value == "r1.jpg"
    detail = wb["품목 상세"]
    assert detail.max_row == 1 + 3 + 1 and detail["C3"].value == "카페라떼 T"


@pytest.mark.skipif(not os.path.exists(exporter.FONT_PATH), reason="맑은 고딕 없음")
def test_export_pdf(receipts, tmp_path):
    out = tmp_path / "o.pdf"
    exporter.export_pdf(receipts, str(out))
    data = out.read_bytes()
    assert data.startswith(b"%PDF") and data.count(b"/Type /Page\n") + data.count(b"/Type /Page ") >= 3


def test_pdf_missing_font(receipts, tmp_path):
    with pytest.raises(exporter.FontMissingError):
        exporter.export_pdf(receipts, str(tmp_path / "o.pdf"), font_path=str(tmp_path / "none.ttf"))
