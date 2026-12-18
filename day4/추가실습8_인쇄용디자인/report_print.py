"""notices.csv로 이번 주 공지 리포트(report.html)를 만든다.

구성: 핵심 숫자 3개 / 요일별 공지 수 선 그래프 / 키워드별 막대 그래프 / 상세 표 / 생성 시각·출처
상세 표 위에는 검색창과 키워드 버튼(장학·취업·마감)이 있다 (추가실습6 report_search.py).
인쇄(Ctrl+P, PDF 저장)할 때는 @media print 로 A4 세로에 맞추고, 검색창·버튼은 숨기고,
차트와 표가 페이지 중간에서 잘리지 않게 한다 (추가실습8).
색은 day4/CLAUDE.md 기준. 표준 라이브러리만 사용.

사용법:
    python report_print.py                     # 오늘이 속한 주(월~일)
    python report_print.py --today 2026-12-11  # 다른 주로 시험할 때
    python report_print.py --csv 시험.csv --out 시험.html  # 다른 데이터로 시험할 때
"""
import argparse
import csv
import html
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).parent
DEFAULT_CSV = HERE.parent / "연습문제1_웹데이터수집" / "notices.csv"
OUT = HERE / "report.html"
SOURCE_URL = "https://www.cu.ac.kr/plaza/notice/lesson"
SOURCE_NAME = "대구가톨릭대학교 학사공지(수업/학적)"
KEYWORDS = ["장학", "취업", "마감"]
WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]


def load(csv_path):
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["d"] = date.fromisoformat(r["날짜"]) if r["날짜"] else None
        r["hits"] = [k for k in KEYWORDS if k in r["제목"]]
    return rows


def esc(s):
    return html.escape(str(s), quote=True)


# ---------- 차트 (인라인 SVG) ----------
W, H = 560, 240
ML, MR, MT, MB = 36, 16, 16, 40
PW, PH = W - ML - MR, H - MT - MB


def y_scale(vmax):
    top = max(2, vmax)
    ticks = list(range(0, top + 1, 1 if top <= 5 else (top + 4) // 5))
    return top, ticks, (lambda v: MT + PH - v / top * PH)


def grid(ticks, y):
    out = []
    for t in ticks:
        yy = y(t)
        out.append(f'<line class="grid" x1="{ML}" x2="{W - MR}" y1="{yy:.1f}" y2="{yy:.1f}"/>'
                   f'<text class="axis" x="{ML - 8}" y="{yy + 4:.1f}" text-anchor="end">{t}</text>')
    return "".join(out)


def line_chart(days, counts, today):
    top, ticks, y = y_scale(max(counts))
    step = PW / (len(days) - 1)
    x = lambda i: ML + i * step
    past = [i for i, d in enumerate(days) if d <= today or counts[i]]
    pts = " ".join(f"{x(i):.1f},{y(counts[i]):.1f}" for i in past)
    parts = [grid(ticks, y), f'<polyline class="line" points="{pts}"/>']
    for i, d in enumerate(days):
        future = i not in past
        label = f"{WEEKDAYS[i]}"
        parts.append(f'<text class="axis{" muted" if future else ""}" x="{x(i):.1f}" y="{H - MB + 18}" '
                     f'text-anchor="middle">{label}</text>'
                     f'<text class="axis small{" muted" if future else ""}" x="{x(i):.1f}" y="{H - MB + 32}" '
                     f'text-anchor="middle">{d.month}/{d.day}</text>')
        if not future:
            parts.append(f'<circle class="dot" cx="{x(i):.1f}" cy="{y(counts[i]):.1f}" r="4.5"/>')
        tip = f"{d.month}/{d.day}({WEEKDAYS[i]}) · " + ("아직 지나지 않은 날" if future else f"공지 {counts[i]}건")
        parts.append(f'<rect class="hit" x="{x(i) - step / 2:.1f}" y="{MT}" width="{step:.1f}" height="{PH}" '
                     f'data-tip="{esc(tip)}" data-cx="{x(i):.1f}"/>')
    parts.append(f'<line class="crosshair" x1="0" x2="0" y1="{MT}" y2="{MT + PH}"/>')
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="요일별 공지 수: '
            + esc(", ".join(f"{WEEKDAYS[i]} {counts[i]}건" for i in past)) + f'">{"".join(parts)}</svg>')


def bar_chart(labels, counts):
    top, ticks, y = y_scale(max(counts))
    slot = PW / len(labels)
    bw = min(56, slot * 0.5)
    base = MT + PH
    parts = [grid(ticks, y)]
    for i, (lab, c) in enumerate(zip(labels, counts)):
        cx = ML + slot * (i + 0.5)
        h = base - y(c)
        if c > 0:  # 위쪽 모서리만 4px 둥글게, 아래는 기준선에 붙임
            r = min(4, h)
            parts.append(f'<path class="bar" d="M{cx - bw / 2:.1f},{base} V{base - h + r:.1f} '
                         f'Q{cx - bw / 2:.1f},{base - h:.1f} {cx - bw / 2 + r:.1f},{base - h:.1f} '
                         f'H{cx + bw / 2 - r:.1f} Q{cx + bw / 2:.1f},{base - h:.1f} {cx + bw / 2:.1f},{base - h + r:.1f} '
                         f'V{base} Z"/>')
        parts.append(f'<text class="value" x="{cx:.1f}" y="{base - h - 8:.1f}" text-anchor="middle">{c}건</text>'
                     f'<text class="axis" x="{cx:.1f}" y="{H - MB + 20}" text-anchor="middle">{esc(lab)}</text>'
                     f'<rect class="hit" x="{cx - slot / 2:.1f}" y="{MT}" width="{slot:.1f}" height="{PH}" '
                     f'data-tip="{esc(f"{lab} · 공지 {c}건")}"/>')
    parts.append(f'<line class="baseline" x1="{ML}" x2="{W - MR}" y1="{base}" y2="{base}"/>')
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="키워드별 공지 수: '
            + esc(", ".join(f"{l} {c}건" for l, c in zip(labels, counts))) + f'">{"".join(parts)}</svg>')


