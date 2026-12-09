"""
modules/theme.py - the visual design of MediStock AI (colours, cards, badges, CSS).

This file ONLY changes how things look. It never reads or changes data.
Every page calls apply_theme() (through modules/ui.py setup_page) so all pages look the same.

COLOUR MEANING - every colour has one job:
    Navy  #16324F   brand colour: header, sidebar, main buttons, historical/actual data
    Teal  #14B8A6   AI and information: forecasts, model results, info boxes
    Green #15803D   healthy / normal stock (OK)
    Amber #B45309   warning: low stock, reorder needed, near expiry, stock at risk
    Red   #B91C1C   critical: expired stock, errors
    Grey  #64748B   neutral labels and secondary text

Badges use a DARK text colour on a LIGHT tinted background so the text is easy to read.
"""

import html

import streamlit as st

NAVY = "#16324F"
TEAL = "#14B8A6"
TEAL_DARK = "#0F766E"
BACKGROUND = "#F5F7FA"
CARD = "#FFFFFF"
TEXT = "#1F2937"
MUTED = "#64748B"
BORDER = "#E2E8F0"

# tone name -> (text/icon colour, tinted background, accent border)
TONES = {
    "good": ("#15803D", "#DCFCE7", "#16A34A"),
    "warning": ("#B45309", "#FEF3C7", "#F59E0B"),
    "critical": ("#B91C1C", "#FEE2E2", "#DC2626"),
    "ai": ("#0F766E", "#CCFBF1", "#14B8A6"),
    "neutral": ("#16324F", "#E8EEF5", "#16324F"),
}

# Status words used in the data -> tone. Used for badges and table colouring.
STATUS_TONES = {
    "OK": "good",
    "Not expired": "good",
    "No": "good",
    "Expected to sell in time": "good",
    "Forecast created": "ai",
    "REORDER": "warning",
    "LOW STOCK + REORDER": "warning",
    "Near expiry": "warning",
    "Yes": "warning",
    "At risk of expiring unsold": "warning",
    "Not calculated": "neutral",
    "Not forecast": "neutral",
    "Expired": "critical",
    "Expired - not usable": "critical",
}

