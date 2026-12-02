#!/usr/bin/env python3
"""Capture desktop/mobile light/dark screenshots or candidate comparison sheets using local Chrome/Chromium CDP."""
import argparse
import base64
import hashlib
import html
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

VIEWPORTS = {
    "desktop": {"width": 1440, "height": 900, "mobile": False, "scale": 2},
    "mobile": {"width": 390, "height": 844, "mobile": True, "scale": 2},
}
THEMES = ("light", "dark")
ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

BROWSER_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "msedge",
)

DIAGNOSTICS_JS = r"""(() => {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const overflowX = Math.max(0, Math.round(document.documentElement.scrollWidth - vw));
  const brokenImages = Array.from(document.querySelectorAll('img')).filter(
    img => !img.complete || img.naturalWidth === 0
  ).length;
  const externalArrowInPage = Array.from(document.querySelectorAll('a, button, [role="button"]')).filter(el => {
    const style = getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0) return false;
    const txt = (el.textContent || '').trim();
    if (!txt.includes('↗')) return false;
    const href = (el.getAttribute('href') || '').trim();
    const target = (el.getAttribute('target') || '').trim();
    return !(target === '_blank' || /^https?:\/\//i.test(href));
  }).length;

  let effectiveBottom = vh;
  const bottomBars = [];
  for (const el of document.querySelectorAll('*')) {
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || Number(st.opacity) === 0) continue;
    if (st.position === 'fixed' || st.position === 'sticky') {
      const r = el.getBoundingClientRect();
      if (r.height > 20 && r.height < vh * 0.25 && r.bottom >= vh - 8 && r.width >= vw * 0.6) {
        effectiveBottom = Math.min(effectiveBottom, r.top);
        bottomBars.push(el);
      }
    }
  }
  const insideBottomBar = (el) => bottomBars.some(bar => bar === el || bar.contains(el));

  let maxContentBottom = 0;
  if (document.body) {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (!node.nodeValue || !node.nodeValue.trim()) continue;
      const parent = node.parentElement;
      if (!parent || insideBottomBar(parent)) continue;
      const st = getComputedStyle(parent);
      if (st.display === 'none' || st.visibility === 'hidden' || Number(st.opacity) === 0) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      const r = range.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && r.top < effectiveBottom) {
        maxContentBottom = Math.max(maxContentBottom, r.bottom);
      }
    }
    for (const el of document.querySelectorAll('img, svg, canvas, video, button, input, select, textarea, hr')) {
      if (insideBottomBar(el)) continue;
      const st = getComputedStyle(el);
      if (st.display === 'none' || st.visibility === 'hidden' || Number(st.opacity) === 0) continue;
      const r = el.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && r.top < effectiveBottom) {
        maxContentBottom = Math.max(maxContentBottom, r.bottom);
      }
    }
    for (const el of document.querySelectorAll('section, article, main > div, li, figure, footer')) {
      if (insideBottomBar(el)) continue;
      const st = getComputedStyle(el);
      if (st.display === 'none' || st.visibility === 'hidden' || Number(st.opacity) === 0) continue;
      const r = el.getBoundingClientRect();
      if (r.height > 16 && r.height < vh * 0.88 && r.top < effectiveBottom && r.bottom <= effectiveBottom + 4) {
        const hasBgOrBorder = (st.backgroundColor && st.backgroundColor !== 'rgba(0, 0, 0, 0)' && st.backgroundColor !== 'transparent')
          || parseFloat(st.borderBottomWidth) > 0;
        if (hasBgOrBorder && (el.textContent || '').trim().length > 0) {
          maxContentBottom = Math.max(maxContentBottom, r.bottom);
        }
      }
    }
  }
  const scrollH = Math.max(
    document.documentElement ? document.documentElement.scrollHeight : 0,
    document.body ? document.body.scrollHeight : 0
  );
  let bottomVoidRatio = 0;
  if (scrollH <= vh + 4 && maxContentBottom > 0 && maxContentBottom < effectiveBottom) {
    bottomVoidRatio = Number(((effectiveBottom - maxContentBottom) / vh).toFixed(3));
  }
  const resizableTextareas = Array.from(document.querySelectorAll('textarea')).filter(el => {
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || Number(st.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && st.resize !== 'none';
  }).length;
  let canvasSaturation = 0;
  try {
    const bgStr = getComputedStyle(document.body).backgroundColor || getComputedStyle(document.documentElement).backgroundColor || '';
    const m = bgStr.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
    if (m) {
      const r = Number(m[1]) / 255, g = Number(m[2]) / 255, b = Number(m[3]) / 255;
      const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2;
      const d = mx - mn;
      if (l > 0.75 && d >= 8 / 255) {
        const s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn);
        canvasSaturation = Math.round(s * 100);
      }
    }
  } catch (e) {}
  let bottomClippedAtEnd = 0;
  if (bottomBars.length > 0 && document.body) {
    const prevY = window.scrollY;
    const maxY = Math.max(0, scrollH - vh);
    if (maxY > 0) window.scrollTo(0, maxY);
    let barTop = vh;
    for (const bar of bottomBars) {
      barTop = Math.min(barTop, bar.getBoundingClientRect().top);
    }
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (!node.nodeValue || !node.nodeValue.trim()) continue;
      const parent = node.parentElement;
      if (!parent || insideBottomBar(parent)) continue;
      const st = getComputedStyle(parent);
      if (st.display === 'none' || st.visibility === 'hidden' || Number(st.opacity) === 0) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      const r = range.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && r.bottom > barTop + 3 && r.top < vh) {
        bottomClippedAtEnd++;
      }
    }
    if (maxY > 0) window.scrollTo(0, prevY);
  }
  let waistGapPx = 0;
  if (scrollH <= vh + 4 && document.body) {
    for (const el of document.querySelectorAll('footer, nav, [class*="dock"], [class*="bar"]')) {
      const st = getComputedStyle(el);
      if (st.display === 'none' || st.visibility === 'hidden') continue;
      const r = el.getBoundingClientRect();
      if (r.height > 28 && r.bottom >= vh - 12 && r.width >= vw * 0.6 && el.previousElementSibling) {
        const prevR = el.previousElementSibling.getBoundingClientRect();
        if (prevR.height > 0 && r.top - prevR.bottom > 72) {
          waistGapPx = Math.max(waistGapPx, Math.round(r.top - prevR.bottom));
        }
      }
    }
  }
  return { overflowX, brokenImages, externalArrowInPage, bottomVoidRatio, hasBottomBar: bottomBars.length > 0, waistGapPx, bottomClippedAtEnd, resizableTextareas, canvasSaturation };
})()"""


