"""네이버 리뷰 도우미: 장소 검색 → 지도 열기 → 리뷰 초안. 리뷰 등록은 사용자가 직접 한다."""
import os
import threading
import webbrowser

import wx

from app import naver, review
from app.models import Receipt

ERR = wx.Colour(180, 35, 24)
SUB = wx.Colour(92, 103, 117)


class ReviewDialog(wx.Dialog):
    def __init__(self, parent, receipt: Receipt, naver_session: naver.NaverSession, api_key: str):
        super().__init__(parent, title="네이버 리뷰", size=(560, 640),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.receipt, self.naver_session, self.api_key = receipt, naver_session, api_key
        self.places: list[naver.Place] = []

        self.query = wx.TextCtrl(self, value=receipt.store, style=wx.TE_PROCESS_ENTER)
        self.query.Bind(wx.EVT_TEXT_ENTER, self._on_search)
        search = wx.Button(self, label="검색")
        search.Bind(wx.EVT_BUTTON, self._on_search)
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(self.query, 1, wx.RIGHT, 6)
        row.Add(search)

        self.result = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL, size=(-1, 130))
        self.result.AppendColumn("이름", width=170)
        self.result.AppendColumn("주소", width=330)
        self.message = wx.StaticText(self, label="상호명으로 검색해서 장소를 선택해 주세요.")
        self.message.SetForegroundColour(SUB)

        open_map = wx.Button(self, label="네이버 지도에서 열기")
        open_map.Bind(wx.EVT_BUTTON, self._on_open_map)
        open_dir = wx.Button(self, label="영수증 폴더 열기")
        open_dir.Bind(wx.EVT_BUTTON, self._on_open_dir)
        links = wx.BoxSizer(wx.HORIZONTAL)
        links.Add(open_map, 0, wx.RIGHT, 6)
        links.Add(open_dir)

        self.memo = wx.TextCtrl(self, style=wx.TE_MULTILINE, size=(-1, 90))
        self.draft_btn = wx.Button(self, label="리뷰 초안 만들어 복사")
        self.draft_btn.Bind(wx.EVT_BUTTON, self._on_draft)
        self.draft = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(-1, 130))

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(self, label="1. 장소 찾기"), 0, wx.ALL, 8)
        sizer.Add(row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        sizer.Add(self.result, 0, wx.EXPAND | wx.ALL, 8)
        sizer.Add(self.message, 0, wx.LEFT | wx.RIGHT, 8)
        sizer.Add(links, 0, wx.ALL, 8)
        sizer.Add(wx.StaticText(self, label="2. 메모 (적은 내용만으로 초안을 만들어요)"), 0, wx.LEFT | wx.TOP, 8)
        sizer.Add(self.memo, 0, wx.EXPAND | wx.ALL, 8)
        sizer.Add(self.draft_btn, 0, wx.LEFT, 8)
        sizer.Add(self.draft, 1, wx.EXPAND | wx.ALL, 8)
        sizer.Add(self.CreateStdDialogButtonSizer(wx.CLOSE), 0, wx.ALL | wx.ALIGN_RIGHT, 8)
        self.SetSizer(sizer)
        self.SetEscapeId(wx.ID_CLOSE)
        self.Bind(wx.EVT_BUTTON, lambda _e: self.EndModal(wx.ID_CLOSE), id=wx.ID_CLOSE)
        self.CentreOnParent()

    def _say(self, text: str, error: bool = False):
        if not self:  # 대화상자가 이미 닫힘
            return
        self.message.SetForegroundColour(ERR if error else SUB)
        self.message.SetLabel(text)
        self.Layout()

    def _run(self, work, done):
        """work()를 스레드에서 돌리고 결과/오류 메시지를 done(result, error)로 넘긴다."""
        def target():
            try:
                result, error = work(), None
            except (naver.NaverError, review.ReviewError) as e:
                result, error = None, str(e)
            wx.CallAfter(done, result, error)
        threading.Thread(target=target, daemon=True).start()

    # --- 장소 검색 ---
    def _on_search(self, _event):
        query = self.query.GetValue()
        self._say("검색하는 중...")
        self._run(lambda: naver.search_places(self.naver_session, query), self._search_done)

    def _search_done(self, places, error):
        if not self:
            return
        self.result.DeleteAllItems()
        if error:
            self._say(error, error=True)
            return
        self.places = places
        for p in places:
            i = self.result.InsertItem(self.result.GetItemCount(), p.name)
            self.result.SetItem(i, 1, p.address)
        if places:
            self.result.Select(0)
            self._say("장소를 고른 뒤 [네이버 지도에서 열기]를 눌러 주세요.")
        else:
            self._say("검색 결과가 없어요. 상호명을 고쳐서 다시 검색해 보세요.", error=True)

    def _on_open_map(self, _event):
        idx = self.result.GetFirstSelected()
        if idx < 0:
            self._say("목록에서 장소를 먼저 선택해 주세요.", error=True)
            return
        webbrowser.open(naver.place_url(self.places[idx]))
        self._say("브라우저에서 열었어요. 리뷰 작성과 사진 첨부는 직접 해 주세요.")

    def _on_open_dir(self, _event):
        folder = os.path.dirname(os.path.abspath(self.receipt.image_path))
        if os.path.isdir(folder):
            os.startfile(folder)
        else:
            self._say("영수증 이미지가 있는 폴더를 찾을 수 없어요.", error=True)

    # --- 리뷰 초안 ---
    def _on_draft(self, _event):
        memo = self.memo.GetValue()
        self.draft_btn.Disable()
        self._say("초안을 만드는 중...")
        self._run(lambda: review.draft_review(self.api_key, self.receipt.store, memo), self._draft_done)

    def _draft_done(self, text, error):
        if not self:
            return
        self.draft_btn.Enable()
        if error:
            self._say(error, error=True)
            return
        self.draft.SetValue(text)
        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(text))
            wx.TheClipboard.Close()
            self._say("초안을 클립보드에 복사했어요. 리뷰 입력란에 붙여넣어 주세요.")
        else:
            self._say("클립보드를 열지 못했어요. 아래 초안을 직접 복사해 주세요.", error=True)
