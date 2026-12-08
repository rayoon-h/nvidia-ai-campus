"""새 콘솔 창에서 봇을 띄우고 그 콘솔에 q 키 입력 이벤트를 넣어 비상 정지를 시험한다 (Windows 전용).

python analysis/keytest.py practice [--no-force-close]
python analysis/keytest.py rehearsal [--no-force-close]
"""

import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def inject(pid, char):
    """대상 프로세스의 콘솔 입력 버퍼에 키 누름/뗌 이벤트를 쓴다."""

    class KeyEvent(ctypes.Structure):
        _fields_ = [("down", wintypes.BOOL), ("repeat", wintypes.WORD), ("vkey", wintypes.WORD),
                    ("scan", wintypes.WORD), ("char", wintypes.WCHAR), ("state", wintypes.DWORD)]

    class Record(ctypes.Structure):
        _fields_ = [("type", wintypes.WORD), ("key", KeyEvent)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = wintypes.HANDLE
    k.FreeConsole()
    if not k.AttachConsole(pid):
        raise OSError(ctypes.get_last_error(), "AttachConsole")
    handle = k.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None)
    records = (Record * 2)(Record(1, KeyEvent(True, 1, ord(char.upper()), 0, char, 0)),
                           Record(1, KeyEvent(False, 1, ord(char.upper()), 0, char, 0)))
    written = wintypes.DWORD()
    if not k.WriteConsoleInputW(wintypes.HANDLE(handle), records, 2, ctypes.byref(written)):
        raise OSError(ctypes.get_last_error(), "WriteConsoleInputW")


def main():
    mode, flags = sys.argv[1], sys.argv[2:]
    if mode == "inject":
        return inject(int(flags[0]), "q")
    if mode == "practice":
        cmd = [sys.executable, str(ROOT / "bot.py"), "--practice", *flags]
        logs, trigger, watch = ROOT / "logs", "Q1 마감 확인", 20
    else:
        cmd = [sys.executable, str(ROOT / "analysis" / "rehearsal.py"), "keys", "40", *flags]
        logs, trigger, watch = ROOT / "rehearsal" / "logs", "대회 참가 성공", 230
    before = set(logs.glob("*.md"))
    proc = subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_CONSOLE,
                            env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    log, pressed, start = None, None, time.time()
    while time.time() - start < 300:
        time.sleep(0.05)
        new = sorted(set(logs.glob("*.md")) - before)
        if new:
            log = new[-1]
        text = log.read_text(encoding="utf-8", errors="ignore") if log else ""
        if pressed is None and trigger in text:
            subprocess.run([sys.executable, __file__, "inject", str(proc.pid)], check=True)
            pressed = time.time()
            print("q 입력:", time.strftime("%H:%M:%S"))
        if pressed and (time.time() - pressed > watch or "게임 종료" in text):
            break
    time.sleep(2)
    alive = proc.poll() is None
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    sys.stdout.reconfigure(encoding="utf-8")
    keep = ("참가", "연습 시작", "=== ", "주문", "마감", "비상", "종료", "오류", "실패")
    for line in (log.read_text(encoding="utf-8") if log else "").splitlines():
        if any(w in line for w in keep) and not line.startswith(("-", "#")):
            print(" ", line[:110])
    print("프로세스 실행 중이었음:", alive)


if __name__ == "__main__":
    main()