def find_browser(explicit: str | None) -> str:
    if explicit:
        path = Path(explicit)
        if path.is_file():
            return str(path)
        found = shutil.which(explicit)
        if found:
            return found
        raise ValueError(f"找不到指定的浏览器：{explicit}")
    for candidate in BROWSER_CANDIDATES:
        if os.path.isabs(candidate) and Path(candidate).is_file():
            return candidate
        found = shutil.which(candidate)
        if found:
            return found
    raise ValueError("未找到本地 Chrome / Chromium / Edge，请使用 --browser 指定可执行文件路径")


def is_ideas_manifest(target: str) -> bool:
    if target.startswith(("http://", "https://", "file://")):
        return False
    return Path(target).suffix.lower() == ".json"


def resolve_target_url(target: str) -> str:
    if target.startswith(("http://", "https://", "file://")):
        return target
    path = Path(target).expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"找不到目标文件：{target}")
    return path.as_uri()


def read_ideas_manifest(manifest_path: Path) -> dict:
    resolved = manifest_path.expanduser().resolve()
    if not resolved.is_file():
        raise ValueError(f"找不到候选清单：{manifest_path}")
    raw = json.loads(resolved.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("ideas.json 顶层需要是对象")
    title = raw.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("ideas.json 缺少有效的 title")
    entries = raw.get("ideas")
    if not isinstance(entries, list) or not entries:
        raise ValueError("ideas.json 的 ideas 至少需要一个候选")
    root = resolved.parent
    used = set()
    ideas = []
    default_action = str(raw.get("previewAction", "")).strip()
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            raise ValueError(f"第 {index} 版需要是对象")
        cid = str(entry.get("id", "")).strip()
        if not ID_RE.fullmatch(cid) or cid in used:
            raise ValueError(f"候选 id 无效或重复：{cid}")
        used.add(cid)
        name = str(entry.get("name", "")).strip()
        if not name:
            raise ValueError(f"第 {index} 版缺少 name")
        rel = Path(str(entry.get("file", "")).strip())
        candidate = (root / rel).resolve()
        if rel.is_absolute() or root not in candidate.parents or candidate.suffix.lower() != ".html" or not candidate.is_file():
            raise ValueError(f"候选 HTML 文件无效或不存在：{rel}")
        action = str(entry.get("previewAction", default_action)).strip()
        ideas.append({
            "id": cid,
            "name": name,
            "approach": str(entry.get("approach", "")).strip(),
            "previewAction": action,
            "path": candidate,
            "url": candidate.as_uri(),
        })
    viewport = raw.get("viewport")
    if viewport not in VIEWPORTS:
        viewport = None
    return {"title": title.strip(), "viewport": viewport, "ideas": ideas}


def pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class CdpClient:
    """Minimal zero-dependency RFC 6455 WebSocket client for Chrome DevTools Protocol."""

    def __init__(self, ws_url: str, timeout: float = 20.0):
        if not ws_url.startswith("ws://"):
            raise ValueError(f"不支持的 WebSocket 地址：{ws_url}")
        without_scheme = ws_url[5:]
        host_port, _, path = without_scheme.partition("/")
        host, _, port_str = host_port.partition(":")
        port = int(port_str or "80")
        ws_path = "/" + path

        self._sock = socket.create_connection((host, port), timeout=timeout)
        self._sock.settimeout(timeout)
        self._buf = bytearray()
        self._next_id = 1
        self._events: list[dict] = []

        key = base64.b64encode(os.urandom(16)).decode("ascii")
        handshake = (
            f"GET {ws_path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self._sock.sendall(handshake.encode("ascii"))
        header = self._read_until(b"\r\n\r\n")
        if b"101" not in header.splitlines()[0]:
            raise RuntimeError(f"CDP WebSocket 握手失败：{header.decode('utf-8', 'replace')}")

        expected = base64.b64encode(
            hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()
        ).decode("ascii")
        if expected.encode("ascii") not in header:
            raise RuntimeError("CDP WebSocket 握手校验失败")

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass

    def _read_exact(self, n: int) -> bytes:
        while len(self._buf) < n:
            chunk = self._sock.recv(65536)
            if not chunk:
                raise RuntimeError("CDP 连接意外关闭")
            self._buf.extend(chunk)
        out = bytes(self._buf[:n])
        del self._buf[:n]
        return out

    def _read_until(self, marker: bytes) -> bytes:
        while True:
            idx = self._buf.find(marker)
            if idx != -1:
                end = idx + len(marker)
                out = bytes(self._buf[:end])
                del self._buf[:end]
                return out
            chunk = self._sock.recv(4096)
            if not chunk:
                raise RuntimeError("读取 CDP 响应头失败")
            self._buf.extend(chunk)

    def _send_text(self, text: str) -> None:
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self._sock.sendall(bytes(header) + masked)

    def _recv_message(self) -> dict:
        fragments = bytearray()
        while True:
            b1, b2 = self._read_exact(2)
            fin = (b1 & 0x80) != 0
            opcode = b1 & 0x0F
            masked = (b2 & 0x80) != 0
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else b""
            data = self._read_exact(length)
            if masked:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            if opcode == 0x8:
                raise RuntimeError("CDP 对端关闭连接")
            if opcode == 0x9:
                self._sock.sendall(bytes([0x8A, 0x80]) + os.urandom(4))
                continue
            if opcode == 0xA:
                continue
            fragments.extend(data)
            if fin:
                return json.loads(fragments.decode("utf-8"))

    def call(self, method: str, params: dict | None = None) -> dict:
        msg_id = self._next_id
        self._next_id += 1
        req = {"id": msg_id, "method": method}
        if params is not None:
            req["params"] = params
        self._send_text(json.dumps(req))
        while True:
            msg = self._recv_message()
            if msg.get("id") == msg_id:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method} 失败：{msg['error']}")
                return msg.get("result", {})
            self._events.append(msg)

    def wait_for_event(self, event_name: str, timeout: float = 12.0) -> None:
        for index, ev in enumerate(self._events):
            if ev.get("method") == event_name:
                del self._events[index]
                return
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            remaining = max(0.1, deadline - time.monotonic())
            self._sock.settimeout(remaining)
            try:
                msg = self._recv_message()
            except socket.timeout:
                break
            if msg.get("method") == event_name:
                return
            self._events.append(msg)
        self._sock.settimeout(20.0)


def wait_for_page_ws(port: int, timeout: float = 15.0) -> str:
    url = f"http://127.0.0.1:{port}/json/list"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                targets = json.loads(resp.read().decode("utf-8"))
                for item in targets:
                    if item.get("type") == "page" and item.get("webSocketDebuggerUrl"):
                        return item["webSocketDebuggerUrl"]
        except Exception:
            time.sleep(0.15)
    raise RuntimeError("等待 Chrome DevTools 接口超时")


def run_diagnostics(client: CdpClient) -> dict:
    res = client.call("Runtime.evaluate", {"expression": DIAGNOSTICS_JS, "returnByValue": True})
    value = res.get("result", {}).get("value")
    if not isinstance(value, dict):
        return {"overflowX": 0, "brokenImages": 0, "externalArrowInPage": 0, "bottomVoidRatio": 0.0, "resizableTextareas": 0, "warnings": []}
    warnings = []
    if value.get("overflowX", 0) > 1:
        warnings.append(f"横向溢出 {value['overflowX']}px")
    if value.get("brokenImages", 0) > 0:
        warnings.append(f"未加载破图 {value['brokenImages']} 张")
    if value.get("externalArrowInPage", 0) > 0:
        warnings.append(f"页内动作疑似误用外链斜箭头 ↗（{value['externalArrowInPage']} 处）")
    if value.get("resizableTextareas", 0) > 0:
        warnings.append(f"存在未设 resize:none 的 textarea（{value['resizableTextareas']} 处，会露出表单拖拽角）")
    if value.get("canvasSaturation", 0) > 22:
        warnings.append(f"浅色主画布染色偏重（HSL 饱和度 {value['canvasSaturation']}%，建议退回纯白/中性浅灰或极淡纸白）")
    if value.get("bottomClippedAtEnd", 0) > 0:
        warnings.append(f"滚到底部仍有文字被吸底栏遮挡（{value['bottomClippedAtEnd']} 处，需增加主容器底部内边距）")
    if value.get("waistGapPx", 0) > 72:
        warnings.append(f"主内容与底栏间存在 {value['waistGapPx']}px 腰部断层空洞（严禁用 margin-top:auto 硬撑）")
    void_ratio = float(value.get("bottomVoidRatio", 0.0))
    void_limit = 0.11 if value.get("hasBottomBar") else 0.15
    if void_ratio > void_limit:
        warnings.append(f"内容与底栏/屏底间空洞约 {round(void_ratio * 100)}%（>{round(void_limit * 100)}% 疑似腰部断层或留白松散）")
    value["warnings"] = warnings
    return value


def format_warning_badges(warnings: list[str]) -> str:
    if not warnings:
        return '<span class="badge ok">体检通过</span>'
    return "".join(f'<span class="badge warn">{html.escape(item)}</span>' for item in warnings)


def render_gallery(output_dir: Path, title: str, subtitle: str, cards_html: str) -> Path:
    page = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<style>
  :root {{ color-scheme: light; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif; }}
  body {{ margin: 0; padding: 24px; background: #f4f4f2; color: #1f2328; }}
  h1 {{ font-size: 18px; margin: 0 0 6px; }}
  p {{ margin: 0 0 20px; font-size: 13px; color: #57606a; word-break: break-all; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 18px; align-items: start; }}
  .card {{ margin: 0; background: #fff; border: 1px solid #e2e4e8; border-radius: 12px; overflow: hidden; }}
  .card.wide {{ grid-column: 1 / -1; }}
  figcaption {{ padding: 10px 14px; font-size: 12px; font-weight: 600; border-bottom: 1px solid #eceef2; display: flex; flex-wrap: wrap; gap: 6px; align-items: center; justify-content: space-between; }}
  .badges {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .badge {{ font-size: 11px; font-weight: 500; padding: 2px 8px; border-radius: 999px; }}
  .badge.ok {{ background: #e8f5ec; color: #1a6b35; }}
  .badge.warn {{ background: #fff1e6; color: #a84300; }}
  img {{ display: block; width: 100%; height: auto; background: #e9ebee; }}
</style>
</head>
<body>
  <h1>{html.escape(title)}</h1>
  <p>{html.escape(subtitle)}</p>
  <main class="grid">{cards_html}</main>
</body>
</html>
"""
    gallery = output_dir / "gallery.html"
    gallery.write_text(page, encoding="utf-8")
    return gallery


def launch_browser(browser_bin: str, user_dir: str, port: int) -> subprocess.Popen:
    cmd = [
        browser_bin,
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--hide-scrollbars",
        f"--remote-debugging-port={port}",
        f"--user-data-dir={user_dir}",
        "about:blank",
    ]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def capture_target(
    target: str,
    output_dir: Path,
    browser_bin: str,
    viewports: list[str],
    themes: list[str],
    full_page: bool,
    wait_ms: int,
) -> dict:
    url = resolve_target_url(target)
    output_dir.mkdir(parents=True, exist_ok=True)
    port = pick_free_port()
    shots = []

    with tempfile.TemporaryDirectory(prefix="halfcharge-chrome-") as user_dir:
        proc = launch_browser(browser_bin, user_dir, port)
        client = None
        try:
            ws_url = wait_for_page_ws(port)
            client = CdpClient(ws_url)
            client.call("Page.enable")
            client.call("Emulation.setDefaultBackgroundColorOverride", {"color": {"r": 255, "g": 255, "b": 255, "a": 1}})

            for vp_name in viewports:
                vp = VIEWPORTS[vp_name]
                client.call(
                    "Emulation.setDeviceMetricsOverride",
                    {
                        "width": vp["width"],
                        "height": vp["height"],
                        "deviceScaleFactor": vp["scale"],
                        "mobile": vp["mobile"],
                    },
                )
                for theme in themes:
                    client.call(
                        "Emulation.setEmulatedMedia",
                        {"features": [{"name": "prefers-color-scheme", "value": theme}]},
                    )
                    client._events.clear()
                    client.call("Page.navigate", {"url": url})
                    client.wait_for_event("Page.loadEventFired", timeout=12.0)
                    client.call(
                        "Runtime.evaluate",
                        {
                            "expression": (
                                "(() => {"
                                f"document.documentElement.setAttribute('data-theme', '{theme}');"
                                "return document.readyState;"
                                "})()"
                            )
                        },
                    )
                    if wait_ms > 0:
                        time.sleep(wait_ms / 1000.0)

                    diag = run_diagnostics(client)
                    filename = f"{vp_name}-{theme}.png"
                    result = client.call(
                        "Page.captureScreenshot",
                        {"format": "png", "captureBeyondViewport": full_page},
                    )
                    (output_dir / filename).write_bytes(base64.b64decode(result["data"]))
                    shots.append(
                        {
                            "viewport": vp_name,
                            "theme": theme,
                            "width": vp["width"],
                            "height": vp["height"],
                            "file": filename,
                            "diagnostics": diag,
                        }
                    )
        finally:
            if client is not None:
                client.close()
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    cards = []
    for shot in shots:
        label = html.escape(f"{shot['viewport']} · {shot['theme']} ({shot['width']}×{shot['height']})")
        src = html.escape(shot["file"])
        badges = format_warning_badges(shot["diagnostics"]["warnings"])
        cards.append(
            f'<figure class="card"><figcaption><span>{label}</span><span class="badges">{badges}</span></figcaption>'
            f'<a href="{src}" target="_blank" rel="noopener"><img src="{src}" alt="{label}" loading="lazy"></a>'
            "</figure>"
        )
    gallery = render_gallery(output_dir, "HalfCharge UI · 多视口验收截图", f"目标：{target}", "".join(cards))
    manifest = {"mode": "page", "target": target, "url": url, "fullPage": full_page, "shots": shots, "gallery": gallery.name}
    (output_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def render_sheet_html(shots: list[dict], tile_w: int, tile_h: int, gap: int, pad: int, label_h: int) -> str:
    cols = []
    for idx, shot in enumerate(shots, start=1):
        label = html.escape(f"{idx} · {shot['name']}")
        src = html.escape(shot["abs_uri"])
        cols.append(
            f'<figure class="tile"><figcaption>{label}</figcaption>'
            f'<div class="frame"><img src="{src}" alt="{label}"></div></figure>'
        )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: {pad}px; background: #e8e8e6; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif; }}
  .row {{ display: flex; gap: {gap}px; align-items: flex-start; }}
  .tile {{ margin: 0; width: {tile_w}px; flex: 0 0 {tile_w}px; }}
  figcaption {{ height: {label_h}px; line-height: {label_h}px; font-size: 13px; font-weight: 600; color: #2b2e34; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; padding: 0 2px; }}
  .frame {{ width: {tile_w}px; height: {tile_h}px; border-radius: 10px; overflow: hidden; box-shadow: 0 1px 4px rgba(0,0,0,0.12); background: #fff; }}
  img {{ display: block; width: 100%; height: 100%; object-fit: cover; object-position: top center; }}
  html.gray img {{ filter: grayscale(100%); }}
</style>
</head>
<body>
  <div class="row">{"".join(cols)}</div>
</body>
</html>
"""


def capture_ideas(
    manifest_path: Path,
    output_dir: Path,
    browser_bin: str,
    viewport_name: str,
    full_page: bool,
    wait_ms: int,
) -> dict:
    data = read_ideas_manifest(manifest_path)
    vp = VIEWPORTS[viewport_name]
    output_dir.mkdir(parents=True, exist_ok=True)
    port = pick_free_port()
    shots = []
    detail_shots = []

    with tempfile.TemporaryDirectory(prefix="halfcharge-chrome-") as user_dir:
        proc = launch_browser(browser_bin, user_dir, port)
        client = None
        try:
            ws_url = wait_for_page_ws(port)
            client = CdpClient(ws_url)
            client.call("Page.enable")
            client.call("Emulation.setDefaultBackgroundColorOverride", {"color": {"r": 255, "g": 255, "b": 255, "a": 1}})
            client.call(
                "Emulation.setDeviceMetricsOverride",
                {
                    "width": vp["width"],
                    "height": vp["height"],
                    "deviceScaleFactor": vp["scale"],
                    "mobile": vp["mobile"],
                },
            )
            client.call(
                "Emulation.setEmulatedMedia",
                {"features": [{"name": "prefers-color-scheme", "value": "light"}]},
            )

            for idea in data["ideas"]:
                client._events.clear()
                client.call("Page.navigate", {"url": idea["url"]})
                client.wait_for_event("Page.loadEventFired", timeout=12.0)
                if wait_ms > 0:
                    time.sleep(wait_ms / 1000.0)

                diag = run_diagnostics(client)
                filename = f"{idea['id']}.png"
                out_file = (output_dir / filename).resolve()
                result = client.call(
                    "Page.captureScreenshot",
                    {"format": "png", "captureBeyondViewport": full_page},
                )
                out_file.write_bytes(base64.b64decode(result["data"]))
                shots.append(
                    {
                        "id": idea["id"],
                        "name": idea["name"],
                        "approach": idea["approach"],
                        "viewport": viewport_name,
                        "width": vp["width"],
                        "height": vp["height"],
                        "file": filename,
                        "abs_uri": out_file.as_uri(),
                        "diagnostics": diag,
                    }
                )

                action_text = idea.get("previewAction", "")
                if action_text:
                    click_expr = (
                        "(() => {"
                        f"const needle = {json.dumps(action_text, ensure_ascii=False)};"
                        "const els = Array.from(document.querySelectorAll('button, a, [role=\"button\"]'));"
                        "const visible = els.filter(el => {"
                        "  const st = getComputedStyle(el);"
                        "  return st.display !== 'none' && st.visibility !== 'hidden' && Number(st.opacity) !== 0;"
                        "});"
                        "const hit = visible.find(el => (el.textContent || '').trim() === needle)"
                        "  || visible.find(el => (el.textContent || '').includes(needle));"
                        "if (!hit) return null;"
                        "hit.click();"
                        "return (hit.textContent || '').trim();"
                        "})()"
                    )
                    clicked = client.call("Runtime.evaluate", {"expression": click_expr, "returnByValue": True})
                    clicked_label = clicked.get("result", {}).get("value")
                    if clicked_label:
                        time.sleep(max(wait_ms, 250) / 1000.0)
                        d_diag = run_diagnostics(client)
                        d_filename = f"{idea['id']}-detail.png"
                        d_out = (output_dir / d_filename).resolve()
                        d_res = client.call(
                            "Page.captureScreenshot",
                            {"format": "png", "captureBeyondViewport": full_page},
                        )
                        d_out.write_bytes(base64.b64decode(d_res["data"]))
                        short_label = action_text if len(action_text) <= 14 else (action_text[:13] + "…")
                        detail_shots.append(
                            {
                                "id": idea["id"],
                                "name": f"{idea['name']} · {short_label}",
                                "viewport": viewport_name,
                                "width": vp["width"],
                                "height": vp["height"],
                                "file": d_filename,
                                "abs_uri": d_out.as_uri(),
                                "diagnostics": d_diag,
                            }
                        )

            # Compose side-by-side color & grayscale contact sheets via headless Chrome (zero external deps)
            tile_w = vp["width"] if viewport_name == "mobile" else 720
            tile_h = vp["height"] if viewport_name == "mobile" else 450
            gap, pad, label_h = 16, 16, 28
            sheet_w = len(shots) * tile_w + max(0, len(shots) - 1) * gap + pad * 2
            sheet_h = tile_h + label_h + pad * 2
            sheet_scale = 2 if viewport_name == "mobile" else 1

            sheet_html = Path(user_dir) / "sheet.html"
            sheet_html.write_text(render_sheet_html(shots, tile_w, tile_h, gap, pad, label_h), encoding="utf-8")
            client.call(
                "Emulation.setDeviceMetricsOverride",
                {"width": sheet_w, "height": sheet_h, "deviceScaleFactor": sheet_scale, "mobile": False},
            )
            client._events.clear()
            client.call("Page.navigate", {"url": sheet_html.as_uri()})
            client.wait_for_event("Page.loadEventFired", timeout=12.0)
            time.sleep(0.15)

            sheet_color = client.call("Page.captureScreenshot", {"format": "png"})
            (output_dir / "sheet.png").write_bytes(base64.b64decode(sheet_color["data"]))

            client.call("Runtime.evaluate", {"expression": "document.documentElement.classList.add('gray');"})
            time.sleep(0.08)
            sheet_gray = client.call("Page.captureScreenshot", {"format": "png"})
            (output_dir / "sheet-gray.png").write_bytes(base64.b64decode(sheet_gray["data"]))

            if detail_shots:
                d_sheet_w = len(detail_shots) * tile_w + max(0, len(detail_shots) - 1) * gap + pad * 2
                d_sheet_html = Path(user_dir) / "sheet-detail.html"
                d_sheet_html.write_text(render_sheet_html(detail_shots, tile_w, tile_h, gap, pad, label_h), encoding="utf-8")
                client.call(
                    "Emulation.setDeviceMetricsOverride",
                    {"width": d_sheet_w, "height": sheet_h, "deviceScaleFactor": sheet_scale, "mobile": False},
                )
                client._events.clear()
                client.call("Page.navigate", {"url": d_sheet_html.as_uri()})
                client.wait_for_event("Page.loadEventFired", timeout=12.0)
                time.sleep(0.15)
                d_sheet = client.call("Page.captureScreenshot", {"format": "png"})
                (output_dir / "sheet-detail.png").write_bytes(base64.b64decode(d_sheet["data"]))
        finally:
            if client is not None:
                client.close()
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    public_shots = [{k: v for k, v in item.items() if k != "abs_uri"} for item in shots]
    public_details = [{k: v for k, v in item.items() if k != "abs_uri"} for item in detail_shots]
    cards = [
        '<figure class="card wide"><figcaption><span>彩色并排总览（sheet.png）</span></figcaption>'
        '<a href="sheet.png" target="_blank" rel="noopener"><img src="sheet.png" alt="彩色并排总览"></a></figure>',
        '<figure class="card wide"><figcaption><span>灰度构图总览（sheet-gray.png）</span></figcaption>'
        '<a href="sheet-gray.png" target="_blank" rel="noopener"><img src="sheet-gray.png" alt="灰度构图总览"></a></figure>',
    ]
    if public_details:
        cards.append(
            '<figure class="card wide"><figcaption><span>二级页并排抽检（sheet-detail.png）</span></figcaption>'
            '<a href="sheet-detail.png" target="_blank" rel="noopener"><img src="sheet-detail.png" alt="二级页并排抽检"></a></figure>'
        )
    for shot in public_shots + public_details:
        label = html.escape(f"{shot['name']} ({shot['width']}×{shot['height']})")
        src = html.escape(shot["file"])
        badges = format_warning_badges(shot["diagnostics"]["warnings"])
        cards.append(
            f'<figure class="card"><figcaption><span>{label}</span><span class="badges">{badges}</span></figcaption>'
            f'<a href="{src}" target="_blank" rel="noopener"><img src="{src}" alt="{label}" loading="lazy"></a>'
            "</figure>"
        )
    gallery = render_gallery(
        output_dir,
        f"HalfCharge UI · 候选首屏验收 · {data['title']}",
        f"清单：{manifest_path} · 视口：{viewport_name} ({vp['width']}×{vp['height']})",
        "".join(cards),
    )
    manifest = {
        "mode": "ideas",
        "title": data["title"],
        "target": str(manifest_path),
        "viewport": viewport_name,
        "sheet": "sheet.png",
        "sheetGray": "sheet-gray.png",
        **({"sheetDetail": "sheet-detail.png", "detailShots": public_details} if public_details else {}),
        "shots": public_shots,
        "gallery": gallery.name,
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def print_diagnostics_summary(manifest: dict) -> None:
    any_warn = False
    for shot in manifest["shots"] + manifest.get("detailShots", []):
        warnings = shot.get("diagnostics", {}).get("warnings", [])
        if warnings:
            any_warn = True
            label = shot.get("name") or f"{shot['viewport']}-{shot['theme']}"
            print(f"[体检提醒] {label}：{'；'.join(warnings)}")
    if not any_warn:
        print("[体检通过] 未发现横向溢出、破图、页内 ↗ 误用或 >15% 底部空洞")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", help="页面 URL（http/https）、本地 HTML 文件，或候选清单 ideas.json")
    parser.add_argument("output", type=Path, help="截图输出目录")
    parser.add_argument("--browser", default=None, help="指定 Chrome / Chromium / Edge 可执行文件路径")
    parser.add_argument("--viewports", default=None, help="视口列表：单页默认 desktop,mobile；ideas.json 默认 mobile 或清单内 viewport")
    parser.add_argument("--themes", default="light", help="单页模式的主题列表，逗号分隔：light 或 light,dark（默认仅 light）")
    parser.add_argument("--full-page", action="store_true", help="截取整页长图")
    parser.add_argument("--wait-ms", type=int, default=350, help="页面加载后额外等待毫秒数（默认 350）")
    args = parser.parse_args()

    try:
        browser_bin = find_browser(args.browser)
        if is_ideas_manifest(args.target):
            manifest_path = Path(args.target)
            if args.viewports:
                vp_list = [v.strip() for v in args.viewports.split(",") if v.strip()]
                if not vp_list or vp_list[0] not in VIEWPORTS:
                    raise ValueError(f"不支持的视口：{args.viewports}，可选值：{', '.join(VIEWPORTS)}")
                vp_name = vp_list[0]
            else:
                raw_vp = read_ideas_manifest(manifest_path).get("viewport")
                vp_name = raw_vp or "mobile"
            manifest = capture_ideas(
                manifest_path=manifest_path,
                output_dir=args.output,
                browser_bin=browser_bin,
                viewport_name=vp_name,
                full_page=args.full_page,
                wait_ms=args.wait_ms,
            )
            extra = " + sheet-detail.png" if manifest.get("sheetDetail") else ""
            print(
                f"已输出 {len(manifest['shots'])} 张候选单屏图 + sheet.png / sheet-gray.png{extra} 到 {args.output}"
                f"（总览：{args.output / manifest['gallery']}）"
            )
            print_diagnostics_summary(manifest)
        else:
            raw_viewports = args.viewports if args.viewports is not None else "desktop,mobile"
            viewports = [v.strip() for v in raw_viewports.split(",") if v.strip()]
            themes = [t.strip() for t in args.themes.split(",") if t.strip()]
            for vp in viewports:
                if vp not in VIEWPORTS:
                    raise ValueError(f"不支持的视口：{vp}，可选值：{', '.join(VIEWPORTS)}")
            for th in themes:
                if th not in THEMES:
                    raise ValueError(f"不支持的主题：{th}，可选值：{', '.join(THEMES)}")
            if not viewports or not themes:
                raise ValueError("至少需要选择一个视口和一个主题")
            manifest = capture_target(
                target=args.target,
                output_dir=args.output,
                browser_bin=browser_bin,
                viewports=viewports,
                themes=themes,
                full_page=args.full_page,
                wait_ms=args.wait_ms,
            )
            print(f"已输出 {len(manifest['shots'])} 张截图到 {args.output}（总览：{args.output / manifest['gallery']}）")
            print_diagnostics_summary(manifest)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