# ---------- 페이지 ----------
CSS = """
:root{--navy:#1F2A44;--accent:#E2603F;--sub:#5B6475;--line:#DDE0E8;--bg:#F6F7FA;--card:#FFFFFF;--text:#1F2A44}
@media (prefers-color-scheme:dark){:root{--navy:#1F2A44;--accent:#F0805F;--sub:#A9B1C3;--line:#2C3550;--bg:#11151F;--card:#1A2033;--text:#E8EBF2}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font-family:"Malgun Gothic","Apple SD Gothic Neo",system-ui,sans-serif;line-height:1.5}
header{background:var(--navy);color:#fff;padding:28px 24px}
header h1{margin:0;font-size:24px}
header p{margin:4px 0 0;color:#C9CFDD;font-size:14px}
main{max-width:1080px;margin:0 auto;padding:24px}
.kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px 20px}
.kpi .label{color:var(--sub);font-size:14px}
.kpi .num{font-size:36px;font-weight:700;margin-top:4px;font-variant-numeric:tabular-nums}
.kpi .num small{font-size:16px;font-weight:400;color:var(--sub);margin-left:4px}
.kpi .hint{color:var(--sub);font-size:13px}
.kpi{border-top:4px solid var(--accent)}
.charts{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:16px}
h2{font-size:17px;margin:0 0 8px}
.note{color:var(--sub);font-size:13px;margin:4px 0 0}
.chart{position:relative}
svg{width:100%;height:auto;display:block}
.grid{stroke:var(--line);stroke-width:1}
.baseline{stroke:var(--sub);stroke-width:1}
.axis{fill:var(--sub);font-size:12px}
.axis.small{font-size:11px}
.axis.muted{opacity:.5}
.value{fill:var(--text);font-size:13px;font-weight:700}
.line{fill:none;stroke:var(--accent);stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.dot{fill:var(--accent);stroke:var(--card);stroke-width:2}
.bar{fill:var(--accent)}
.hit{fill:transparent;cursor:default}
.crosshair{stroke:var(--sub);stroke-width:1;stroke-dasharray:3 3;opacity:0;pointer-events:none}
.tip{position:absolute;pointer-events:none;background:var(--navy);color:#fff;font-size:13px;padding:6px 10px;border-radius:6px;white-space:nowrap;transform:translate(-50%,-120%);opacity:0;transition:opacity .1s}
.table-card{margin-top:16px;overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:10px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--sub);font-weight:600;white-space:nowrap}
td.date{white-space:nowrap;font-variant-numeric:tabular-nums}
td a{color:var(--text);text-decoration:underline;text-decoration-color:var(--line);text-underline-offset:3px}
td a:hover{text-decoration-color:var(--accent)}
.tag{display:inline-block;border:1px solid var(--accent);color:var(--text);border-radius:999px;padding:0 8px;font-size:12px;margin-right:4px}
.pin{font-size:12px;color:var(--sub);border:1px solid var(--line);border-radius:4px;padding:0 6px}
tfoot td{color:var(--sub);border-bottom:none}
.empty{color:var(--sub);text-align:center;padding:24px}
.table-head{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin-bottom:8px}
.table-head h2{margin:0 auto 0 0}
.filters{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
.filters input{font:inherit;font-size:14px;color:var(--text);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 10px;width:220px;max-width:100%}
.filters input:focus{outline:2px solid var(--accent);outline-offset:1px;border-color:var(--accent)}
.search-btn{font:inherit;font-size:14px;color:#fff;background:var(--navy);border:1px solid var(--navy);border-radius:8px;padding:5px 14px;cursor:pointer}
.search-btn:hover{opacity:.9}
.kw-btn{font:inherit;font-size:14px;color:var(--text);background:var(--card);border:1px solid var(--line);border-radius:999px;padding:5px 14px;cursor:pointer}
.kw-btn:hover{border-color:var(--accent)}
.kw-btn[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:700}
.filter-count{color:var(--sub);font-size:13px;min-width:6em}
tr.hidden{display:none}

footer{max-width:1080px;margin:0 auto;padding:8px 24px 32px;color:var(--sub);font-size:13px}
footer a{color:var(--sub)}
@media (max-width:760px){.kpis,.charts{grid-template-columns:1fr}}
/* ---------- 인쇄용 (Ctrl+P, PDF 저장): A4 세로 ---------- */
@page{size:A4 portrait;margin:12mm}
@media print{
  :root{--navy:#1F2A44;--accent:#E2603F;--sub:#5B6475;--line:#DDE0E8;--bg:#FFFFFF;--card:#FFFFFF;--text:#1F2A44}
  body{background:#fff;font-size:12px}
  /* 머리글: '배경 그래픽'을 끄고 인쇄해도 보이게 흰 글자 대신 남색 글자 */
  header{background:none;color:var(--navy);padding:0 0 8px;border-bottom:2px solid var(--navy)}
  header h1{font-size:20px}
  header p{color:var(--sub);font-size:12px}
  main{max-width:none;padding:10px 0 0}
  /* 종이에서 쓸 수 없는 것 숨기기: 검색창, 검색·키워드 버튼, 건수 표시, 툴팁 */
  .filters,.tip,.crosshair{display:none!important}
  /* 화면에서 걸러 둔 행도 인쇄는 전부 (회의 자료가 빠짐없이) */
  tr.hidden{display:table-row!important}
  #no-match{display:none!important}
  /* A4 폭(약 700px)은 휴대폰용 배치(760px 이하)에 걸리므로 가로 배치를 다시 지정 */
  .kpis{grid-template-columns:repeat(3,1fr);gap:8px}
  .charts{grid-template-columns:1fr 1fr;gap:8px;margin-top:8px}
  .card{padding:10px 12px;border-radius:6px}
  .kpi .num{font-size:26px}
  .kpi .label,.kpi .hint,.note{font-size:11px}
  h2{font-size:14px}
  /* 차트가 절반 폭으로 줄면 SVG 글자도 같이 작아지므로 인쇄 때만 키움 (SVG 좌표 기준 크기) */
  .axis{font-size:14px}
  .axis.small{font-size:12px}
  .value{font-size:15px}
  svg{overflow:visible}   /* 맨 끝 날짜 글자(12/20)가 차트 밖으로 조금 나가도 잘리지 않게 */
  /* 잘림 방지: 카드·차트는 중간에서 나뉘지 않게, 표는 행 단위로만 넘어가게 */
  .kpi,.chart,svg{break-inside:avoid;page-break-inside:avoid}
  .table-card{overflow:visible;margin-top:8px;padding:10px 12px}
  .table-head{margin-bottom:4px}
  table{font-size:11px}
  th,td{padding:5px 6px}
  thead{display:table-header-group}   /* 다음 쪽에도 머리글 줄 반복 */
  tfoot{display:table-row-group}      /* '총 n건'은 끝에 한 번만 */
  tr{break-inside:avoid;page-break-inside:avoid}
  h2{break-after:avoid;page-break-after:avoid}
  td a{text-decoration:none;color:var(--text)}
  footer{max-width:none;padding:8px 0 0;font-size:10px}
  footer a{text-decoration:none}
}
"""

