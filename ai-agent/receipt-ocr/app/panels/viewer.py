"""가운데: 원본 영수증 뷰어 (wx.ScrolledWindow + wx.PaintDC)."""
import os

import wx

from app.models import Receipt


class ViewerPanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        self.receipt: Receipt | None = None
        self.image: wx.Image | None = None
        self.zoom = 1.0
        self.rotation = 0  # 90도 단위

        title = wx.StaticText(self, label="원본 영수증")
        self.canvas = wx.ScrolledWindow(self)
        self.canvas.SetBackgroundColour(wx.Colour(142, 152, 163))
        self.canvas.SetScrollRate(10, 10)
        self.canvas.Bind(wx.EVT_PAINT, self._on_paint)

        bar = wx.BoxSizer(wx.HORIZONTAL)
        for label, handler in (
            ("－", lambda _e: self._set_zoom(self.zoom / 1.25)),
            ("＋", lambda _e: self._set_zoom(self.zoom * 1.25)),
            ("창에 맞춤", lambda _e: self._set_zoom(1.0)),
            ("회전", self._on_rotate),
        ):
            btn = wx.Button(self, label=label)
            btn.Bind(wx.EVT_BUTTON, handler)
            bar.Add(btn, 0, wx.ALL, 3)
        self.zoom_label = wx.StaticText(self, label="100%")
        bar.Add(self.zoom_label, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 6)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(title, 0, wx.ALL, 6)
        sizer.Add(self.canvas, 1, wx.EXPAND)
        sizer.Add(bar, 0, wx.EXPAND)
        self.SetSizer(sizer)

    def show_receipt(self, receipt: Receipt):
        self.receipt = receipt
        self.image = None
        if receipt.image_path and os.path.exists(receipt.image_path):
            img = wx.Image(receipt.image_path)
            self.image = img if img.IsOk() else None
        self.zoom, self.rotation = 1.0, 0
        self._update_canvas()

    def clear(self):
        self.receipt = None
        self.image = None
        self._update_canvas()

    def refresh(self):
        self.canvas.Refresh()

    def _set_zoom(self, zoom: float):
        self.zoom = max(0.2, min(zoom, 5.0))
        self._update_canvas()

    def _on_rotate(self, _event):
        self.rotation = (self.rotation + 1) % 4
        self._update_canvas()

    def _scaled_bitmap(self) -> wx.Bitmap | None:
        if not self.image:
            return None
        img = self.image
        for _ in range(self.rotation):
            img = img.Rotate90(True)
        w = max(1, int(img.GetWidth() * self.zoom))
        h = max(1, int(img.GetHeight() * self.zoom))
        return wx.Bitmap(img.Scale(w, h, wx.IMAGE_QUALITY_HIGH))

    def _update_canvas(self):
        self.zoom_label.SetLabel(f"{int(self.zoom * 100)}%")
        bmp = self._scaled_bitmap()
        self.canvas.SetVirtualSize(bmp.GetSize() if bmp else wx.Size(340, 420))
        self.canvas.Refresh()

    def _on_paint(self, _event):
        dc = wx.PaintDC(self.canvas)
        self.canvas.DoPrepareDC(dc)
        bmp = self._scaled_bitmap()
        if bmp:
            dc.DrawBitmap(bmp, 0, 0)
