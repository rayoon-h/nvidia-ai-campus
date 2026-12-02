"""내보내기 형식 선택 대화상자 (PDF / Excel)."""
import wx


class ExportDialog(wx.Dialog):
    def __init__(self, parent, count: int):
        super().__init__(parent, title="내보내기")
        self.radio = wx.RadioBox(self, label="형식", choices=["PDF", "Excel"], majorDimension=1)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(self, label=f"확인한 영수증 {count}장을 내보내요."), 0, wx.ALL, 12)
        sizer.Add(self.radio, 0, wx.LEFT | wx.RIGHT | wx.EXPAND, 12)
        sizer.Add(self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL), 0, wx.ALL | wx.ALIGN_RIGHT, 12)
        self.SetSizerAndFit(sizer)
        self.CentreOnParent()

    def kind(self) -> str:
        return "pdf" if self.radio.GetSelection() == 0 else "excel"