JS = """
document.querySelectorAll('.chart').forEach(function(box){
  var tip=box.querySelector('.tip'), svg=box.querySelector('svg'), cross=box.querySelector('.crosshair');
  box.querySelectorAll('.hit').forEach(function(h){
    h.addEventListener('mousemove',function(e){
      var r=box.getBoundingClientRect();
      tip.textContent=h.dataset.tip; tip.style.opacity=1;
      tip.style.left=(e.clientX-r.left)+'px'; tip.style.top=(e.clientY-r.top)+'px';
      if(cross&&h.dataset.cx){cross.setAttribute('x1',h.dataset.cx);cross.setAttribute('x2',h.dataset.cx);cross.style.opacity=1;}
    });
    h.addEventListener('mouseleave',function(){tip.style.opacity=0; if(cross) cross.style.opacity=0;});
  });
});

// 상세 표 걸러 보기: 검색어와 키워드 버튼을 함께 적용 (둘 다 제목에 들어 있어야 보임)
// 검색어는 엔터나 '검색' 버튼을 눌렀을 때만 적용, 키워드 버튼은 누르는 즉시 적용
(function(){
  var form=document.getElementById('filter-form'), input=document.getElementById('q');
  var buttons=document.querySelectorAll('.kw-btn');
  var rows=document.querySelectorAll('#notice-rows tr[data-title]');
  var none=document.getElementById('no-match'), count=document.getElementById('filter-count');
  if(!form) return;
  var keyword='', q='';  // q: 마지막으로 '검색'한 글자 (입력 중인 글자가 아님)
  function apply(){
    var shown=0;
    rows.forEach(function(tr){
      var t=tr.dataset.title.toLowerCase();
      var ok=(!q || t.indexOf(q)>=0) && (!keyword || t.indexOf(keyword.toLowerCase())>=0);
      tr.classList.toggle('hidden',!ok); if(ok) shown++;
    });
    if(none) none.classList.toggle('hidden', !(rows.length && shown===0));
    count.textContent=(q||keyword) ? rows.length+'건 중 '+shown+'건' : '';
  }
  form.addEventListener('submit',function(e){  // 엔터 또는 '검색' 버튼
    e.preventDefault();
    q=input.value.trim().toLowerCase();
    apply();
  });
  input.addEventListener('search',function(){  // 검색창의 x 로 지웠을 때는 바로 전체 보기
    if(input.value===''){ q=''; apply(); }
  });
  buttons.forEach(function(b){
    b.addEventListener('click',function(){
      keyword=(keyword===b.dataset.kw) ? '' : b.dataset.kw;  // 같은 버튼을 다시 누르면 해제
      buttons.forEach(function(x){x.setAttribute('aria-pressed', x.dataset.kw===keyword ? 'true':'false');});
      apply();
    });
  });
})();
"""


