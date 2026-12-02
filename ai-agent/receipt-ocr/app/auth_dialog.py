"""API 키 입력·인증 대화상자."""
import threading

import wx

from app.auth import ApiSession, AuthError
from app.naver import NaverSession


class AuthDialog(wx.Dialog):
    def __init__(self, parent, session: ApiSession, naver_session: NaverSession | None = None):
        super().__init__(parent, title="OpenAI API 키 인증")
        self.session = session
        self.naver_session = naver_session

        self.key_input = wx.TextCtrl(self, style=wx.TE_PASSWORD | wx.TE_PROCESS_ENTER, size=(380, -1))
        self.key_input.Bind(wx.EVT_TEXT_ENTER, self._on_auth)
        self.message = wx.StaticText(self, label="")
        self.auth_btn = wx.Button(self, label="인증")
        self.close_btn = wx.Button(self, wx.ID_CANCEL, label="닫기")
        self.auth_btn.Bind(wx.EVT_BUTTON, self._on_auth)
        self.auth_btn.SetDefault()

        btns = wx.BoxSizer(wx.HORIZONTAL)
        btns.AddStretchSpacer()
        btns.Add(self.auth_btn, 0, wx.RIGHT, 6)
        btns.Add(self.close_btn)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(self, label="OpenAI API 키를 입력해 주세요. 키는 이 프로그램이 켜져 있는 동안만 기억해요."),
                  0, wx.ALL, 12)
        sizer.Add(self.key_input, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(self.message, 0, wx.ALL, 12)
        if naver_session is not None:
            self._add_naver(sizer)
        sizer.Add(btns, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self.SetSizerAndFit(sizer)
        self.CentreOnParent()

    def _add_naver(self, sizer):
        """네이버 지역 검색 키 (선택). 메모리에만 보관한다."""
        self.naver_id = wx.TextCtrl(self)
        self.naver_secret = wx.TextCtrl(self, style=wx.TE_PASSWORD)
        save = wx.Button(self, label="네이버 키 저장")
        save.Bind(wx.EVT_BUTTON, self._on_save_naver)
        self.naver_msg = wx.StaticText(self, label="입력됨" if self.naver_session.configured else "")
        grid = wx.FlexGridSizer(cols=2, vgap=6, hgap=8)
        grid.AddGrowableCol(1)
        grid.Add(wx.StaticText(self, label="Client ID"), 0, wx.ALIGN_CENTER_VERTICAL)
        grid.Add(self.naver_id, 1, wx.EXPAND)
        grid.Add(wx.StaticText(self, label="Client Secret"), 0, wx.ALIGN_CENTER_VERTICAL)
        grid.Add(self.naver_secret, 1, wx.EXPAND)
        sizer.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(wx.StaticText(self, label="네이버 지역 검색 키 (선택, 네이버 리뷰 기능에만 써요)"), 0, wx.ALL, 12)
        sizer.Add(grid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(save, 0, wx.RIGHT, 8)
        row.Add(self.naver_msg, 0, wx.ALIGN_CENTER_VERTICAL)
        sizer.Add(row, 0, wx.ALL, 12)

    def _on_save_naver(self, _event):
        cid, secret = self.naver_id.GetValue(), self.naver_secret.GetValue()
        if not cid.strip() or not secret.strip():
            self.naver_msg.SetLabel("Client ID와 Secret을 모두 입력해 주세요.")
            return
        self.naver_session.set(cid, secret)
        self.naver_id.SetValue("")
        self.naver_secret.SetValue("")  # 화면에도 남기지 않는다
        self.naver_msg.SetLabel("저장했어요 (이 프로그램을 끄면 사라져요)")

    def _on_auth(self, _event):
        key = self.key_input.GetValue()
        self.auth_btn.Disable()
        self.close_btn.Disable()
        self.message.SetForegroundColour(wx.Colour(92, 103, 117))
        self.message.SetLabel("확인하는 중...")
        self.Layout()
        threading.Thread(target=self._verify, args=(key,), daemon=True).start()

    def _verify(self, key: str):
        try:
            self.session.authenticate(key)
            error = None
        except AuthError as e:
            error = str(e)
        wx.CallAfter(self._done, error)

    def _done(self, error: str | None):
        self.key_input.SetValue("")  # 화면에도 키를 남기지 않는다
        self.auth_btn.Enable()
        self.close_btn.Enable()
        if error is None:
            self.EndModal(wx.ID_OK)
            return
        self.message.SetForegroundColour(wx.Colour(180, 35, 24))
        self.message.SetLabel(error)
        self.Layout()
        self.Fit()