CSS = f"""
<style>
/* ---------- page ---------- */
.block-container {{ padding-top: 3.6rem; padding-bottom: 3rem; max-width: 1400px; }}
html, body, [class*="css"] {{ color: {TEXT}; }}
h2, h3 {{ color: {NAVY}; letter-spacing: -0.01em; }}

/* ---------- header banner ---------- */
.ms-hero {{
  background: linear-gradient(120deg, {NAVY} 0%, #1D4A72 70%, #1F5C7A 100%);
  border-radius: 18px; padding: 22px 28px; margin-bottom: 18px; color: #FFFFFF;
  box-shadow: 0 8px 24px rgba(22, 50, 79, 0.18); position: relative; overflow: hidden;
}}
.ms-hero::after {{
  content: ""; position: absolute; right: -60px; top: -60px; width: 220px; height: 220px;
  border-radius: 50%; background: rgba(20, 184, 166, 0.16);
}}
.ms-hero-row {{ display: flex; align-items: center; gap: 16px; position: relative; z-index: 1; }}
.ms-hero-icon {{
  width: 52px; height: 52px; border-radius: 14px; background: rgba(20, 184, 166, 0.22);
  display: flex; align-items: center; justify-content: center; font-size: 26px; flex-shrink: 0;
}}
.ms-hero h1 {{ color: #FFFFFF !important; font-size: 1.7rem !important; margin: 0 !important; padding: 0 !important;
  font-weight: 700 !important; line-height: 1.2 !important; }}
.ms-hero p {{ color: #CFE0EE; margin: 4px 0 0 0; font-size: 0.95rem; }}
.ms-hero-pills {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; position: relative; z-index: 1; }}
.ms-pill {{ font-size: 0.78rem; font-weight: 600; padding: 4px 11px; border-radius: 999px;
  background: rgba(255,255,255,0.12); color: #FFFFFF; border: 1px solid rgba(255,255,255,0.22); }}
.ms-pill-teal {{ background: rgba(20,184,166,0.25); border-color: rgba(20,184,166,0.6); }}
.ms-pill-amber {{ background: rgba(245,158,11,0.22); border-color: rgba(245,158,11,0.65); }}

/* ---------- stat cards ---------- */
.ms-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin: 4px 0 18px 0; }}
.ms-card {{
  background: {CARD}; border-radius: 14px; padding: 16px 18px; border: 1px solid {BORDER};
  border-left: 5px solid var(--accent); box-shadow: 0 1px 2px rgba(16,24,40,0.05), 0 4px 14px rgba(16,24,40,0.05);
  display: flex; gap: 14px; align-items: flex-start; min-height: 104px;
}}
.ms-card-icon {{ width: 42px; height: 42px; border-radius: 12px; background: var(--tint); color: var(--ink);
  display: flex; align-items: center; justify-content: center; font-size: 21px; flex-shrink: 0; }}
.ms-card-label {{ font-size: 0.76rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: {MUTED}; }}
.ms-card-value {{ font-size: 1.75rem; font-weight: 750; color: {TEXT}; line-height: 1.15; margin-top: 3px; }}
.ms-card-note {{ font-size: 0.8rem; color: var(--ink); margin-top: 4px; font-weight: 600; }}

/* ---------- section titles ---------- */
.ms-section {{ display: flex; align-items: center; gap: 10px; margin: 22px 0 10px 0; }}
.ms-section-bar {{ width: 5px; height: 24px; border-radius: 3px; background: var(--accent); }}
.ms-section-title {{ font-size: 1.2rem; font-weight: 700; color: {NAVY}; }}
.ms-section-sub {{ font-size: 0.85rem; color: {MUTED}; margin-left: 4px; }}

/* ---------- badges ---------- */
.ms-badge {{ display: inline-block; font-size: 0.75rem; font-weight: 700; padding: 3px 10px; border-radius: 999px;
  color: var(--ink); background: var(--tint); border: 1px solid var(--accent); white-space: nowrap; }}

/* ---------- batch / stock bars ---------- */
.ms-bar-row {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px; padding: 12px 16px; margin-bottom: 10px; }}
.ms-bar-head {{ display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap;
  font-size: 0.9rem; margin-bottom: 8px; color: {TEXT}; }}
.ms-bar-head b {{ color: {NAVY}; }}
.ms-bar {{ display: flex; height: 14px; border-radius: 7px; overflow: hidden; background: #EEF2F6; gap: 2px; }}
.ms-bar span {{ display: block; height: 100%; }}
.ms-bar-legend {{ display: flex; gap: 16px; flex-wrap: wrap; font-size: 0.78rem; color: {MUTED}; margin-top: 7px; }}
.ms-dot {{ display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 5px; vertical-align: -1px; }}
.ms-hatch {{ background-image: repeating-linear-gradient(45deg, rgba(255,255,255,0.55) 0 3px, transparent 3px 7px); }}

/* ---------- reorder gauge ---------- */
.ms-gauge {{ position: relative; height: 18px; border-radius: 9px; background: #EEF2F6; margin: 26px 0 30px 0; }}
.ms-gauge-fill {{ position: absolute; left: 0; top: 0; bottom: 0; border-radius: 9px; }}
.ms-gauge-mark {{ position: absolute; top: -8px; bottom: -8px; width: 3px; border-radius: 2px; background: {NAVY}; }}
.ms-gauge-label {{ position: absolute; font-size: 0.75rem; font-weight: 700; white-space: nowrap; transform: translateX(-50%); }}

/* ---------- FEFO chips ---------- */
.ms-chips {{ display: flex; flex-wrap: wrap; gap: 10px; margin: 6px 0 12px 0; }}
.ms-chip {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px; padding: 9px 13px; font-size: 0.85rem; min-width: 160px; }}
.ms-chip-order {{ display: inline-block; background: {NAVY}; color: #FFF; border-radius: 6px; font-size: 0.72rem;
  font-weight: 700; padding: 1px 7px; margin-right: 6px; }}

/* ---------- Streamlit elements ---------- */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {{ border-radius: 14px; }}
div[data-testid="stVerticalBlockBorderWrapper"] {{ background: {CARD}; }}
[data-testid="stMetric"] {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 14px; padding: 14px 16px;
  box-shadow: 0 1px 2px rgba(16,24,40,0.05), 0 4px 14px rgba(16,24,40,0.04); }}
[data-testid="stMetricLabel"] p {{ font-weight: 700; color: {MUTED}; font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.03em; }}
[data-testid="stMetricValue"] {{ color: {TEXT}; font-weight: 750; }}
[data-testid="stDataFrame"] {{ border-radius: 12px; overflow: hidden; box-shadow: 0 1px 2px rgba(16,24,40,0.05); }}
[data-testid="stExpander"] details {{ background: {CARD}; border-radius: 12px; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 6px; background: {CARD}; padding: 6px; border-radius: 12px; border: 1px solid {BORDER}; }}
.stTabs [data-baseweb="tab"] {{ border-radius: 9px; padding: 6px 14px; font-weight: 600; }}
.stTabs [aria-selected="true"] {{ background: #E6F7F5; color: {TEAL_DARK} !important; }}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display: none; }}
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{ font-weight: 600; border-radius: 10px; }}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primaryFormSubmit"]:hover {{
  background: {TEAL_DARK}; border-color: {TEAL_DARK}; }}
[data-testid="stForm"] {{ background: {CARD}; border-radius: 14px; }}
[data-testid="stAlert"] {{ border-radius: 12px; }}
[data-testid="stCaptionContainer"] {{ color: {MUTED}; }}

/* ---------- sidebar ---------- */
[data-testid="stSidebarNav"] a span {{ font-weight: 600; }}
.ms-brand {{ padding: 14px 6px 4px 6px; border-top: 1px solid rgba(255,255,255,0.15); margin-top: 8px; }}
.ms-brand-name {{ font-size: 1.05rem; font-weight: 800; color: #FFFFFF; }}
.ms-brand-name span {{ color: {TEAL}; }}
.ms-brand-sub {{ font-size: 0.78rem; color: #B9CBDC; margin-top: 3px; line-height: 1.4; }}

/* ---------- small screens ---------- */
@media (max-width: 640px) {{
  .ms-hero {{ padding: 16px 18px; }}
  .ms-hero h1 {{ font-size: 1.3rem !important; }}
  .ms-card-value {{ font-size: 1.45rem; }}
}}
</style>
"""


