"""오른쪽: 추출 결과 폼. 사람이 검수·수정할 수 있다.

- 품목 표의 셀을 클릭하면 바로 수정된다 (품명/수량/단가/금액).
- 수량×단가가 금액과 다르거나, 품목 합계가 합계와 다르면 빨간색으로 표시한다.
"""
import wx
from wx.lib.mixins.listctrl import TextEditMixin

from app.logic import parse_int
from app.models import LineItem, Receipt, Status

COLORS = {
    "store": wx.Colour(31, 79, 216),
    "date": wx.Colour(14, 143, 107),
    "item": wx.Colour(199, 119, 0),
    "total": wx.Colour(194, 37, 92),
}
WARN_BG = wx.Colour(255, 232, 228)
WARN_FG = wx.Colour(180, 35, 24)
OK_FG = wx.Colour(14, 143, 107)
COL_NAME, COL_QTY, COL_UNIT, COL_AMOUNT = range(4)


class EditableList(wx.ListCtrl, TextEditMixin):
    """셀을 클릭해 바로 고칠 수 있는 목록."""

    def __init__(self, parent):
        wx.ListCtrl.__init__(self, parent, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        TextEditMixin.__init__(self)


class ResultFormPanel(wx.Panel):
    def __init__(self, parent, on_change=None):
        super().__init__(parent)
        self.on_change = on_change
        self.receipt: Receipt | None = None
        self.fields: dict[str, wx.TextCtrl] = {}
        self._loading = False

        grid = wx.FlexGridSizer(cols=2, vgap=6, hgap=8)
        grid.AddGrowableCol(1)
        for key, label, color in (
            ("store", "상호명", "store"),
            ("date", "날짜", "date"),
            ("payment", "결제수단", "date"),
            ("business_no", "사업자번호", "item"),
        ):
            self._add_field(grid, key, label, color, 0)
        self.field_hint = wx.StaticText(self, label="")
        self.field_hint.SetForegroundColour(WARN_FG)

        self.items = EditableList(self)
        for name, w in (("품명", 120), ("수량", 45), ("단가", 70), ("금액", 80)):
            self.items.AppendColumn(name, width=w)
        self.items.Bind(wx.EVT_LIST_END_LABEL_EDIT, self._on_cell_edited)
        self.item_hint = wx.StaticText(self, label="")
        self.item_hint.SetForegroundColour(WARN_FG)

        add = wx.Button(self, label="행 추가")
        remove = wx.Button(self, label="행 삭제")
        add.Bind(wx.EVT_BUTTON, self._on_add_row)
        remove.Bind(wx.EVT_BUTTON, self._on_remove_row)
        item_btns = wx.BoxSizer(wx.HORIZONTAL)
        item_btns.Add(add, 0, wx.RIGHT, 6)
        item_btns.Add(remove)

        totals = wx.FlexGridSizer(cols=2, vgap=6, hgap=8)
        totals.AddGrowableCol(1)
        self._add_field(totals, "vat", "부가세", "total", wx.TE_RIGHT)
        self._add_field(totals, "total", "합계", "total", wx.TE_RIGHT)
        self.match_label = wx.StaticText(self, label="")
        fit = wx.Button(self, label="합계를 품목 합계로 맞춤")
        fit.Bind(wx.EVT_BUTTON, self._on_fit_total)
        confirm = wx.Button(self, label="검수 완료")
        confirm.Bind(wx.EVT_BUTTON, self._on_confirm)
        end_btns = wx.BoxSizer(wx.HORIZONTAL)
        end_btns.Add(fit, 0, wx.RIGHT, 6)
        end_btns.Add(confirm)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(self, label="추출 결과 (틀린 값은 직접 고쳐 주세요)"), 0, wx.ALL, 6)
        sizer.Add(grid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        sizer.Add(self.field_hint, 0, wx.LEFT | wx.TOP, 8)
        sizer.Add(wx.StaticText(self, label="품목 (셀을 클릭하면 수정)"), 0, wx.LEFT | wx.TOP, 8)
        sizer.Add(self.items, 1, wx.EXPAND | wx.ALL, 8)
        sizer.Add(self.item_hint, 0, wx.LEFT | wx.BOTTOM, 8)
        sizer.Add(item_btns, 0, wx.LEFT, 8)
        sizer.Add(totals, 0, wx.EXPAND | wx.ALL, 8)
        sizer.Add(self.match_label, 0, wx.LEFT | wx.BOTTOM, 8)
        sizer.Add(end_btns, 0, wx.LEFT | wx.BOTTOM, 8)
        self.SetSizer(sizer)

    def _add_field(self, sizer, key, label, color, style):
        lbl = wx.StaticText(self, label=label)
        lbl.SetForegroundColour(COLORS[color])
        ctrl = wx.TextCtrl(self, style=style)
        ctrl.Bind(wx.EVT_TEXT, self._on_text)
        self.fields[key] = ctrl
        sizer.Add(lbl, 0, wx.ALIGN_CENTER_VERTICAL)
        sizer.Add(ctrl, 1, wx.EXPAND)

    # --- 표시 ---
    def show_receipt(self, r: Receipt):
        self.receipt = r
        self._loading = True
        for key, ctrl in self.fields.items():
            value = getattr(r, key)
            ctrl.ChangeValue(str(value) if value else "")
        self._loading = False
        self._reload_items()
        self._update_hints()

    def clear(self):
        self.receipt = None
        self._loading = True
        for ctrl in self.fields.values():
            ctrl.ChangeValue("")
            ctrl.SetBackgroundColour(wx.NullColour)
        self._loading = False
        self.items.DeleteAllItems()
        for label in (self.field_hint, self.item_hint, self.match_label):
            label.SetLabel("")

    def _fill_row(self, i: int, it: LineItem):
        self.items.SetItem(i, COL_NAME, it.name)
        self.items.SetItem(i, COL_QTY, str(it.qty))
        self.items.SetItem(i, COL_UNIT, f"{it.unit_price:,}")
        self.items.SetItem(i, COL_AMOUNT, f"{it.amount:,}")
        self.items.SetItemBackgroundColour(i, wx.NullColour if it.consistent else WARN_BG)

    def _reload_items(self):
        self.items.DeleteAllItems()
        for it in self.receipt.items:
            self._fill_row(self.items.InsertItem(self.items.GetItemCount(), ""), it)

    def _mark(self, key: str, bad: bool):
        ctrl = self.fields[key]
        ctrl.SetBackgroundColour(WARN_BG if bad else wx.NullColour)
        ctrl.Refresh()

    def _update_hints(self):
        r = self.receipt
        missing = r.missing_fields
        bad_no = "?" in r.business_no
        notes = []
        if "store" in missing:
            notes.append("상호명이 비어 있어요. 영수증을 보고 입력해 주세요.")
        if "date" in missing:
            notes.append("날짜는 2026-11-18처럼 입력해 주세요.")
        if bad_no:
            notes.append("사업자번호 일부를 읽지 못했어요. 영수증에서 확인해 주세요.")
        self.field_hint.SetLabel("\n".join(notes))
        self._mark("store", "store" in missing)
        self._mark("date", "date" in missing)
        self._mark("business_no", bad_no)

        bad_rows = [i + 1 for i, it in enumerate(r.items) if not it.consistent]
        self.item_hint.SetLabel(
            f"{', '.join(map(str, bad_rows))}번 행: 수량×단가가 금액과 달라요." if bad_rows else "")

        mismatch = bool(r.items or r.total) and not r.total_matches
        self._mark("total", "total" in missing or mismatch)
        if "total" in missing:
            self.match_label.SetForegroundColour(WARN_FG)
            self.match_label.SetLabel("합계가 비어 있어요. 영수증을 보고 입력해 주세요.")
        elif mismatch:
            self.match_label.SetForegroundColour(WARN_FG)
            self.match_label.SetLabel(f"품목 합계 {r.items_total:,}원과 합계가 달라요.")
        else:
            self.match_label.SetForegroundColour(OK_FG)
            self.match_label.SetLabel("품목 합계와 일치함")
        self.Layout()

    def _changed(self):
        self._update_hints()
        if self.on_change:
            self.on_change(self.receipt)

    # --- 편집 ---
    def _on_text(self, _event):
        if self._loading or not self.receipt:
            return
        r = self.receipt
        for key in ("store", "business_no", "date", "payment"):
            setattr(r, key, self.fields[key].GetValue())
        for key in ("vat", "total"):
            setattr(r, key, parse_int(self.fields[key].GetValue(), 0))
        self._changed()

    def _on_cell_edited(self, event):
        # 셀 값이 목록에 반영된 뒤에 읽는다.
        wx.CallAfter(self._sync_row, event.GetIndex(), event.GetColumn())

    def _sync_row(self, idx: int, col: int):
        if not self.receipt or idx >= len(self.receipt.items):
            return
        it = self.receipt.items[idx]
        text = lambda c: self.items.GetItem(idx, c).GetText()
        if col == COL_NAME:
            it.name = text(COL_NAME)
        elif col == COL_QTY:
            it.qty = max(0, parse_int(text(COL_QTY), it.qty))
            it.amount = it.qty * it.unit_price      # 수량/단가를 고치면 금액도 다시 계산
        elif col == COL_UNIT:
            it.unit_price = max(0, parse_int(text(COL_UNIT), it.unit_price))
            it.amount = it.qty * it.unit_price
        elif col == COL_AMOUNT:
            it.amount = max(0, parse_int(text(COL_AMOUNT), it.amount))
        self._fill_row(idx, it)  # 숫자 형식·잘못 입력한 값을 정리해서 다시 표시
        self._changed()

    def _on_add_row(self, _event):
        if self.receipt:
            self.receipt.items.append(LineItem("새 품목", 1, 0))
            self._reload_items()
            self._changed()

    def _on_remove_row(self, _event):
        idx = self.items.GetFirstSelected()
        if self.receipt and idx >= 0:
            del self.receipt.items[idx]
            self._reload_items()
            self._changed()

    def _on_fit_total(self, _event):
        if self.receipt:
            self.receipt.total = self.receipt.items_total
            self.fields["total"].ChangeValue(str(self.receipt.total))
            self._changed()

    def _on_confirm(self, _event):
        if not self.receipt:
            return
        if self.receipt.needs_review:
            ask = wx.MessageBox("아직 맞지 않는 값이 남아 있어요. 그래도 검수 완료로 표시할까요?",
                                "검수 완료", wx.YES_NO | wx.ICON_QUESTION, self)
            if ask != wx.YES:
                return
        self.receipt.status = Status.CONFIRMED
        self._changed()
