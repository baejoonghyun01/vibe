"""cards.html의 카드 8장을 검사하고 1080x1080 PNG로 저장한다.

사용법: python render_cards.py <cards.html 경로>
종료 코드: 0 저장 완료 / 1 카드에 고칠 문제 있음 / 2 실행 환경이나 파일 문제
"""
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SIZE = 1080
COUNT = 8

# 여백, 화면 배치 때문에 자르는 위치가 어긋나지 않게 카드를 위에서부터 빈틈없이 쌓는다.
FORCE_CSS = f"""<style>
html,body{{margin:0!important;padding:0!important;display:block!important;width:{SIZE}px!important;
height:auto!important;min-height:0!important;overflow:visible!important}}
body>section.card{{box-sizing:border-box!important;width:{SIZE}px!important;height:{SIZE}px!important;
min-height:0!important;max-height:none!important;margin:0!important;position:relative!important;
overflow:hidden!important;transform:none!important}}
*{{animation:none!important;transition:none!important}}
</style>"""

CHECK_JS = r"""<script>
window.addEventListener('load', async () => {
  await document.fonts.ready;
  const S = 1080, EDGE = 60, MINFONT = 26, out = [];
  const cards = [...document.querySelectorAll('body > section.card')];
  const block = el => { while (getComputedStyle(el).display.startsWith('inline') && el.parentElement) el = el.parentElement; return el; };
  cards.forEach((card, i) => {
    const c = card.getBoundingClientRect(), items = [];
    const say = m => { const s = (i + 1) + '장: ' + m; if (!out.includes(s)) out.push(s); };
    const walk = document.createTreeWalker(card, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) {
      const n = walk.currentNode, t = n.textContent.trim(), el = n.parentElement;
      if (!t || el.closest('[data-decor],style,title,desc')) continue;
      const st = getComputedStyle(el), label = '"' + t.slice(0, 18) + '"';
      if (st.visibility === 'hidden' || st.display === 'none') { say(label + ' 글자가 숨겨져 있음'); continue; }
      const r = document.createRange(); r.selectNodeContents(n);
      const rects = [...r.getClientRects()].filter(q => q.width > 0 && q.height > 0);
      if (!rects.length) { say(label + ' 글자가 보이지 않음'); continue; }
      if (!el.closest('svg') && parseFloat(st.fontSize) < MINFONT) say(label + ' 글자가 너무 작음 (' + st.fontSize + ')');
      for (const q of rects) {
        if (q.left < c.left + EDGE - 1 || q.right > c.left + S - EDGE + 1 || q.top < c.top + EDGE - 12 || q.bottom > c.top + S - EDGE + 12)
          say(label + ' 글자가 가장자리에 너무 가깝거나 카드 밖으로 나감');
        for (let p = el; p && p !== card; p = p.parentElement) {
          if (getComputedStyle(p).overflow === 'visible') continue;
          const b = p.getBoundingClientRect();
          if (q.right > b.right + 2 || q.bottom > b.bottom + 12 || q.left < b.left - 2 || q.top < b.top - 12) say(label + ' 글자가 상자 안에서 잘림');
        }
        items.push({ q, label, b: block(el) });
      }
    }
    for (let a = 0; a < items.length; a++) for (let b = a + 1; b < items.length; b++) {
      const A = items[a], B = items[b];
      if (A.b === B.b) continue;
      const w = Math.min(A.q.right, B.q.right) - Math.max(A.q.left, B.q.left);
      const h = Math.min(A.q.bottom, B.q.bottom) - Math.max(A.q.top, B.q.top);
      if (w > 4 && h > 0.35 * Math.min(A.q.height, B.q.height)) say(A.label + ' 글자와 ' + B.label + ' 글자가 겹침');
    }
  });
  const pre = document.createElement('pre');
  pre.id = 'cardnews-check';
  pre.textContent = JSON.stringify({ count: cards.length, problems: out });
  document.body.appendChild(pre);
});
</script>"""


def stop(message):
    print(f"[중단] {message}")
    sys.exit(2)


def find_browser():
    for base in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData"):
        root = os.environ.get(base)
        for sub in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
            if root and (Path(root) / sub).is_file():
                return str(Path(root) / sub)
    stop("Chrome이나 Edge를 찾지 못했습니다.")