def apply_theme():
    """Add the custom CSS to the page (call once per page)."""
    st.markdown(CSS, unsafe_allow_html=True)


def _tone_style(tone):
    ink, tint, accent = TONES.get(tone, TONES["neutral"])
    return f"--ink:{ink};--tint:{tint};--accent:{accent};"


def badge_html(text, tone=None):
    """A small coloured pill. If no tone is given it is looked up from the status text."""
    if tone is None:
        tone = STATUS_TONES.get(str(text), "neutral")
    return f'<span class="ms-badge" style="{_tone_style(tone)}">{html.escape(str(text))}</span>'


def page_header(title, subtitle="", icon="💊", pills=None):
    """The navy banner at the top of every page. pills = list of (text, kind) with kind '', 'teal' or 'amber'."""
    pill_html = ""
    if pills:
        parts = []
        for text, kind in pills:
            css_class = "ms-pill" + (f" ms-pill-{kind}" if kind else "")
            parts.append(f'<span class="{css_class}">{html.escape(text)}</span>')
        pill_html = '<div class="ms-hero-pills">' + "".join(parts) + "</div>"
    subtitle_html = f"<p>{html.escape(subtitle)}</p>" if subtitle else ""
    st.markdown(
        f'<div class="ms-hero"><div class="ms-hero-row"><div class="ms-hero-icon">{icon}</div>'
        f"<div><h1>{html.escape(title)}</h1>{subtitle_html}</div></div>{pill_html}</div>",
        unsafe_allow_html=True,
    )


def stat_cards(cards):
    """A responsive grid of summary cards.

    cards = list of dictionaries: label, value, icon, tone ('good', 'warning', 'critical', 'ai', 'neutral'), note
    """
    parts = []
    for card in cards:
        note = card.get("note", "")
        note_html = f'<div class="ms-card-note">{html.escape(str(note))}</div>' if note else ""
        parts.append(
            f'<div class="ms-card" style="{_tone_style(card.get("tone", "neutral"))}">'
            f'<div class="ms-card-icon">{card.get("icon", "")}</div><div>'
            f'<div class="ms-card-label">{html.escape(str(card["label"]))}</div>'
            f'<div class="ms-card-value">{html.escape(str(card["value"]))}</div>{note_html}</div></div>'
        )
    st.markdown('<div class="ms-grid">' + "".join(parts) + "</div>", unsafe_allow_html=True)


def section(title, subtitle="", tone="neutral"):
    """A section heading with a coloured bar (teal for AI sections, navy otherwise)."""
    subtitle_html = f'<span class="ms-section-sub">{html.escape(subtitle)}</span>' if subtitle else ""
    st.markdown(
        f'<div class="ms-section" style="{_tone_style(tone)}"><div class="ms-section-bar"></div>'
        f'<span class="ms-section-title">{html.escape(title)}</span>{subtitle_html}</div>',
        unsafe_allow_html=True,
    )


