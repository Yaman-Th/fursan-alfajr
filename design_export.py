import io
import os
import html as _html

import pandas as pd

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.font_manager as fm
    _HAS_MPL = True
except Exception:
    _HAS_MPL = False

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
    _HAS_ARABIC = True
except Exception:
    _HAS_ARABIC = False

_FONT_PROP = None
_FONT_READY = False


def _ensure_arabic_font_file():
    # Ensure an Arabic TTF exists in fonts/ (best-effort download).
    font_dir = os.path.join(os.path.dirname(__file__), "fonts")
    os.makedirs(font_dir, exist_ok=True)

    targets = [
        (
            os.path.join(font_dir, "NotoSansArabic-Regular.ttf"),
            [
                "https://cdn.jsdelivr.net/gh/googlefonts/noto-fonts@main/hinted/ttf/NotoSansArabic/NotoSansArabic-Regular.ttf",
                "https://raw.githubusercontent.com/googlefonts/noto-fonts/main/hinted/ttf/NotoSansArabic/NotoSansArabic-Regular.ttf",
                "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoSansArabic/NotoSansArabic-Regular.ttf",
            ],
        ),
        (
            os.path.join(font_dir, "NotoNaskhArabic-Regular.ttf"),
            [
                "https://cdn.jsdelivr.net/gh/googlefonts/noto-fonts@main/hinted/ttf/NotoNaskhArabic/NotoNaskhArabic-Regular.ttf",
                "https://raw.githubusercontent.com/googlefonts/noto-fonts/main/hinted/ttf/NotoNaskhArabic/NotoNaskhArabic-Regular.ttf",
                "https://github.com/googlefonts/noto-fonts/raw/main/hinted/ttf/NotoNaskhArabic/NotoNaskhArabic-Regular.ttf",
            ],
        ),
    ]

    # Return first existing valid font
    for local, _ in targets:
        if os.path.exists(local) and os.path.getsize(local) > 50000:
            return local

    try:
        import requests
        for local, urls in targets:
            if os.path.exists(local) and os.path.getsize(local) > 50000:
                return local
            for url in urls:
                try:
                    r = requests.get(url, timeout=20, allow_redirects=True)
                    if r.status_code == 200 and len(r.content) > 50000:
                        with open(local, "wb") as f:
                            f.write(r.content)
                        return local
                except Exception:
                    continue
    except Exception:
        pass
    # fallback: any existing
    for local, _ in targets:
        if os.path.exists(local) and os.path.getsize(local) > 50000:
            return local
    return None


