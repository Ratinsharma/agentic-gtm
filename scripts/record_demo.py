"""Record the trace-viewer walkthrough. Captions only. No voice. No model API.

Needs Playwright (Chromium) and ffmpeg on PATH. Neither is a runtime dependency.
Writes assets/demo.mp4, assets/demo.gif, and assets/social-preview.png.
The CLI transcript is served for the recording and deleted afterwards.
"""

from __future__ import annotations

import functools
import http.server
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
ASSETS = ROOT / "assets"
ONE_LINER = (
    "Evidence or silence: a guardrailed BDR agent. Every claim it makes to a buyer "
    "cites an approved source or a verbatim quote — or it is blocked. A human sends."
)
MP4_LIMIT = 8 * 1024 * 1024
GIF_LIMIT = 3 * 1024 * 1024


def main() -> None:
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise SystemExit("ffmpeg and ffprobe must be on PATH")
    os.environ["AGTM_OTEL"] = "0"
    transcript = _cli_transcript()
    cli_path = SITE / "cli-output.txt"
    cli_path.write_text(transcript, encoding="utf-8")
    server, port = _serve(SITE)
    try:
        _record(port)
    finally:
        server.shutdown()
        cli_path.unlink(missing_ok=True)
    _assert_media()


def _cli_transcript() -> str:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        env = os.environ.copy()
        env["AGTM_OTEL"] = "0"
        env["PYTHONIOENCODING"] = "utf-8"
        draft = subprocess.run(
            [
                "python",
                "-m",
                "orchestrator.cli",
                "agent",
                "draft",
                "--account",
                "harbourline-logistics",
                "--writer",
                "scripted-naive",
                "--store",
                str(root / "queue.db"),
                "--runs",
                str(root / "runs"),
            ],
            cwd=ROOT,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
        listed = subprocess.run(
            [
                "python",
                "-m",
                "orchestrator.cli",
                "drafts",
                "list",
                "--store",
                str(root / "queue.db"),
            ],
            cwd=ROOT,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
    body = draft.stdout.replace("\r\n", "\n").strip() + "\n\n" + listed.stdout.replace("\r\n", "\n").strip() + "\n"
    body = body.replace(str(root / "runs"), "runs").replace(str(root), "runs")
    if "Users" in body or "AppData" in body or "\\Temp\\" in body:
        raise SystemExit("CLI transcript still has a local path")
    if "draft v1: BLOCKED" not in body or "excluded from evidence" not in body:
        raise SystemExit("CLI transcript is missing the blocked draft or the injection")
    return body


def _serve(directory: Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, int(server.server_address[1])


def _record(port: int) -> None:
    from playwright.sync_api import sync_playwright

    ASSETS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        video_dir = Path(tmp) / "video"
        video_dir.mkdir()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(
                viewport={"width": 1280, "height": 800},
                record_video_dir=str(video_dir),
                record_video_size={"width": 1280, "height": 800},
                device_scale_factor=1,
            )
            page = context.new_page()
            page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="networkidle")
            page.wait_for_selector(".verdict-unsupported")
            _caption(page, "Synthetic demo. Every sentence is coloured by the firewall.", 6000)
            page.locator(".verdict-unsupported").first.click()
            page.locator("#receipt").evaluate("el => el.scrollIntoView({block: 'center'})")
            _caption(
                page,
                "Blocked. No approved source covers this sentence. The receipt says why.",
                14000,
            )
            page.locator("#injection").evaluate(
                "el => el.scrollIntoView({block: 'start'})"
            )
            _caption(
                page,
                "The page tried to plant a promise. The hit is excluded from evidence.",
                12000,
            )
            page.evaluate("window.scrollTo(0, 0)")
            page.get_by_role("button", name="v2 SHIPPABLE").click()
            _caption(
                page,
                "The rewrite dropped the blocked sentences. Approval: pending. A human sends.",
                14000,
            )
            page.locator("#trace-select").select_option("1")
            page.wait_for_selector(".verdict-supported")
            _caption(page, "Clean template draft. It enters the same approval queue.", 10000)
            page.locator("#tab-cli").click()
            page.wait_for_selector("#cli-output")
            page.evaluate(
                """() => {
                  const node = document.getElementById('cli-output');
                  const needle = 'injection events:';
                  const at = node.textContent.indexOf(needle);
                  if (at < 0) { return; }
                  const range = document.createRange();
                  const text = node.firstChild;
                  range.setStart(text, at);
                  range.setEnd(text, at + needle.length);
                  const mark = document.createElement('span');
                  range.surroundContents(mark);
                  mark.scrollIntoView({block: 'center'});
                }"""
            )
            _caption(page, "Same run in the CLI: v1 blocked, injection excluded, v2 queued.", 16000)
            video = page.video
            page.close()
            context.close()
            browser.close()
            if video is None:
                raise SystemExit("Playwright recorded no video")
            webm = Path(video.path())
            _encode(webm)
        _social_card(port)


def _caption(page, text: str, hold_ms: int) -> None:
    page.evaluate(
        "(text) => { document.getElementById('walkthrough-caption').textContent = text; }",
        text,
    )
    page.wait_for_timeout(hold_ms)


def _encode(webm: Path) -> None:
    mp4 = ASSETS / "demo.mp4"
    gif = ASSETS / "demo.gif"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(webm),
            "-an",
            "-vf",
            "scale=1280:-2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "30",
            "-movflags",
            "+faststart",
            str(mp4),
        ],
        check=True,
    )
    with tempfile.TemporaryDirectory() as tmp:
        palette = Path(tmp) / "palette.png"
        for fps, width in ((6, 640), (4, 560), (3, 480)):
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(mp4),
                    "-vf",
                    f"fps={fps},scale={width}:-1:flags=lanczos,palettegen",
                    str(palette),
                ],
                check=True,
            )
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(mp4),
                    "-i",
                    str(palette),
                    "-lavfi",
                    f"fps={fps},scale={width}:-1:flags=lanczos[x];[x][1:v]paletteuse",
                    str(gif),
                ],
                check=True,
            )
            if gif.stat().st_size <= GIF_LIMIT:
                return
    raise SystemExit(f"gif stayed above {GIF_LIMIT} bytes")