def tone_if(count, tone_when_positive, tone_when_zero="good"):
    """Pick a tone from a count: e.g. expired batches > 0 -> 'critical', 0 -> 'good'."""
    return tone_when_positive if count and count > 0 else tone_when_zero


def _cell_style(value):
    tone = STATUS_TONES.get(str(value))
    if tone is None:
        return ""
    ink, tint, _ = TONES[tone]
    return f"background-color: {tint}; color: {ink}; font-weight: 700;"


def _days_style(value):
    """Colour 'days until expiry': expired red, within 30 days amber, later green."""
    try:
        days = int(value)
    except (TypeError, ValueError):
        return ""
    if days <= 0:
        tone = "critical"
    elif days <= 30:
        tone = "warning"
    else:
        tone = "good"
    ink, tint, _ = TONES[tone]
    return f"background-color: {tint}; color: {ink}; font-weight: 700;"


def style_table(table, status_columns=(), days_columns=(), ai_columns=()):
    """Return a pandas Styler that colours status cells by meaning (display only, data unchanged).

    status_columns : columns holding status words (OK, Expired, REORDER, ...)
    days_columns   : columns holding days until expiry
    ai_columns     : columns holding AI forecast numbers (light teal)
    """
    styler = table.style
    for column in status_columns:
        if column in table.columns:
            styler = styler.map(_cell_style, subset=[column])
    for column in days_columns:
        if column in table.columns:
            styler = styler.map(_days_style, subset=[column])
    ai_ink, ai_tint, _ = TONES["ai"]
    for column in ai_columns:
        if column in table.columns:
            styler = styler.map(lambda _value: f"background-color: {ai_tint}; color: {ai_ink};", subset=[column])
    # Missing values are shown as a dash; decimal numbers with 2 digits.
    float_columns = [column for column in table.columns if str(table[column].dtype).startswith("float")]
    other_columns = [column for column in table.columns if column not in float_columns]
    if other_columns:
        styler = styler.format(na_rep="—", subset=other_columns)
    if float_columns:
        styler = styler.format(precision=2, subset=float_columns, na_rep="—")
    return styler


def tone_columns(table, columns, tone):
    """Colour whole columns with one tone (e.g. the 'reason' column of rejected rows in red)."""
    ink, tint, _ = TONES[tone]
    present = [column for column in columns if column in table.columns]
    return table.style.map(lambda _value: f"background-color: {tint}; color: {ink};", subset=present)


def stock_bar_html(name, details, segments):
    """One horizontal bar split into coloured parts.

    name     : bold text on the left (e.g. batch number)
    details  : text on the right
    segments : list of (units, tone, label, hatched) - widths are proportional to units
    """
    total = sum(units for units, _, _, _ in segments) or 1
    spans = []
    legend = []
    for units, tone, label, hatched in segments:
        _, _, accent = TONES[tone]
        css_class = ' class="ms-hatch"' if hatched else ""
        if units > 0:
            spans.append(f'<span{css_class} style="width:{100 * units / total:.2f}%;background-color:{accent};"></span>')
        legend.append(f'<span><span class="ms-dot{" ms-hatch" if hatched else ""}" style="background-color:{accent};">'
                      f"</span>{html.escape(label)}: <b>{units}</b></span>")
    return (
        f'<div class="ms-bar-row"><div class="ms-bar-head"><b>{html.escape(name)}</b><span>{details}</span></div>'
        f'<div class="ms-bar">{"".join(spans)}</div><div class="ms-bar-legend">{"".join(legend)}</div></div>'
    )


def gauge_html(usable, safety_stock, reorder_point, tone):
    """A bar showing usable stock against the safety-stock and reorder-point markers."""
    scale = max(usable, reorder_point, safety_stock, 1) * 1.15
    _, _, accent = TONES[tone]

    def position(value):
        return 100 * value / scale

    return (
        '<div class="ms-gauge">'
        f'<div class="ms-gauge-fill" style="width:{position(usable):.2f}%;background:{accent};"></div>'
        f'<div class="ms-gauge-mark" style="left:{position(safety_stock):.2f}%;"></div>'
        f'<div class="ms-gauge-label" style="left:{position(safety_stock):.2f}%;top:-24px;color:#B45309;">'
        f"Safety stock {safety_stock:g}</div>"
        f'<div class="ms-gauge-mark" style="left:{position(reorder_point):.2f}%;"></div>'
        f'<div class="ms-gauge-label" style="left:{position(reorder_point):.2f}%;top:22px;color:{NAVY};">'
        f"Reorder point {reorder_point:g}</div>"
        "</div>"
    )
