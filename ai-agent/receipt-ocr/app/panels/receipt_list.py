"""왼쪽: 영수증 목록 (wx.ListCtrl)."""
import wx

from app.models import Receipt


class _DropTarget(wx.FileDropTarget):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def OnDropFiles(self, _x, _y, filenames):
        self.callback(list(filenames))
        return True


class ReceiptListPanel(wx.Panel):
    def __init__(self, parent, on_select=None, on_delete=None, on_drop=None):
        super().__init__(parent)
        self.on_select = on_select
        self.on_delete = on_delete
        self.receipts: list[Receipt] = []

        self.title = wx.StaticText(self, label="영수증 (0장)")
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        self.list.AppendColumn("상호 / 파일", width=150)
        self.list.AppendColumn("상태", width=50)
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, self._on_selected)

        if on_drop:
            self.list.SetDropTarget(_DropTarget(on_drop))
        hint = wx.StaticText(self, label="이미지·폴더·ZIP을 여기에 끌어다 놓으세요")
        hint.SetForegroundColour(wx.Colour(92, 103, 117))
        self.delete_btn = wx.Button(self, label="삭제")
        self.delete_btn.Bind(wx.EVT_BUTTON, self._on_delete_clicked)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.title, 0, wx.ALL, 6)
        sizer.Add(self.list, 1, wx.EXPAND)
        sizer.Add(self.delete_btn, 0, wx.ALL, 6)
        sizer.Add(hint, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        self.SetSizer(sizer)

    def add_receipt(self, receipt: Receipt):
        self.receipts.append(receipt)
        idx = self.list.InsertItem(self.list.GetItemCount(), receipt.title)
        self.list.SetItem(idx, 1, receipt.status.value)
        self.title.SetLabel(f"영수증 ({len(self.receipts)}장)")

    def refresh_row(self, receipt: Receipt):
        idx = self.receipts.index(receipt)
        self.list.SetItem(idx, 0, receipt.title)
        self.list.SetItem(idx, 1, receipt.status.value)

    def selected_index(self) -> int:
        return self.list.GetFirstSelected()

    def select(self, index: int):
        if 0 <= index < len(self.receipts):
            self.list.Select(index)
            self.list.EnsureVisible(index)

    def remove_selected(self) -> int:
        """선택한 영수증을 목록에서 지우고, 지운 위치를 돌려준다. 선택이 없으면 -1."""
        idx = self.list.GetFirstSelected()
        if idx < 0:
            return -1
        self.list.DeleteItem(idx)
        del self.receipts[idx]
        self.title.SetLabel(f"영수증 ({len(self.receipts)}장)")
        return idx

    def _on_delete_clicked(self, _event):
        if self.on_delete:
            self.on_delete()

    def _on_selected(self, event):
        if self.on_select:
            self.on_select(self.receipts[event.GetIndex()])
