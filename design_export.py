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


def _init_font():
    global _FONT_PROP, _FONT_READY
    if _FONT_READY or not _HAS_MPL:
        return
    _FONT_READY = True
    font_dir = os.path.join(os.path.dirname(__file__), "fonts")
    candidates = [
        os.path.join(font_dir, "Amiri-Regular.ttf"),
        os.path.join(font_dir, "DroidNaskh-Bold.ttf"),
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/tahoma.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                fm.fontManager.addfont(path)
                _FONT_PROP = fm.FontProperties(fname=path)
                family = _FONT_PROP.get_name()
                plt.rcParams["font.family"] = "sans-serif"
                plt.rcParams["font.sans-serif"] = [family, "DejaVu Sans"]
                return
            except Exception:
                continue


def _shape(text):
    s = str(text)
    if not _HAS_ARABIC:
        return s
    # only reshape if contains arabic
    if not any("\u0600" <= ch <= "\u06FF" for ch in s):
        return s
    try:
        return get_display(arabic_reshaper.reshape(s))
    except Exception:
        return s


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

    fig_h = max(2.5, 0.6 * (len(data) + 2))
    fig, ax = plt.subplots(figsize=(12, fig_h))
    ax.axis("off")
    table = ax.table(cellText=data, colLabels=cols, loc="center", cellLoc="center")
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 1.6)

    header_color = "#1f6f43"
    for i in range(len(cols)):
        cell = table[0, i]
        cell.set_facecolor(header_color)
        cell.set_text_props(color="white", fontweight="bold")
    for i in range(1, len(data) + 1):
        bg = "#f6fbf7" if i % 2 == 0 else "white"
        for j in range(len(cols)):
            table[i, j].set_facecolor(bg)
    for key, cell in table.get_celld().items():
        cell.set_edgecolor("#cfe3d6")
        cell.set_linewidth(0.6)
        if _FONT_PROP is not None:
            cell.get_text().set_fontproperties(_FONT_PROP)

    title_text = _shape(title)
    ax.set_title(title_text, fontsize=18, fontweight="bold", pad=18, color=header_color)
    if subtitle:
        fig.text(0.5, 0.01, _shape(subtitle), ha="center", va="bottom", fontsize=10, color="#555555")

    buf = io.BytesIO()
    fig.savefig(buf, format="jpeg", dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def _esc(v):
    return _html.escape(str(v))


def leaderboard_to_html(df: pd.DataFrame, title: str = "لوحة الصدارة - فرسان الفجر", subtitle: str = ""):
    if df is None or df.empty:
        body_rows = "<tr><td colspan='6' style='padding:24px;text-align:center'>لا توجد بيانات</td></tr>"
        headers = "".join(f"<th>{_esc(c)}</th>" for c in ["الترتيب","الطالب","المجموعة","الموقع","أيام الحضور","نسبة الحضور %"])
    else:
        headers = "".join(f"<th>{_esc(c)}</th>" for c in df.columns)
        rows_html = []
        for _, row in df.iterrows():
            tds = "".join(f"<td>{_esc(row[c])}</td>" for c in df.columns)
            rows_html.append(f"<tr>{tds}</tr>")
        body_rows = "\n".join(rows_html)

    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{_esc(title)}</title>
<style>
  body {{ font-family: Tahoma, Arial, sans-serif; background:#f4f8f5; margin:0; padding:24px; color:#16321f; }}
  .card {{ max-width: 1100px; margin: 0 auto; background:#fff; border-radius:16px; box-shadow:0 6px 24px rgba(0,0,0,.08); overflow:hidden; }}
  .hero {{ background: linear-gradient(135deg,#1f6f43,#2ea66a); color:#fff; padding:28px 24px; text-align:center; }}
  .hero h1 {{ margin:0; font-size:32px; }}
  .hero p {{ margin:8px 0 0; opacity:.95; }}
  .content {{ padding:20px; }}
  table {{ width:100%; border-collapse:collapse; font-size:16px; }}
  th, td {{ padding:12px 10px; border-bottom:1px solid #e3eee7; text-align:center; }}
  th {{ background:#eaf5ee; color:#1f5a38; font-weight:700; }}
  tr:nth-child(even) td {{ background:#fbfefd; }}
  .footer {{ padding:12px 20px 20px; color:#5a6b62; font-size:13px; text-align:center; }}
  @media print {{ body {{ background:#fff; padding:0; }} .card {{ box-shadow:none; }} }}
</style>
</head>
<body>
  <div class="card">
    <div class="hero">
      <h1>🌅 {_esc(title)}</h1>
      <p>{_esc(subtitle or "مسابقة المواظبة على صلاة الفجر في المسجد")}</p>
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
