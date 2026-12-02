"""영수증 OCR 프로그램 진입점. 실행: python main.py"""
import wx

from app.main_frame import MainFrame


def main():
    app = wx.App()
    frame = MainFrame()
    frame.Show()
    app.MainLoop()


if __name__ == "__main__":
    main()
