"""메인 창: 메뉴 / 툴바 / 3분할 본문 / 하단 버튼 / 상태바."""
import os
import threading

import wx

from app import config, exporter, extractor
from app.auth import ApiSession, AuthError
from app.auth_dialog import AuthDialog
from app.export_dialog import ExportDialog
from app.naver import NaverSession
from app.review_dialog import ReviewDialog
from app.loader import TempStore, load_paths
from app.logic import grand_total, status_counts
from app.models import Receipt, Status
from app.panels.receipt_list import ReceiptListPanel
from app.panels.result_form import ResultFormPanel
from app.panels.viewer import ViewerPanel

IMAGE_WILDCARD = "이미지·ZIP (*.jpg;*.jpeg;*.png;*.zip)|*.jpg;*.jpeg;*.png;*.zip"


class MainFrame(wx.Frame):
    def __init__(self):
        super().__init__(None, title="영수증 OCR", size=(1280, 760))
        self.current: Receipt | None = None
        self.session = ApiSession()
        self.naver = NaverSession()
        self.temp = TempStore()
        self.running = False
        self.stop_event = threading.Event()
        self.failures: list[tuple[str, str]] = []
        self.Bind(wx.EVT_CLOSE, self._on_close)

        self._build_menu()
        self._build_body()
        self.CreateStatusBar(3)
        self.SetStatusWidths([-1, 200, 110])
        self.SetStatusText("준비됨")
        self._update_lock()
        self.Centre()
        self._env_mtime = config.mtime()
        self._auth_busy = False
        self.env_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._check_env, self.env_timer)
        self.env_timer.Start(2000)  # .env를 저장하면 2초 안에 반영
        wx.CallAfter(self._startup)

    # --- 구성 ---
    def _build_menu(self):
        menubar = wx.MenuBar()
        file_menu = wx.Menu()
        self.menu_add = file_menu.Append(wx.ID_OPEN, "이미지 추가(&O)")
        self.Bind(wx.EVT_MENU, self.on_add_images, self.menu_add)
        self.Bind(wx.EVT_MENU, lambda e: self.Close(), file_menu.Append(wx.ID_EXIT, "끝내기(&X)"))
        menubar.Append(file_menu, "파일(&F)")
        self.SetMenuBar(menubar)

    def _button(self, parent, label, handler):
        btn = wx.Button(parent, label=label)
        btn.Bind(wx.EVT_BUTTON, handler)
        return btn

    def _build_body(self):
        # 툴바
        tool = wx.Panel(self)
        bar = wx.BoxSizer(wx.HORIZONTAL)
        self.locked_buttons = []  # 인증 전에는 잠그는 버튼
        for label, handler in (
            ("이미지 추가", self.on_add_images),
            ("폴더 추가", self.on_add_folder),
            ("텍스트 인식 실행", self.on_recognize),
            ("전체 인식", self.on_recognize_all),
        ):
            btn = self._button(tool, label, handler)
            self.locked_buttons.append(btn)
            bar.Add(btn, 0, wx.ALL, 4)
        self.stop_btn = self._button(tool, "중지", self.on_stop)
        bar.Add(self.stop_btn, 0, wx.ALL, 4)
        bar.AddStretchSpacer()
        bar.Add(wx.StaticText(tool, label="인식 엔진"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        bar.Add(wx.Choice(tool, choices=["OpenAI Vision"]), 0, wx.ALIGN_CENTER_VERTICAL)
        bar.Add(self._button(tool, "설정", self.on_settings), 0, wx.ALL, 4)
        self.clear_key_btn = self._button(tool, "키 삭제", self.on_clear_key)
        bar.Add(self.clear_key_btn, 0, wx.ALL, 4)
        tool.SetSizer(bar)

        # 3분할 본문
        self.splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE)
        right = wx.SplitterWindow(self.splitter, style=wx.SP_LIVE_UPDATE)
        self.list_panel = ReceiptListPanel(
            self.splitter, on_select=self.on_select, on_delete=self.on_delete_receipt,
            on_drop=self.on_drop_files)
        self.viewer = ViewerPanel(right)
        self.form = ResultFormPanel(right, on_change=self.on_form_change)
        right.SplitVertically(self.viewer, self.form, 600)
        right.SetMinimumPaneSize(250)
        self.splitter.SplitVertically(self.list_panel, right, 240)
        self.splitter.SetMinimumPaneSize(180)

        # 하단 버튼
        act = wx.Panel(self)
        row = wx.BoxSizer(wx.HORIZONTAL)
        self.summary = wx.StaticText(act, label="")
        row.Add(self.summary, 1, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 8)
        row.Add(self._button(act, "이전", lambda e: self._move(-1)), 0, wx.ALL, 6)
        row.Add(self._button(act, "다음 영수증", lambda e: self._move(1)), 0, wx.ALL, 6)
        row.Add(self._button(act, "내보내기 미리보기", self.on_preview), 0, wx.ALL, 6)
        self.review_btn = self._button(act, "네이버 리뷰", self.on_review)
        row.Add(self.review_btn, 0, wx.ALL, 6)
        export_btn = self._button(act, "내보내기", self.on_export)
        self.locked_buttons.append(export_btn)
        row.Add(export_btn, 0, wx.ALL, 6)
        act.SetSizer(row)

        root = wx.BoxSizer(wx.VERTICAL)
        root.Add(tool, 0, wx.EXPAND)
        root.Add(self.splitter, 1, wx.EXPAND)
        root.Add(act, 0, wx.EXPAND)
        self.SetSizer(root)

    # --- 목록/선택 ---
    def on_select(self, receipt: Receipt):
        self.current = receipt
        self._update_review_btn()
        self.viewer.show_receipt(receipt)
        self.form.show_receipt(receipt)

    def on_form_change(self, receipt: Receipt):
        self.viewer.refresh()
        self.list_panel.refresh_row(receipt)
        self._update_summary()
        self.SetStatusText("수정됨", 1)

    def _update_review_btn(self):
        r = self.current
        self.review_btn.Enable(bool(r and r.status == Status.CONFIRMED and self.session.authenticated))

    def on_review(self, _event):
        if not self.current or not self.session.authenticated:
            return
        with ReviewDialog(self, self.current, self.naver, self.session.key) as dlg:
            dlg.ShowModal()

    def _update_summary(self):
        self._update_review_btn()
        rs = self.list_panel.receipts
        c = status_counts(rs)
        self.summary.SetLabel(
            f"확인 {c[Status.CONFIRMED]} · 검토 필요 {c[Status.REVIEW]} · 대기 {c[Status.PENDING]}")
        self.SetStatusText(f"합계 총 {grand_total(rs):,}원", 1)

    def _move(self, step: int):
        idx = self.list_panel.selected_index()
        if idx < 0 and self.list_panel.receipts:
            idx = 0 - step if step > 0 else 0
        target = idx + step
        if 0 <= target < len(self.list_panel.receipts):
            self.list_panel.select(target)
        else:
            self.SetStatusText("더 이동할 영수증이 없어요.")

    # --- 툴바 버튼 ---
    def on_add_images(self, _event):
        with wx.FileDialog(self, "이미지 선택", wildcard=IMAGE_WILDCARD,
                           style=wx.FD_OPEN | wx.FD_MULTIPLE | wx.FD_FILE_MUST_EXIST) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            paths = dlg.GetPaths()
        self._add_paths(paths)

    def on_add_folder(self, _event):
        with wx.DirDialog(self, "폴더 선택") as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path = dlg.GetPath()
        self._add_paths([path])

    def on_drop_files(self, paths):
        if self.running:
            self.SetStatusText("인식이 끝난 뒤에 추가할 수 있어요.")
            return
        if not self.session.authenticated:
            self.SetStatusText("인증 후에 추가할 수 있어요. [설정]에서 API 키를 인증해 주세요.")
            return
        self._add_paths(paths)

    def _add_paths(self, paths):
        with wx.BusyCursor():
            res = load_paths(paths, [r.image_path for r in self.list_panel.receipts], self.temp)
        for path in res.added:
            self.list_panel.add_receipt(Receipt(image_path=path))
        if res.added:
            self._after_add()
        else:
            self.SetStatusText("추가된 이미지가 없어요.")
        if res.skipped:
            shown = "\n".join(f"- {n}: {why}" for n, why in res.skipped[:10])
            more = f"\n외 {len(res.skipped) - 10}개" if len(res.skipped) > 10 else ""
            wx.MessageBox(f"{len(res.skipped)}개는 건너뛰었어요.\n{shown}{more}\n\n"
                          "파일을 확인한 뒤 다시 추가해 주세요.",
                          "일부 파일을 추가하지 못했어요", wx.OK | wx.ICON_INFORMATION, self)

    def on_delete_receipt(self):
        idx = self.list_panel.remove_selected()
        if idx < 0:
            self.SetStatusText("지울 영수증을 목록에서 선택해 주세요.")
            return
        if self.list_panel.receipts:
            self.list_panel.select(min(idx, len(self.list_panel.receipts) - 1))
        else:
            self.current = None
            self.viewer.clear()
            self.form.clear()
        self._update_summary()
        self.SetStatusText("목록에서 지웠어요.")

    def _on_close(self, event):
        self.stop_event.set()
        self.temp.cleanup()
        event.Skip()

    def _after_add(self):
        self._update_summary()
        if self.list_panel.selected_index() < 0:
            self.list_panel.select(0)
        self.SetStatusText(f"{len(self.list_panel.receipts)}장 있음. [텍스트 인식 실행]을 눌러 주세요.")

    # --- 인식 (백그라운드 스레드) ---
    def on_recognize(self, _event):
        r = self.current
        if not r:
            wx.MessageBox("왼쪽 목록에서 영수증을 먼저 선택해 주세요.", "알림", wx.OK | wx.ICON_INFORMATION, self)
        elif not extractor.can_recognize(r):
            self.SetStatusText("이미 인식한 영수증이에요. 값이 틀렸다면 오른쪽에서 직접 고쳐 주세요.")
        else:
            self._start_recognize([r])

    def on_recognize_all(self, _event):
        targets = [r for r in self.list_panel.receipts if r.status == Status.PENDING]
        if not targets:
            wx.MessageBox("인식할 대기 영수증이 없어요. 이미지를 추가하거나, 실패한 영수증은 선택해서 [텍스트 인식 실행]을 눌러 주세요.",
                          "알림", wx.OK | wx.ICON_INFORMATION, self)
            return
        self._start_recognize(targets)

    def on_stop(self, _event):
        self.stop_event.set()
        self.SetStatusText("중지하는 중... 진행 중인 1장은 끝까지 기다려요.")

    def _start_recognize(self, targets):
        if self.running or not self.session.authenticated:
            return
        self.running = True
        self.stop_event = threading.Event()
        self.failures = []
        self._update_lock()
        threading.Thread(target=self._worker, args=(self.session.key, targets), daemon=True).start()

    def _worker(self, key, targets):
        total = len(targets)
        done = 0
        for n, receipt in enumerate(targets, 1):
            if self.stop_event.is_set():
                break
            name = os.path.basename(receipt.image_path)
            wx.CallAfter(self.SetStatusText, f"인식 중 {n}/{total}: {name}")
            try:
                fields, error = extractor.extract(key, receipt.image_path), None
            except extractor.ExtractError as e:
                fields, error = None, str(e)
            wx.CallAfter(self._on_result, receipt, name, fields, error)
            done += 1
        wx.CallAfter(self._on_finished, done, total)

    def _on_result(self, receipt, name, fields, error):
        if fields is not None:
            extractor.apply_result(receipt, fields)
        else:
            receipt.status = Status.FAILED
            self.failures.append((name, error))
        self.list_panel.refresh_row(receipt)
        if receipt is self.current:
            self.form.show_receipt(receipt)
        self._update_summary()

    def _on_finished(self, done, total):
        self.running = False
        self._update_lock()
        stopped = " (중지함)" if done < total else ""
        self.SetStatusText(f"{done}/{total}장 처리 끝{stopped}. 실패 {len(self.failures)}장")
        if self.failures:
            shown = "\n".join(f"- {n}: {why}" for n, why in self.failures[:10])
            wx.MessageBox(f"{len(self.failures)}장은 인식하지 못했어요.\n{shown}\n\n"
                          "목록에서 선택한 뒤 [텍스트 인식 실행]으로 다시 시도할 수 있어요.",
                          "일부 영수증을 인식하지 못했어요", wx.OK | wx.ICON_WARNING, self)

    # --- .env 키 ---
    def _startup(self):
        if config.get_openai_key():
            self._auth_from_env(open_dialog_on_fail=True)
        else:
            self.open_auth()

    def _check_env(self, _event):
        m = config.mtime()
        if m == self._env_mtime:
            return
        self._env_mtime = m
        key = config.get_openai_key()
        if key and key != self.session.key and not self.running:
            self._auth_from_env()

    def _auth_from_env(self, open_dialog_on_fail=False):
        key = config.get_openai_key()
        if not key or self._auth_busy:
            return
        self._auth_busy = True
        self.SetStatusText(".env의 API 키를 확인하는 중...")

        def work():
            try:
                self.session.authenticate(key)
                error = None
            except AuthError as e:
                error = str(e)
            wx.CallAfter(self._env_auth_done, error, open_dialog_on_fail)
        threading.Thread(target=work, daemon=True).start()

    def _env_auth_done(self, error, open_dialog_on_fail):
        self._auth_busy = False
        self._update_lock()
        if error is None:
            self.SetStatusText(".env의 API 키로 인증했어요.")
            return
        self.SetStatusText(f".env의 키를 쓸 수 없어요. {error}")
        if open_dialog_on_fail:
            self.open_auth()

    def on_settings(self, _event):
        self.open_auth()

    def open_auth(self):
        with AuthDialog(self, self.session, self.naver) as dlg:
            dlg.ShowModal()
        self._update_lock()

    def on_clear_key(self, _event):
        self.session.clear()
        self.naver.clear()
        self._update_lock()
        self.SetStatusText("API 키를 지웠어요. 다시 쓰려면 [설정]에서 인증해 주세요.")

    def _update_lock(self):
        ok = self.session.authenticated
        for btn in self.locked_buttons:
            btn.Enable(ok and not self.running)
        self.stop_btn.Enable(self.running)
        self.list_panel.delete_btn.Enable(not self.running)
        self.menu_add.Enable(ok and not self.running)
        self.clear_key_btn.Enable(ok)
        self.SetStatusText("인증됨" if ok else "인증 안 됨", 2)
        self._update_review_btn()

    # --- 하단 버튼 ---
    def on_preview(self, _event):
        rs = self.list_panel.receipts
        inc = exporter.eligible(rs)
        if not inc:
            wx.MessageBox("내보낼 영수증이 없어요. 검수를 마친 영수증은 [검수 완료]를 눌러 '확인' 상태로 바꿔 주세요.",
                          "내보내기 미리보기", wx.OK | wx.ICON_INFORMATION, self)
            return
        lines = "\n".join(f"- {r.date}  {r.title}  {r.total:,}원" for r in inc)
        skipped = len(rs) - len(inc)
        note = f"\n\n확인 상태가 아니라 제외되는 영수증: {skipped}장" if skipped else ""
        wx.MessageBox(f"내보낼 영수증 {len(inc)}장\n{lines}\n\n총합계 {grand_total(inc):,}원{note}",
                      "내보내기 미리보기", wx.OK | wx.ICON_INFORMATION, self)

    def on_export(self, _event):
        rs = self.list_panel.receipts
        inc = exporter.eligible(rs)
        if not inc:
            wx.MessageBox("내보낼 수 있는 영수증이 없어요. 내용을 검수한 뒤 [검수 완료]를 눌러 '확인' 상태로 바꿔 주세요.",
                          "내보내기", wx.OK | wx.ICON_INFORMATION, self)
            return
        skipped = len(rs) - len(inc)
        if skipped and wx.MessageBox(
                f"확인 상태가 아닌 영수증 {skipped}장은 빠져요. 나머지 {len(inc)}장만 내보낼까요?",
                "내보내기", wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
            return
        with ExportDialog(self, len(inc)) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            kind = dlg.kind()
        wildcard = "PDF (*.pdf)|*.pdf" if kind == "pdf" else "Excel (*.xlsx)|*.xlsx"
        with wx.FileDialog(self, "저장 위치", wildcard=wildcard, defaultFile=exporter.default_filename(kind),
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path = dlg.GetPath()
        try:
            with wx.BusyCursor():
                (exporter.export_pdf if kind == "pdf" else exporter.export_excel)(inc, path)
        except exporter.FontMissingError as e:
            wx.MessageBox(str(e), "내보내기를 하지 못했어요", wx.OK | wx.ICON_ERROR, self)
            return
        except OSError:
            wx.MessageBox("파일을 저장하지 못했어요. 같은 이름의 파일이 열려 있으면 닫고, 저장 위치를 바꿔 다시 시도해 주세요.",
                          "내보내기를 하지 못했어요", wx.OK | wx.ICON_ERROR, self)
            return
        for r in inc:
            r.status = Status.DONE
            self.list_panel.refresh_row(r)
        self._update_summary()
        self.SetStatusText(f"{len(inc)}장을 내보냈어요.")
        wx.MessageBox(f"저장했어요.\n{path}", "내보내기 완료", wx.OK | wx.ICON_INFORMATION, self)