def _init_font():
    global _FONT_PROP, _FONT_READY
    if _FONT_READY or not _HAS_MPL:
        return
    _FONT_READY = True
    font_dir = os.path.join(os.path.dirname(__file__), "fonts")
    bundled = [
        os.path.join(font_dir, "NotoSansArabic-Regular.ttf"),
        os.path.join(font_dir, "NotoNaskhArabic-Regular.ttf"),
        os.path.join(font_dir, "Amiri-Regular.ttf"),
        os.path.join(font_dir, "Cairo-Regular.ttf"),
    ]
    windows = [
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/tahoma.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/calibri.ttf",
    ]
    linux = [
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    has_bundled = any(os.path.exists(p) for p in bundled)
    if not has_bundled:
        dl = _ensure_arabic_font_file()
        if dl and dl not in bundled:
            bundled.insert(0, dl)

    # Prefer system Arabic fonts on Windows (best glyph coverage), bundled fonts on Linux/cloud.
    if os.name == "nt":
        candidates = windows + bundled + linux
    else:
        candidates = bundled + linux + windows
    for path in candidates:
        if os.path.exists(path):
            try:
                fm.fontManager.addfont(path)
                prop = fm.FontProperties(fname=path)
                family = prop.get_name()
                # Use family fallback list so missing glyphs (e.g. %, |) can fall back.
                _FONT_PROP = fm.FontProperties(family=[family, "DejaVu Sans", "Arial", "Tahoma", "sans-serif"])
                plt.rcParams["font.family"] = "sans-serif"
                plt.rcParams["font.sans-serif"] = [family, "DejaVu Sans", "Arial", "Tahoma"]
                plt.rcParams["axes.unicode_minus"] = False
                return
            except Exception:
                continue


def _shape(text):
    s = str(text)
    if not s:
        return s
    # only reshape if contains arabic
    if not any("\u0600" <= ch <= "\u06FF" for ch in s):
        return s
    if not _HAS_ARABIC:
        return s
    try:
        import re
        # Protect number/date/percent runs so bidi doesn't reverse their digit order.
        placeholders = []
        def _hold(m):
            # Use letters-only placeholder (digits would be bidi-reordered).
            n = len(placeholders)
            key = f"XNUM{chr(65 + (n % 26))}{chr(65 + ((n // 26) % 26))}X"
            placeholders.append((key, m.group(0)))
            return key
        protected = re.sub(r"[0-9\u0660-\u0669]+(?:[./:\-\u2192\u2190%][0-9\u0660-\u0669%]+)*%?|%", _hold, s)
        reshaped = arabic_reshaper.reshape(protected)
        visual = get_display(reshaped)
        for key, token in placeholders:
            if key in visual:
                visual = visual.replace(key, token)
            else:
                rkey = key[::-1]
                visual = visual.replace(rkey, token)
        return visual
    except Exception:
        try:
            return get_display(arabic_reshaper.reshape(str(text)))
        except Exception:
            return str(text)


# Dawn palette (night navy, moon white, star yellow)
DAWN_NAVY = "#0f1f3a"
DAWN_NAVY_2 = "#1b2f52"
DAWN_GOLD = "#f4c542"
DAWN_GOLD_SOFT = "#ffe58a"
DAWN_BG = "#f7f8fb"
DAWN_WHITE = "#ffffff"


def _draw_stars(ax, count=28):
    # decorative stars in top area (axes coordinates)
    import random
    rnd = random.Random(42)
    for _ in range(count):
        x = rnd.uniform(0.02, 0.98)
        y = rnd.uniform(0.78, 0.98)
        s = rnd.uniform(10, 45)
        alpha = rnd.uniform(0.35, 0.95)
        marker = "*" if rnd.random() > 0.3 else "o"
        ax.scatter([x], [y], s=s, marker=marker, color=DAWN_GOLD if marker == "*" else DAWN_GOLD_SOFT,
                   alpha=alpha, transform=ax.transAxes, zorder=5, edgecolors="none")


def _draw_moon(ax):
    # simple moon (white circle + navy cutout) in top-right
    from matplotlib.patches import Circle
    moon = Circle((0.94, 0.90), 0.035, transform=ax.transAxes, color=DAWN_WHITE, zorder=6)
    ax.add_patch(moon)
    cut = Circle((0.955, 0.905), 0.028, transform=ax.transAxes, color=DAWN_NAVY, zorder=7)
    ax.add_patch(cut)


def leaderboard_to_jpeg(df: pd.DataFrame, title: str = "لوحة الصدارة - فرسان الفجر", subtitle: str = ""):
    if not _HAS_MPL or df is None or df.empty:
        return None
    _init_font()
    # prepare display df (shape arabic for matplotlib)
    display = df.copy()
    for c in display.columns:
        display[c] = display[c].map(_shape)
    cols = list(display.columns)
    data = display.values.tolist()

    # RTL: reverse columns
    cols = list(reversed(cols))
    data = [list(reversed(row)) for row in data]

    fig_h = max(3.2, 0.65 * (len(data) + 3.2))
    fig, ax = plt.subplots(figsize=(12, fig_h))
    ax.axis("off")
    fig.patch.set_facecolor(DAWN_BG)
    ax.set_facecolor(DAWN_BG)

    # header band
    from matplotlib.patches import Rectangle
    ax.add_patch(Rectangle((0, 0.82), 1, 0.18, transform=ax.transAxes, color=DAWN_NAVY, zorder=0, clip_on=False))
    ax.add_patch(Rectangle((0, 0.82), 1, 0.012, transform=ax.transAxes, color=DAWN_GOLD, zorder=1, clip_on=False))
    _draw_stars(ax)
    _draw_moon(ax)

    table = ax.table(cellText=data, colLabels=cols, loc="center", cellLoc="center", bbox=[0.02, 0.05, 0.96, 0.72])
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 1.5)

    header_color = DAWN_NAVY_2
    for i in range(len(cols)):
        cell = table[0, i]
        cell.set_facecolor(header_color)
        cell.set_text_props(color=DAWN_WHITE, fontweight="bold")
    for i in range(1, len(data) + 1):
        bg = "#f3f6fb" if i % 2 == 0 else DAWN_WHITE
        for j in range(len(cols)):
            table[i, j].set_facecolor(bg)
            table[i, j].set_text_props(color="#16233d")
    for key, cell in table.get_celld().items():
        cell.set_edgecolor("#d8deea")
        cell.set_linewidth(0.6)
        if _FONT_PROP is not None:
            cell.get_text().set_fontproperties(_FONT_PROP)

    title_text = _shape(title)
    title_kwargs = dict(transform=ax.transAxes, ha="center", va="center", fontsize=20, fontweight="bold", color=DAWN_WHITE)
    if _FONT_PROP is not None:
        title_kwargs["fontproperties"] = _FONT_PROP
    ax.text(0.5, 0.92, title_text, **title_kwargs)
    if subtitle:
        sub_kwargs = dict(transform=ax.transAxes, ha="center", va="center", fontsize=10, color=DAWN_GOLD_SOFT)
        if _FONT_PROP is not None:
            sub_kwargs["fontproperties"] = _FONT_PROP
        ax.text(0.5, 0.86, _shape(subtitle), **sub_kwargs)

    buf = io.BytesIO()
    fig.savefig(buf, format="jpeg", dpi=200, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()


def _esc(v):
    return _html.escape(str(v))


def daily_attendance_to_html(date_str: str, sections, title: str = "فرسان اليوم", subtitle: str = ""):
    """sections: list of dicts {group_name, attendees:[str], count:int}"""
    sections = sections or []
    cards = []
    for sec in sections:
        names = sec.get("attendees") or []
        group = _esc(sec.get("group_name", ""))
        count = int(sec.get("count", len(names)))
        if names:
            items = "".join(f"<li>{_esc(n)}</li>" for n in names)
            body = f"<ul class='names'>{items}</ul>"
        else:
            body = "<div class='empty'>لا يوجد حضور مسجل</div>"
        cards.append(f"""
        <section class="group-card {'has' if count else 'none'}">
          <div class="group-head">
            <span class="group-name">{group}</span>
            <span class="count">{count}</span>
          </div>
          {body}
        </section>""")
    cards_html = "\n".join(cards) if cards else "<div class='empty'>لا توجد مجموعات.</div>"
    sub = subtitle or f"تاريخ: {_esc(date_str)}"

    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{_esc(title)}</title>
<style>
  :root {{
    --navy:#0f1f3a; --navy2:#1b2f52; --gold:#f4c542; --gold-soft:#ffe58a; --bg:#f5f7fb; --white:#ffffff; --ink:#16233d;
  }}
  * {{ box-sizing:border-box; }}
  body {{ font-family: Tahoma, Arial, sans-serif; background:radial-gradient(1200px 500px at 50% -10%, #223a66 0%, var(--bg) 55%); margin:0; padding:24px; color:var(--ink); }}
  .card {{ max-width: 1200px; margin: 0 auto; background:var(--white); border-radius:18px; box-shadow:0 10px 30px rgba(15,31,58,.15); overflow:hidden; border:1px solid #e6e9f2; }}
  .hero {{ position:relative; background:linear-gradient(135deg,var(--navy),var(--navy2)); color:#fff; padding:30px 24px 26px; text-align:center; overflow:hidden; }}
  .hero:before {{ content:""; position:absolute; inset:0; background-image:radial-gradient(#ffe58a 1px, transparent 1px), radial-gradient(#f4c542 1px, transparent 1px); background-size:120px 120px, 70px 70px; background-position:0 0, 30px 20px; opacity:.35; }}
  .moon {{ position:absolute; top:18px; left:28px; width:54px; height:54px; background:#fff; border-radius:50%; box-shadow:0 0 0 6px rgba(255,255,255,.06); }}
  .moon:after {{ content:""; position:absolute; top:6px; right:-6px; width:46px; height:46px; background:var(--navy); border-radius:50%; }}
  .hero h1 {{ position:relative; margin:0; font-size:34px; letter-spacing:.3px; }}
  .hero p {{ position:relative; margin:10px 0 0; color:var(--gold-soft); font-size:15px; }}
  .badge {{ display:inline-block; margin-top:10px; padding:6px 14px; border:1px solid rgba(244,197,66,.5); color:var(--gold-soft); border-radius:999px; font-size:12px; position:relative; }}
  .content {{ padding:20px; background:linear-gradient(#fff,#fbfcff); }}
  .grid {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap:16px; }}
  .group-card {{ border:1px solid #e3e8f2; border-radius:14px; overflow:hidden; background:#fff; min-height:120px; }}
  .group-card.has {{ border-color:#d7deea; box-shadow:0 2px 8px rgba(15,31,58,.05); }}
  .group-head {{ display:flex; align-items:center; justify-content:space-between; gap:10px; padding:12px 14px; background:linear-gradient(135deg,var(--navy2),#243a63); color:#fff; }}
  .group-name {{ font-weight:700; font-size:16px; }}
  .count {{ background:var(--gold); color:#1a1a1a; min-width:28px; height:28px; padding:0 8px; border-radius:999px; display:inline-flex; align-items:center; justify-content:center; font-weight:700; font-size:13px; }}
  .names {{ list-style:none; margin:0; padding:10px 14px 14px; }}
  .names li {{ padding:8px 6px; border-bottom:1px dashed #e8ecf3; }}
  .names li:last-child {{ border-bottom:none; }}
  .empty {{ padding:16px 14px; color:#7b8798; font-size:14px; }}
  .footer {{ padding:12px 20px 20px; color:#6b7280; font-size:13px; text-align:center; }}
  @media print {{ body {{ background:#fff; padding:0; }} .card {{ box-shadow:none; }} }}
</style>
</head>
<body>
  <div class="card">
    <div class="hero">
      <div class="moon"></div>
      <h1>🌅 {_esc(title)}</h1>
      <p>{sub}</p>
      <div class="badge">فرسان الفجر</div>
    </div>
    <div class="content">
      <div class="grid">
        {cards_html}
      </div>
    </div>
    <div class="footer">تم الإنشاء من نظام فرسان الفجر</div>
  </div>
</body>
</html>"""


def daily_attendance_to_jpeg(date_str: str, sections, title: str = "فرسان اليوم", subtitle: str = ""):
    """Render daily attendance sections as a JPEG image (dawn theme)."""
    if not _HAS_MPL:
        return None
    _init_font()
    sections = sections or []
    # layout calculations
    cols_n = 2
    rows_n = max(1, (len(sections) + cols_n - 1) // cols_n)
    # estimate height based on max names in a row
    row_heights = []
    for r in range(rows_n):
        max_items = 0
        for c in range(cols_n):
            idx = r * cols_n + c
            if idx < len(sections):
                max_items = max(max_items, len(sections[idx].get("attendees") or []))
        row_heights.append(max(1.2, 0.55 + 0.35 * max(1, max_items)))
    total_h = 2.2 + sum(row_heights) + 0.6
    fig_w = 12
    fig, ax = plt.subplots(figsize=(fig_w, total_h))
    ax.axis("off")
    fig.patch.set_facecolor(DAWN_BG)
    ax.set_facecolor(DAWN_BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    from matplotlib.patches import FancyBboxPatch, Rectangle
    # Header band
    header_h = 1.3 / total_h
    ax.add_patch(Rectangle((0, 1 - header_h), 1, header_h, transform=ax.transAxes, color=DAWN_NAVY, zorder=0, clip_on=False))
    ax.add_patch(Rectangle((0, 1 - header_h), 1, 0.012, transform=ax.transAxes, color=DAWN_GOLD, zorder=1, clip_on=False))
    _draw_stars(ax)
    _draw_moon(ax)
    title_kwargs = dict(transform=ax.transAxes, ha="center", va="center", fontsize=22, fontweight="bold", color=DAWN_WHITE)
    if _FONT_PROP is not None:
        title_kwargs["fontproperties"] = _FONT_PROP
    ax.text(0.5, 1 - header_h/2 + 0.01, _shape(title), **title_kwargs)
    sub = subtitle or f"تاريخ: {date_str}"
    sub_kwargs = dict(transform=ax.transAxes, ha="center", va="center", fontsize=11, color=DAWN_GOLD_SOFT)
    if _FONT_PROP is not None:
        sub_kwargs["fontproperties"] = _FONT_PROP
    ax.text(0.5, 1 - header_h/2 - 0.035, _shape(sub), **sub_kwargs)

    # Cards area
    top = 1 - header_h - 0.03
    bottom_margin = 0.05
    usable_h = top - bottom_margin
    x_pad = 0.04
    gap_x = 0.03
    gap_y = 0.02
    card_w = (1 - 2 * x_pad - gap_x * (cols_n - 1)) / cols_n
    # compute row heights proportional
    sum_h = sum(row_heights)
    y = top
    for r in range(rows_n):
        rh = usable_h * (row_heights[r] / sum_h) - gap_y
        for c in range(cols_n):
            idx = r * cols_n + c
            if idx >= len(sections):
                continue
            sec = sections[idx]
            names = sec.get("attendees") or []
            group_name = str(sec.get("group_name", ""))
            count = int(sec.get("count", len(names)))
            # RTL-ish: put first column on the right
            col_pos = (cols_n - 1 - c)
            x = x_pad + col_pos * (card_w + gap_x)
            y0 = y - rh
            # card background
            card = FancyBboxPatch((x, y0), card_w, rh, boxstyle="round,pad=0.005,rounding_size=0.01",
                                  transform=ax.transAxes, linewidth=0.8, edgecolor="#d7deea",
                                  facecolor=DAWN_WHITE, zorder=2)
            ax.add_patch(card)
            # header
            hh = min(0.06, rh * 0.28)
            head = FancyBboxPatch((x, y0 + rh - hh), card_w, hh, boxstyle="round,pad=0.005,rounding_size=0.01",
                                  transform=ax.transAxes, linewidth=0, facecolor=DAWN_NAVY_2, zorder=3)
            ax.add_patch(head)
            # cover bottom corners of header to look flat-bottomed
            ax.add_patch(Rectangle((x, y0 + rh - hh), card_w, hh * 0.35, transform=ax.transAxes,
                                   color=DAWN_NAVY_2, zorder=3, clip_on=False))
            name_kwargs = dict(transform=ax.transAxes, ha="right", va="center", fontsize=12, fontweight="bold", color=DAWN_WHITE, zorder=4)
            if _FONT_PROP is not None:
                name_kwargs["fontproperties"] = _FONT_PROP
            ax.text(x + card_w - 0.015, y0 + rh - hh/2, _shape(group_name), **name_kwargs)
            # count badge
            badge = FancyBboxPatch((x + 0.012, y0 + rh - hh/2 - 0.012), 0.035, 0.024,
                                   boxstyle="round,pad=0.002,rounding_size=0.012",
                                   transform=ax.transAxes, linewidth=0, facecolor=DAWN_GOLD, zorder=4)
            ax.add_patch(badge)
            count_kwargs = dict(transform=ax.transAxes, ha="center", va="center", fontsize=9, fontweight="bold", color="#1a1a1a", zorder=5)
            if _FONT_PROP is not None:
                count_kwargs["fontproperties"] = _FONT_PROP
            ax.text(x + 0.0295, y0 + rh - hh/2, str(count), **count_kwargs)
            # names
            if names:
                area_top = y0 + rh - hh - 0.015
                line_h = (rh - hh - 0.03) / max(1, len(names))
                line_h = max(0.022, min(0.04, line_h))
                for i, name in enumerate(names):
                    yy = area_top - i * line_h
                    if yy < y0 + 0.01:
                        break
                    item_kwargs = dict(transform=ax.transAxes, ha="right", va="top", fontsize=10, color="#1d2b45", zorder=4)
                    if _FONT_PROP is not None:
                        item_kwargs["fontproperties"] = _FONT_PROP
                    ax.text(x + card_w - 0.02, yy, _shape(f"- {name}"), **item_kwargs)
            else:
                empty_kwargs = dict(transform=ax.transAxes, ha="center", va="center", fontsize=10, color="#7b8798", zorder=4)
                if _FONT_PROP is not None:
                    empty_kwargs["fontproperties"] = _FONT_PROP
                ax.text(x + card_w/2, y0 + (rh - hh)/2, _shape("لا يوجد حضور مسجل"), **empty_kwargs)
        y = y0 - gap_y

    buf = io.BytesIO()
    fig.savefig(buf, format="jpeg", dpi=200, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()


def leaderboard_to_html(df: pd.DataFrame, title: str = "لوحة الصدارة - فرسان الفجر", subtitle: str = ""):
    if df is None or df.empty:
        body_rows = "<tr><td colspan='6' style='padding:24px;text-align:center;color:#6b7280'>لا توجد بيانات</td></tr>"
        headers = "".join(f"<th>{_esc(c)}</th>" for c in ["الترتيب", "الطالب", "المجموعة", "مكان السكن", "أيام الحضور", "نسبة الحضور %"])
    else:
        headers = "".join(f"<th>{_esc(c)}</th>" for c in df.columns)
        rows_html = []
        for i, (_, row) in enumerate(df.iterrows(), start=1):
            tds = "".join(f"<td>{_esc(row[c])}</td>" for c in df.columns)
            rows_html.append(f"<tr class='{'alt' if i % 2 == 0 else ''}'>{tds}</tr>")
        body_rows = "\n".join(rows_html)

    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{_esc(title)}</title>
<style>
  :root {{
    --navy:#0f1f3a; --navy2:#1b2f52; --gold:#f4c542; --gold-soft:#ffe58a; --bg:#f5f7fb; --white:#ffffff; --ink:#16233d;
  }}
  * {{ box-sizing:border-box; }}
  body {{ font-family: Tahoma, Arial, sans-serif; background:radial-gradient(1200px 500px at 50% -10%, #223a66 0%, var(--bg) 55%); margin:0; padding:24px; color:var(--ink); }}
  .card {{ max-width: 1100px; margin: 0 auto; background:var(--white); border-radius:18px; box-shadow:0 10px 30px rgba(15,31,58,.15); overflow:hidden; border:1px solid #e6e9f2; }}
  .hero {{ position:relative; background:linear-gradient(135deg,var(--navy),var(--navy2)); color:#fff; padding:30px 24px 26px; text-align:center; overflow:hidden; }}
  .hero:before {{ content:""; position:absolute; inset:0; background-image:radial-gradient(#ffe58a 1px, transparent 1px), radial-gradient(#f4c542 1px, transparent 1px); background-size:120px 120px, 70px 70px; background-position:0 0, 30px 20px; opacity:.35; }}
  .moon {{ position:absolute; top:18px; left:28px; width:54px; height:54px; background:#fff; border-radius:50%; box-shadow:0 0 0 6px rgba(255,255,255,.06); }}
  .moon:after {{ content:""; position:absolute; top:6px; right:-6px; width:46px; height:46px; background:var(--navy); border-radius:50%; }}
  .hero h1 {{ position:relative; margin:0; font-size:34px; letter-spacing:.3px; }}
  .hero p {{ position:relative; margin:10px 0 0; color:var(--gold-soft); font-size:15px; }}
  .badge {{ display:inline-block; margin-top:10px; padding:6px 14px; border:1px solid rgba(244,197,66,.5); color:var(--gold-soft); border-radius:999px; font-size:12px; position:relative; }}
  .content {{ padding:20px; background:linear-gradient(#fff,#fbfcff); }}
  table {{ width:100%; border-collapse:collapse; font-size:16px; overflow:hidden; border-radius:12px; }}
  th, td {{ padding:12px 10px; border-bottom:1px solid #e6eaf2; text-align:center; }}
  th {{ background:var(--navy2); color:#fff; font-weight:700; border-bottom:2px solid var(--gold); }}
  tr.alt td {{ background:#f6f8fc; }}
  .footer {{ padding:12px 20px 20px; color:#6b7280; font-size:13px; text-align:center; }}
  @media print {{ body {{ background:#fff; padding:0; }} .card {{ box-shadow:none; }} }}
</style>
</head>
<body>
  <div class="card">
    <div class="hero">
      <div class="moon"></div>
      <h1>🌅 {_esc(title)}</h1>
      <p>{_esc(subtitle or "مسابقة المواظبة على صلاة الفجر في المسجد")}</p>
      <div class="badge">فرسان الفجر</div>
    </div>
    <div class="content">
      <table>
        <thead><tr>{headers}</tr></thead>
        <tbody>
          {body_rows}
        </tbody>
      </table>
    </div>
    <div class="footer">تم الإنشاء من نظام فرسان الفجر</div>
  </div>
</body>
</html>"""