def build(rows, today, csv_path):
    monday = today - timedelta(days=today.weekday())
    days = [monday + timedelta(days=i) for i in range(7)]
    week = sorted([r for r in rows if r["d"] and monday <= r["d"] <= days[-1]],
                  key=lambda r: (r["d"], r["제목"]), reverse=True)

    day_counts = [sum(1 for r in week if r["d"] == d) for d in days]
    kw_counts = [sum(1 for r in week if k in r["hits"]) for k in KEYWORDS]
    kw_any = sum(1 for r in week if r["hits"])
    n = len(week)

    peak = max(range(7), key=lambda i: day_counts[i])
    ties = sum(1 for c in day_counts if c == day_counts[peak]) - 1  # 같은 건수인 다른 요일
    peak_txt = (f"{WEEKDAYS[peak]}요일", f"{day_counts[peak]}건" + (f" · 외 {ties}일" if ties else "")) if n else ("-", "")

    # 상세 표
    trs = []
    for r in week:
        tags = "".join(f'<span class="tag">{esc(k)}</span>' for k in r["hits"]) or ""
        pin = '<span class="pin">고정</span>' if r.get("고정공지") == "Y" else ""
        trs.append(f'<tr data-title="{esc(r["제목"])}"><td class="date">{r["d"].isoformat()} ({WEEKDAYS[r["d"].weekday()]})</td>'
                   f'<td><a href="{esc(r["링크"])}" target="_blank" rel="noopener">{esc(r["제목"])}</a></td>'
                   f'<td>{pin}</td><td>{tags}</td></tr>')
    if not trs:
        trs.append('<tr><td colspan="4" class="empty">이번 주에 올라온 공지가 없습니다.</td></tr>')
    trs.append('<tr id="no-match" class="hidden"><td colspan="4" class="empty">조건에 맞는 공지가 없습니다.</td></tr>')
    kw_buttons = "".join(f'<button type="button" class="kw-btn" data-kw="{esc(k)}" aria-pressed="false">{esc(k)}</button>'
                         for k in KEYWORDS)

    # 완료 조건: 표의 건수 = 핵심 숫자
    assert len(week) == n == sum(day_counts), "표 건수와 핵심 숫자가 다릅니다"

    period = f"{monday.isoformat()} (월) ~ {days[-1].isoformat()} (일)"
    kw_note = ("이번 주 공지 중 장학·취업·마감이 들어간 제목은 없습니다." if kw_any == 0
               else "제목에 키워드가 들어간 공지 수입니다. 한 공지에 여러 키워드가 있으면 각각 셉니다.")
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>이번 주 공지 리포트 ({monday.month}/{monday.day}~{days[-1].month}/{days[-1].day})</title>
<style>{CSS}</style>
</head>
<body>
<header>
  <h1>이번 주 공지 리포트</h1>
  <p>{esc(SOURCE_NAME)} · {period}</p>