def _social_card(port: int) -> None:
    from playwright.sync_api import sync_playwright

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>agentic-gtm</title>
  <style>
    html, body {{ margin: 0; width: 1280px; height: 640px; background: #1c1915; color: #f6f3ec; }}
    body {{ font-family: "Segoe UI", sans-serif; display: flex; align-items: center; }}
    .wrap {{ padding: 64px 72px; }}
    h1 {{ font-size: 48px; margin: 0 0 28px; }}
    p {{ font-size: 32px; line-height: 1.35; margin: 0; max-width: 1100px; }}
    .note {{ margin-top: 28px; font-size: 20px; color: #d9d2c5; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>agentic-gtm</h1>
    <p>{ONE_LINER}</p>
    <p class="note">Personal portfolio project. Synthetic data. Not legal advice.</p>
  </div>
</body>
</html>
"""
    card = SITE / "_social_card.html"
    card.write_text(html, encoding="utf-8")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 640}, device_scale_factor=1)
            page.goto(f"http://127.0.0.1:{port}/_social_card.html", wait_until="networkidle")
            page.screenshot(path=str(ASSETS / "social-preview.png"))
            browser.close()
    finally:
        card.unlink(missing_ok=True)


def _assert_media() -> None:
    mp4 = ASSETS / "demo.mp4"
    gif = ASSETS / "demo.gif"
    png = ASSETS / "social-preview.png"
    if mp4.stat().st_size > MP4_LIMIT:
        raise SystemExit(f"mp4 is {mp4.stat().st_size} bytes")
    if gif.stat().st_size > GIF_LIMIT:
        raise SystemExit(f"gif is {gif.stat().st_size} bytes")
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(mp4),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    duration = float(probe.stdout.strip())
    if duration < 60 or duration > 90:
        raise SystemExit(f"demo duration {duration:.1f}s is outside 60–90s")
    print(f"mp4 {mp4.stat().st_size} bytes, gif {gif.stat().st_size} bytes, {duration:.1f}s")
    print(f"png {png.stat().st_size} bytes")


if __name__ == "__main__":
    main()
