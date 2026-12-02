"""PDF / Excel 내보내기 (wx 비의존). "확인" 상태의 영수증만 대상으로 한다."""
import io
import os
from datetime import date
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from PIL import Image, ImageOps
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image as PdfImage, KeepInFrame, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

from app.models import Receipt, Status

FONT_PATH = r"C:\Windows\Fonts\malgun.ttf"
FONT_NAME = "MalgunGothic"
NUM_FORMAT = "#,##0"
IMAGE_MAX_SIDE = 1000


class FontMissingError(Exception):
    pass


def eligible(receipts: list[Receipt]) -> list[Receipt]:
    return [r for r in receipts if r.status == Status.CONFIRMED]


def default_filename(kind: str, today: date | None = None) -> str:
    ext = "pdf" if kind == "pdf" else "xlsx"
    return f"영수증_정리_{(today or date.today()):%Y%m%d}.{ext}"


def _file_name(r: Receipt) -> str:
    return os.path.basename(r.image_path)


# ---------------------------------------------------------------- Excel
def export_excel(receipts: list[Receipt], path: str) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "요약"
    head = ["날짜", "상호명", "사업자번호", "결제수단", "부가세", "합계", "파일명"]
    ws.append(head)
    for r in receipts:
        ws.append([r.date, r.store, r.business_no, r.payment, r.vat, r.total, _file_name(r)])
    last = len(receipts) + 1
    ws.append(["합계", "", "", "", f"=SUM(E2:E{last})", f"=SUM(F2:F{last})", ""])
    for row in range(2, last + 2):
        ws.cell(row, 5).number_format = NUM_FORMAT
        ws.cell(row, 6).number_format = NUM_FORMAT
    for c in ws[last + 1]:
        c.font = Font(bold=True)
    _style_sheet(ws, [12, 24, 16, 10, 12, 14, 28])

    wd = wb.create_sheet("품목 상세")
    wd.append(["날짜", "상호명", "품명", "수량", "단가", "금액"])
    for r in receipts:
        for it in r.items:
            wd.append([r.date, r.store, it.name, it.qty, it.unit_price, it.amount])
    for row in range(2, wd.max_row + 1):
        for col in (4, 5, 6):
            wd.cell(row, col).number_format = NUM_FORMAT
    _style_sheet(wd, [12, 24, 28, 8, 12, 14])
    wb.save(path)


def _style_sheet(ws, widths):
    for c in ws[1]:
        c.font = Font(bold=True)
        c.alignment = Alignment(horizontal="center")
    ws.freeze_panes = "A2"
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


# ---------------------------------------------------------------- PDF
def _register_font(font_path: str):
    if not os.path.exists(font_path):
        raise FontMissingError(f"한글 글꼴 파일을 찾을 수 없어요 ({font_path}). 글꼴을 설치한 뒤 다시 시도하거나 Excel로 내보내 주세요.")
    if FONT_NAME not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(FONT_NAME, font_path))


def _small_jpeg(path: str) -> bytes | None:
    try:
        with Image.open(path) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            img.thumbnail((IMAGE_MAX_SIDE, IMAGE_MAX_SIDE))
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=80)
            return buf.getvalue()
    except Exception:
        return None


def export_pdf(receipts: list[Receipt], path: str, font_path: str = FONT_PATH) -> None:
    _register_font(font_path)
    st = lambda size, **kw: ParagraphStyle("s", fontName=FONT_NAME, fontSize=size, leading=size * 1.35,
                                           wordWrap="CJK", **kw)
    body, title, h2 = st(9), st(20), st(13)
    right = st(9, alignment=2)

    def p(text, style=body):
        return Paragraph(escape(str(text)), style)

    def table(rows, widths, num_cols=()):
        t = Table(rows, colWidths=widths, repeatRows=1)
        style = [("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                 ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E9ECEF")),
                 ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
        t.setStyle(TableStyle(style))
        return t

    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm, title="영수증 정리 내역")
    width = A4[0] - 30 * mm
    story = [p("영수증 정리 내역", title), Spacer(1, 3 * mm),
             p(f"생성일 {date.today():%Y-%m-%d}"), Spacer(1, 5 * mm)]

    rows = [[p(h) for h in ("날짜", "상호명", "사업자번호", "결제수단", "부가세", "합계")]]
    for r in receipts:
        rows.append([p(r.date), p(r.store), p(r.business_no), p(r.payment),
                     p(f"{r.vat:,}", right), p(f"{r.total:,}", right)])
    story.append(table(rows, [24 * mm, 48 * mm, 30 * mm, 20 * mm, 24 * mm, 34 * mm]))
    story += [Spacer(1, 4 * mm), p(f"총합계  {sum(r.total for r in receipts):,}원", h2)]

    for r in receipts:
        story += [PageBreak(), p(f"{r.store}  ({r.date})", h2), Spacer(1, 3 * mm)]
        rows = [[p(h) for h in ("품명", "수량", "단가", "금액")]]
        for it in r.items:
            rows.append([p(it.name), p(it.qty, right), p(f"{it.unit_price:,}", right), p(f"{it.amount:,}", right)])
        rows.append([p("합계"), "", "", p(f"{r.total:,}", right)])
        story += [table(rows, [width - 90 * mm, 20 * mm, 30 * mm, 40 * mm]), Spacer(1, 5 * mm)]
        jpeg = _small_jpeg(r.image_path)
        if jpeg:
            with Image.open(io.BytesIO(jpeg)) as im:
                w, h = im.size
            scale = min(width / w, 150 * mm / h)
            story.append(KeepInFrame(width, 150 * mm, [PdfImage(io.BytesIO(jpeg), w * scale, h * scale)]))
        else:
            story.append(p("(원본 이미지를 열 수 없어요)"))
    doc.build(story)
