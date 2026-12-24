"""Acceptance check 5: opens the review page from disk in a real browser with the network blocked, answers all 150
items with one key press each, saves, and validates the saved file. Uses Edge or Chrome through its debugging port.

The answers are a machine's, so the file stays in the build folder and never becomes results/human_review.json.
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import review

PLACES = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
          r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
          "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]


def find_browser() -> str | None:
    names = ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "chrome", "msedge")
    return next((p for p in PLACES if os.path.exists(p)), None) or next(filter(None, map(shutil.which, names)), None)


class Page:
    """Just enough WebSocket (RFC 6455, text frames) to drive one tab."""

    def __init__(self, url: str):
        host, port, path = re.match(r"ws://([^:/]+):(\d+)(/.*)", url).groups()
        self.s = socket.create_connection((host, int(port)), timeout=20)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                       f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        self.buf, self.n = b"", 0
        while b"\r\n\r\n" not in self.buf:
            self.buf += self.s.recv(4096)
        head, self.buf = self.buf.split(b"\r\n\r\n", 1)
        assert b" 101 " in head.split(b"\r\n")[0], head

    def _read(self, n):
        while len(self.buf) < n:
            got = self.s.recv(65536)
            if not got:
                raise ConnectionError("browser closed the connection")
            self.buf += got
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _message(self):
        data = b""
        while True:
            a, b = self._read(2)
            size = b & 127
            if size > 125:
                size = struct.unpack(">H" if size == 126 else ">Q", self._read(2 if size == 126 else 8))[0]
            data += self._read(size)
            if a & 128:
                return data if a & 15 in (0, 1) else b"{}"

    def do(self, method, **params):
        self.n += 1
        data = json.dumps({"id": self.n, "method": method, "params": params}).encode()
        size = bytes([128 | len(data)]) if len(data) < 126 else bytes([128 | 126]) + struct.pack(">H", len(data))
        self.s.sendall(b"\x81" + size + b"\0\0\0\0" + data)  # a zero mask leaves the bytes as they are
        while True:
            m = json.loads(self._message())
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError(m["error"])
                return m["result"]

    def js(self, code):
        return self.do("Runtime.evaluate", expression=code, returnByValue=True)["result"].get("value")

    def key(self, k):
        for kind in ("keyDown", "keyUp"):
            self.do("Input.dispatchKeyEvent", type=kind, key=k, code=f"Key{k.upper()}", windowsVirtualKeyCode=ord(k.upper()))


def run(out: Path) -> dict:
    page_file = review.build(out / "review")
    text = page_file.read_text(encoding="utf-8")
    links = re.findall(r"""(?:src|href)=["'][^"']+|https?://[^"'\s]+|@import""", text)
    res = {"external_links": len(links), "browser": None, "keys_pressed": 0, "items": review.SAMPLE,
           "undo_works": False, "file_saved": False, "file_valid": False}
    exe = find_browser()
    if not exe:
        return res | {"error": "no Chrome or Edge found"}
    res["browser"] = Path(exe).stem
    down = out / "downloads"
    down.mkdir(parents=True, exist_ok=True)
    saved = down / "human_review.json"
    saved.unlink(missing_ok=True)
    profile = tempfile.mkdtemp(prefix="hinglishstress-")  # never the user's own browser profile
    proc = subprocess.Popen([exe, "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={profile}",
                             "--no-first-run", "--disable-gpu", "--no-sandbox", "--remote-allow-origins=*",
                             "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        port_file, end = Path(profile) / "DevToolsActivePort", time.time() + 30
        while not (port_file.exists() and "\n" in port_file.read_text()):
            if time.time() > end:
                raise TimeoutError("browser did not start")
            time.sleep(0.1)
        port = port_file.read_text().split("\n")[0]
        tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=10))
        page = Page(next(t for t in tabs if t["type"] == "page")["webSocketDebuggerUrl"])
        page.do("Network.enable")
        page.do("Network.setBlockedURLs", urls=["http://*", "https://*"])
        page.do("Browser.setDownloadBehavior", behavior="allow", downloadPath=str(down.resolve()))
        page.do("Page.navigate", url=page_file.resolve().as_uri())
        while page.js("document.readyState + (typeof DATA)") != "completeobject":
            if time.time() > end:
                raise TimeoutError("page did not load")
            time.sleep(0.05)
        count = lambda: page.js("Object.keys(answers).length")
        page.key("r")
        one = count()
        page.key("u")
        res["undo_works"] = one == 1 and count() == 0
        for i in range(review.SAMPLE):
            page.key("r" if i % 10 == 9 else "a")
        res["keys_pressed"], res["answered"] = review.SAMPLE, count()
        page.key("s")
        while not saved.exists() and time.time() < end + 15:
            time.sleep(0.05)
        res["file_saved"] = saved.exists()
        if saved.exists():
            data = json.loads(saved.read_text(encoding="utf-8"))
            res["file_valid"] = review.validate(data) is None
            res["rejected_in_file"] = list(data["decisions"].values()).count("reject")
        try:
            page.do("Browser.close")
        except OSError:
            pass
    except Exception as e:  # reported as a failed check, with the reason
        res["error"] = f"{type(e).__name__}: {e}"
    finally:
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        shutil.rmtree(profile, ignore_errors=True)
    return res


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1] if len(sys.argv) > 1 else "build/browser")), indent=1))