</header>
<main>
  <section class="kpis">
    <div class="card kpi"><div class="label">이번 주 공지</div><div class="num">{n}<small>건</small></div>
      <div class="hint">아래 상세 표의 행 수와 같습니다</div></div>
    <div class="card kpi"><div class="label">키워드(장학·취업·마감) 포함</div><div class="num">{kw_any}<small>건</small></div>
      <div class="hint">이번 주 공지 {n}건 중</div></div>
    <div class="card kpi"><div class="label">공지가 가장 많은 요일</div><div class="num">{peak_txt[0]}<small>{peak_txt[1]}</small></div>
      <div class="hint">{period.split(' ~ ')[0]} 주</div></div>
  </section>

  <section class="charts">
    <div class="card chart"><h2>요일별 공지 수</h2>
      {line_chart(days, day_counts, today)}
      <p class="note">흐린 요일은 리포트를 만든 시점에 아직 지나지 않은 날입니다.</p>
      <div class="tip"></div></div>
    <div class="card chart"><h2>키워드별 공지 수</h2>
      {bar_chart(KEYWORDS, kw_counts)}
      <p class="note">{kw_note}</p>
      <div class="tip"></div></div>
  </section>

  <section class="card table-card">
    <div class="table-head">
      <h2>상세 표</h2>
      <form class="filters" id="filter-form" role="search">
        <input type="search" id="q" placeholder="제목 검색" aria-label="제목 검색">
        <button type="submit" class="search-btn">검색</button>
        {kw_buttons}
        <span class="filter-count" id="filter-count" aria-live="polite"></span>
      </form>
    </div>
    <table>
      <thead><tr><th>날짜</th><th>제목</th><th>고정</th><th>키워드</th></tr></thead>
      <tbody id="notice-rows">{"".join(trs)}</tbody>
      <tfoot><tr><td colspan="4">총 {n}건</td></tr></tfoot>
    </table>
  </section>
</main>
<footer>
  생성 시각: {generated} · 출처: <a href="{SOURCE_URL}" target="_blank" rel="noopener">{esc(SOURCE_NAME)} ({SOURCE_URL})</a>
  · 데이터 파일: {esc(csv_path.name)} (전체 {len(rows)}건 중 이번 주 {n}건)
</footer>
<script>{JS}</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="이번 주 공지 리포트 만들기")
    ap.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="공지 CSV 경로")
    ap.add_argument("--today", type=date.fromisoformat, default=date.today(), help="기준 날짜 YYYY-MM-DD")
    ap.add_argument("--out", type=Path, default=OUT, help="저장할 HTML 경로 (기본: report.html)")
    args = ap.parse_args()

    rows = load(args.csv)
    args.out.write_text(build(rows, args.today, args.csv), encoding="utf-8")
    print(f"리포트 -> {args.out}")


if __name__ == "__main__":
    main()