def run_browser(browser, profile, page, *options):
    command = [
        browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
        "--force-device-scale-factor=1", f"--user-data-dir={profile}",
        f"--window-size={SIZE},{SIZE * COUNT + 300}", "--virtual-time-budget=5000",
        *options, page.as_uri(),
    ]
    try:
        return subprocess.run(command, capture_output=True, timeout=90).stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        stop("브라우저가 90초 안에 끝나지 않았습니다. 다시 실행해 보세요.")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        stop("사용법: python render_cards.py <cards.html 경로>")
    try:
        from PIL import Image
    except ImportError:
        stop("Pillow가 없습니다. python -m pip install pillow 를 실행하세요.")

    source = Path(sys.argv[1]).resolve()
    if not source.is_file():
        stop(f"파일이 없습니다: {source}")
    text = source.read_text(encoding="utf-8-sig")

    problems = []
    if re.search(r"<script\b", text, re.I):
        problems.append("JavaScript(<script>)를 쓰지 말 것")
    if re.search(r"""(?:src\s*=\s*["']?|url\(\s*["']?|@import\s+["']?|<link\b[^>]*href\s*=\s*["']?)\s*(?:https?:)?//""", text, re.I):
        problems.append("외부 이미지·글꼴·CSS를 쓰지 말 것")
    if problems:
        print("[문제] 이미지를 저장하지 않았습니다.")
        print("\n".join(f"- {p}" for p in problems))
        sys.exit(1)

    browser = find_browser()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        profile = tmp / "profile"
        base = f'<base href="{html.escape(source.parent.as_uri())}/">'
        # head 맨 앞에 base, 문서 맨 끝에 강제 스타일을 넣어 원본 스타일보다 우선하게 한다.
        page_text, found = re.subn(r"<head[^>]*>", lambda m: m.group(0) + '<meta charset="utf-8">' + base, text, count=1, flags=re.I)
        if not found:
            stop("cards.html에 <head>가 없습니다.")
        shot_page, check_page = tmp / "shot.html", tmp / "check.html"
        shot_page.write_text(page_text + FORCE_CSS, encoding="utf-8")
        check_page.write_text(page_text + FORCE_CSS + CHECK_JS, encoding="utf-8")

        dom = run_browser(browser, profile, check_page, "--dump-dom")
        match = re.search(r'<pre id="cardnews-check">(.*?)</pre>', dom, re.S)
        if not match:
            stop("카드 검사 결과를 받지 못했습니다. 브라우저 실행을 확인하세요.")
        result = json.loads(html.unescape(match.group(1)))
        if result["count"] != COUNT:
            problems.append(f'<body> 바로 아래 <section class="card">가 {COUNT}개여야 하는데 {result["count"]}개임')
        problems += result["problems"]
        if problems:
            print("[문제] 이미지를 저장하지 않았습니다.")
            print("\n".join(f"- {p}" for p in problems))
            sys.exit(1)

        shot = tmp / "all.png"
        run_browser(browser, profile, shot_page, f"--screenshot={shot}")
        if not shot.is_file():
            stop("브라우저가 화면을 저장하지 못했습니다.")
        with Image.open(shot) as opened:
            sheet = opened.convert("RGB")
        if sheet.width < SIZE or sheet.height < SIZE * COUNT:
            stop(f"찍힌 화면이 작습니다: {sheet.width}x{sheet.height}")

        images = source.parent / "images"
        images.mkdir(exist_ok=True)
        thumb = 480
        overview = Image.new("RGB", (thumb * 4 + 50, thumb * 2 + 30), "#888888")
        for i in range(COUNT):
            card = sheet.crop((0, i * SIZE, SIZE, (i + 1) * SIZE))
            card.save(images / f"card_{i + 1:02d}.png", optimize=True)
            overview.paste(card.resize((thumb, thumb), Image.LANCZOS), (10 + i % 4 * (thumb + 10), 10 + i // 4 * (thumb + 10)))
        overview.save(images / "overview.png", optimize=True)

    print(f"[완료] {COUNT}장 저장: {images}")


if __name__ == "__main__":
    main()
