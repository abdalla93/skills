#!/usr/bin/env python3
"""Generate accessible, theme-aware inline SVG charts for a research-report HTML file.

Stdlib only (Python 3.9+). Output is a single <svg> element that relies on the
chart classes defined in the research-report house stylesheet (.rr-chart, .rr-c1…,
.rr-ax, .rr-grid, .rr-val, …). Never paste raw output from another chart tool:
run the numbers through this script so geometry and labels stay accurate.

Usage:
  python make_chart.py --example bar > chart.json     # print a starter spec
  python make_chart.py --spec chart.json              # SVG to stdout
  python make_chart.py --spec - < chart.json --out chart.svg

Spec types: bar (vertical / horizontal / grouped / stacked), line, dot (dot or
range plot), donut. Run --example TYPE for every field.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import sys
from typing import Any, Iterable, Sequence

MAX_SERIES = 6
_PALETTE_CLASSES = ("rr-c1", "rr-c2", "rr-c3", "rr-c4", "rr-c5", "rr-c6")
_TEXT_MAIN = 14
_TEXT_AX = 13
_TEXT_VAL = 12.5


class SpecError(ValueError):
    """Raised when a chart spec is malformed. The message is user-facing."""


# ─────────────────────────────────────────────────────────────────────────────
# Examples
# ─────────────────────────────────────────────────────────────────────────────

EXAMPLES: dict[str, dict[str, Any]] = {
    "bar": {
        "type": "bar",
        "title": "Global passenger EV sales by region, 2020–2025 (millions)",
        "desc": "Stacked bar chart: annual passenger electric car sales in China, Europe and the rest of the world, 2020 to 2025. China grows from about 1.1 million to 12.4 million.",
        "categories": ["2020", "2021", "2022", "2023", "2024", "2025"],
        "series": [
            {"name": "China", "values": [1.1, 3.3, 5.9, 8.1, 11.0, 12.4]},
            {"name": "Europe", "values": [1.3, 2.3, 2.7, 3.3, 3.3, 3.9]},
            {"name": "Rest of world", "values": [0.5, 0.9, 1.4, 2.1, 3.1, 4.2]},
        ],
        "stacked": True,
        "horizontal": False,
        "showValues": True,
        "valuePrefix": "",
        "valueSuffix": "",
    },
    "line": {
        "type": "line",
        "title": "Share of electricity generated from renewables, 2015–2025 (%)",
        "categories": ["2015", "2017", "2019", "2021", "2023", "2025"],
        "series": [
            {"name": "European Union", "values": [29.0, 31.0, 34.0, 37.5, 44.0, 48.0]},
            {"name": "World", "values": [23.0, 25.0, 26.5, 28.0, 30.5, 33.0]},
        ],
        "valueSuffix": "%",
        "yMin": 0,
    },
    "dot": {
        "type": "dot",
        "title": "Reported accuracy across five independent evaluations (%, range)",
        "items": [
            {"label": "Model A", "value": 82, "low": 78, "high": 86, "group": "Open weights"},
            {"label": "Model B", "value": 74, "low": 69, "high": 79, "group": "Open weights"},
            {"label": "Model C", "value": 88, "low": 85, "high": 91, "group": "Proprietary"},
            {"label": "Model D", "value": 79, "low": 72, "high": 84, "group": "Proprietary"},
        ],
        "valueSuffix": "%",
    },
    "donut": {
        "type": "donut",
        "title": "Where the world's electricity came from, 2024 (share of generation)",
        "items": [
            {"label": "Coal", "value": 34},
            {"label": "Gas", "value": 22},
            {"label": "Hydro", "value": 14},
            {"label": "Nuclear", "value": 9},
            {"label": "Wind & solar", "value": 14},
            {"label": "Other", "value": 7},
        ],
        "centerValue": "41%",
        "centerLabel": "low-carbon",
    },
}


# ─────────────────────────────────────────────────────────────────────────────
# Small helpers
# ─────────────────────────────────────────────────────────────────────────────

def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def require(cond: bool, message: str) -> None:
    if not cond:
        raise SpecError(message)


def clean_num(value: float, decimals: int = 2) -> str:
    if abs(value) < 10 ** (-(decimals + 1)):
        value = 0.0
    text = f"{value:,.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def fmt(value: float, prefix: str = "", suffix: str = "", decimals: int | None = None) -> str:
    if decimals is None:
        text = clean_num(float(value), 2)
    else:
        text = f"{value:,.{max(0, int(decimals))}f}"
    return f"{prefix}{text}{suffix}"


def est_width(text: str, size: float, mono: bool = False) -> float:
    """Rough rendered text width in px; good enough for margins and wrapping."""
    factor = 0.6 if mono else 0.545
    return len(text) * size * factor


def wrap_label(text: str, max_chars: int, max_lines: int = 2) -> list[str]:
    text = " ".join(str(text).split())
    if max_chars < 3:
        max_chars = 3
    if len(text) <= max_chars:
        return [text]
    words = text.split(" ")
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_chars:
            current = candidate
            continue
        if current:
            lines.append(current)
        while len(word) > max_chars:
            lines.append(word[:max_chars])
            word = word[max_chars:]
        current = word
    if current:
        lines.append(current)
    if len(lines) > max_lines:
        kept = lines[: max_lines - 1]
        tail = " ".join(lines[max_lines - 1 :])
        if len(tail) > max_chars:
            tail = tail[: max_chars - 1].rstrip() + "…"
        kept.append(tail)
        lines = kept
    return lines


def nice_num(x: float, round_: bool) -> float:
    if x <= 0:
        return 1.0
    exp = math.floor(math.log10(x))
    frac = x / (10 ** exp)
    if round_:
        if frac < 1.5:
            nf = 1.0
        elif frac < 3.0:
            nf = 2.0
        elif frac < 7.0:
            nf = 5.0
        else:
            nf = 10.0
    else:
        if frac <= 1.0:
            nf = 1.0
        elif frac <= 2.0:
            nf = 2.0
        elif frac <= 5.0:
            nf = 5.0
        else:
            nf = 10.0
    return nf * (10 ** exp)


def nice_ticks(lo: float, hi: float, target: int = 5) -> tuple[float, float, list[float]]:
    """Return (domain_min, domain_max, ticks) with human-friendly steps."""
    if not (math.isfinite(lo) and math.isfinite(hi)):
        raise SpecError("axis bounds must be finite numbers")
    if hi < lo:
        lo, hi = hi, lo
    if hi == lo:
        if hi == 0:
            hi = 1.0
        else:
            pad = abs(hi) * 0.2
            lo, hi = lo - pad, hi + pad
    span = nice_num(hi - lo, False)
    step = nice_num(span / max(1, target - 1), True)
    dmin = math.floor(lo / step + 1e-9) * step
    dmax = math.ceil(hi / step - 1e-9) * step
    ticks: list[float] = []
    value = dmin
    guard = 0
    while value <= dmax + step * 1e-6 and guard < 40:
        ticks.append(round(value, 10))
        value += step
        guard += 1
    if len(ticks) > 10:
        return nice_ticks(lo, hi, target + 2)
    return round(dmin, 10), round(dmax, 10), ticks


def make_uid(spec: dict[str, Any], kind: str) -> str:
    blob = json.dumps(spec, sort_keys=True, ensure_ascii=False, default=str)
    digest = hashlib.sha1(blob.encode("utf-8")).hexdigest()[:10]
    return f"rr-chart-{kind}-{digest}"


def svg_open(spec: dict[str, Any], kind: str, width: int, height: int, chart_class: str) -> tuple[str, str, list[str]]:
    uid = make_uid(spec, kind)
    title_id, desc_id = f"{uid}-t", f"{uid}-d"
    title = esc(spec["title"])
    desc = esc(spec.get("desc") or "")
    lines = [
        f'<svg class="rr-chart {chart_class}" viewBox="0 0 {width} {height}" role="img" '
        f'aria-labelledby="{title_id} {desc_id}" xmlns="http://www.w3.org/2000/svg" focusable="false">',
        f'<title id="{title_id}">{title}</title>',
        f'<desc id="{desc_id}">{desc}</desc>',
    ]
    return uid, desc, lines


def legend_layout(
    entries: Sequence[tuple[int, str]],
    width: int,
    left: float,
    top: float,
    max_width: float,
) -> tuple[list[str], float]:
    """Lay out legend entries in rows. Returns (svg lines, total height used)."""
    lines: list[str] = []
    if not entries:
        return lines, 0.0
    x = left
    y = top + 12
    row_h = 22.0
    swatch = 11.0
    for idx, name in entries:
        label = str(name)
        item_w = swatch + 6 + est_width(label, 13) + 20
        if x > left and x + item_w > left + max_width:
            x = left
            y += row_h
        lines.append(
            f'<rect x="{x:.1f}" y="{y - 9:.1f}" width="{swatch:.1f}" height="{swatch:.1f}" rx="3" class="rr-c{idx}"/>'
        )
        lines.append(f'<text x="{x + swatch + 6:.1f}" y="{y:.1f}" class="rr-legend">{esc(label)}</text>')
        x += item_w
    return lines, (y - top) + 8


def series_legend_entries(series: Sequence[dict[str, Any]]) -> list[tuple[int, str]]:
    if len(series) <= 1:
        return []
    return [(i + 1, str(s.get("name") or f"Series {i + 1}")) for i, s in enumerate(series)]


def prefix_suffix(spec: dict[str, Any]) -> tuple[str, str]:
    prefix = str(spec.get("valuePrefix") or "")
    suffix = str(spec.get("valueSuffix") or "")
    return prefix, suffix


def decimals_for(spec: dict[str, Any]) -> int | None:
    value = spec.get("valueDecimals")
    if value is None:
        return None
    require(is_number(value) and int(value) == value and 0 <= int(value) <= 6, "valueDecimals must be an integer from 0 to 6")
    return int(value)


def text_lines(
    lines: Sequence[str],
    x: float,
    y: float,
    cls: str,
    anchor: str = "middle",
    line_height: float = 16.0,
) -> list[str]:
    out: list[str] = []
    for i, line in enumerate(lines):
        out.append(f'<text x="{x:.1f}" y="{y + i * line_height:.1f}" text-anchor="{anchor}" class="{cls}">{esc(line)}</text>')
    return out


def line_d(xs: Sequence[float], ys: Sequence[float]) -> str:
    return "M " + " L ".join(f"{x:.2f} {y:.2f}" for x, y in zip(xs, ys))


def rounded_bar_vertical(x: float, y_base: float, y_value: float, w: float, r: float = 4.0) -> str:
    """Bar from baseline to value, rounded at the value end only."""
    top, bottom = (y_value, y_base) if y_value <= y_base else (y_base, y_value)
    h = bottom - top
    if h <= 0.01:
        return ""
    r = max(0.0, min(r, w / 2, h))
    if y_value <= y_base:  # positive: round the top
        return (
            f"M {x:.2f} {bottom:.2f} L {x:.2f} {top + r:.2f} Q {x:.2f} {top:.2f} {x + r:.2f} {top:.2f} "
            f"L {x + w - r:.2f} {top:.2f} Q {x + w:.2f} {top:.2f} {x + w:.2f} {top + r:.2f} L {x + w:.2f} {bottom:.2f} Z"
        )
    return (
        f"M {x:.2f} {top:.2f} L {x:.2f} {bottom - r:.2f} Q {x:.2f} {bottom:.2f} {x + r:.2f} {bottom:.2f} "
        f"L {x + w - r:.2f} {bottom:.2f} Q {x + w:.2f} {bottom:.2f} {x + w:.2f} {bottom - r:.2f} L {x + w:.2f} {top:.2f} Z"
    )


def rounded_bar_horizontal(x_base: float, x_value: float, y: float, h: float, r: float = 4.0) -> str:
    """Bar from baseline to value, rounded at the value end only."""
    left, right = (x_value, x_base) if x_value <= x_base else (x_base, x_value)
    w = right - left
    if w <= 0.01:
        return ""
    r = max(0.0, min(r, h / 2, w))
    if x_value >= x_base:  # positive: round the right end
        return (
            f"M {left:.2f} {y:.2f} L {right - r:.2f} {y:.2f} Q {right:.2f} {y:.2f} {right:.2f} {y + r:.2f} "
            f"L {right:.2f} {y + h - r:.2f} Q {right:.2f} {y + h:.2f} {right - r:.2f} {y + h:.2f} L {left:.2f} {y + h:.2f} Z"
        )
    return (
        f"M {right:.2f} {y:.2f} L {left + r:.2f} {y:.2f} Q {left:.2f} {y:.2f} {left:.2f} {y + r:.2f} "
        f"L {left:.2f} {y + h - r:.2f} Q {left:.2f} {y + h:.2f} {left + r:.2f} {y + h:.2f} L {right:.2f} {y + h:.2f} Z"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Validation helpers
# ─────────────────────────────────────────────────────────────────────────────

def validate_common(spec: dict[str, Any]) -> str:
    require(isinstance(spec, dict), "spec must be a JSON object")
    kind = spec.get("type")
    require(kind in {"bar", "line", "dot", "donut"}, "type must be one of: bar, line, dot, donut")
    title = spec.get("title")
    require(isinstance(title, str) and title.strip(), "title is required and must be a non-empty string")
    desc = spec.get("desc")
    require(desc is None or isinstance(desc, str), "desc must be a string when present")
    return str(kind)


def validate_series_list(spec: dict[str, Any], allow_null: bool = False, max_categories: int = 20) -> tuple[list[str], list[dict[str, Any]]]:
    categories = spec.get("categories")
    require(isinstance(categories, list) and len(categories) >= 1, "categories must be a non-empty list")
    require(len(categories) <= max_categories, f"categories: keep it to {max_categories} or fewer for a readable chart (group small ones as 'Other' or aggregate the period)")
    clean_cats = [str(c) for c in categories]
    series = spec.get("series")
    require(isinstance(series, list) and 1 <= len(series) <= MAX_SERIES, f"series must be a list of 1 to {MAX_SERIES} items")
    clean: list[dict[str, Any]] = []
    for s_idx, s in enumerate(series):
        require(isinstance(s, dict), f"series[{s_idx}] must be an object")
        name = s.get("name")
        require(name is None or isinstance(name, str), f"series[{s_idx}].name must be a string")
        values = s.get("values")
        require(isinstance(values, list) and len(values) == len(clean_cats), f"series[{s_idx}].values must have {len(clean_cats)} entries to match categories")
        clean_vals: list[float | None] = []
        for v_idx, v in enumerate(values):
            if v is None:
                require(allow_null, f"series[{s_idx}].values[{v_idx}] cannot be null for this chart type")
                clean_vals.append(None)
            else:
                require(is_number(v), f"series[{s_idx}].values[{v_idx}] must be a number")
                clean_vals.append(float(v))
        clean.append({"name": str(name) if name else f"Series {s_idx + 1}", "values": clean_vals})
    return clean_cats, clean


# ─────────────────────────────────────────────────────────────────────────────
# Bar chart
# ─────────────────────────────────────────────────────────────────────────────

def chart_bar(spec: dict[str, Any]) -> str:
    categories, series = validate_series_list(spec)
    stacked = bool(spec.get("stacked"))
    horizontal = bool(spec.get("horizontal"))
    k = len(series)
    n = len(categories)
    prefix, suffix = prefix_suffix(spec)
    decimals = decimals_for(spec)
    show_values_spec = spec.get("showValues")
    if show_values_spec is None:
        show_values = (k == 1) or stacked
    else:
        require(isinstance(show_values_spec, bool), "showValues must be true or false")
        show_values = show_values_spec
    if stacked and k == 1:
        stacked = False
    if k > 1 and not stacked and not show_values:
        pass
    if horizontal and n > 16:
        raise SpecError("horizontal bar charts: keep categories to 16 or fewer")

    W = 720
    legend_entries = series_legend_entries(series)

    # Values domain
    if stacked:
        pos_totals = [sum(max(0.0, float(s["values"][i])) for s in series) for i in range(n)]
        neg_totals = [sum(min(0.0, float(s["values"][i])) for s in series) for i in range(n)]
        data_min = min(neg_totals + [0.0])
        data_max = max(pos_totals + [0.0])
    else:
        flat = [float(v) for s in series for v in s["values"]]
        data_min = min(flat + [0.0])
        data_max = max(flat + [0.0])
    if data_max == data_min:
        data_max = data_min + 1
    lo, hi, ticks = nice_ticks(data_min, data_max, target=5)

    autoc_desc = (
        f"{'Horizontal ' if horizontal else ''}{'stacked ' if stacked else ''}bar chart: {spec['title']}. "
        f"{n} categories ({categories[0]} to {categories[-1]}). "
        + ("Series: " + ", ".join(f"{s['name']} ({min(v for v in s['values'] if v is not None):g} to {max(v for v in s['values'] if v is not None):g})" for s in series) + ". " if k > 1 else
           f"Values range from {min(series[0]['values']):g} to {max(series[0]['values']):g}. ")
        + "Exact values are labelled on the chart or listed in the surrounding text."
    )
    full_spec = dict(spec, desc=spec.get("desc") or autoc_desc)

    out: list[str] = []
    chart_class = "rr-chart--wide"

    if not horizontal:
        margin_l, margin_r, margin_t, margin_b = 58.0, 18.0, 12.0, 10.0
        leg_lines, leg_h = legend_layout(legend_entries, W, margin_l, margin_t, W - margin_l - margin_r)
        top = margin_t + leg_h + (8 if leg_h else 6)
        plot_h = 286.0
        band = (W - margin_l - margin_r) / n
        # X label wrap
        max_chars = max(3, int(band / (13 * 0.545)))
        wrapped = [wrap_label(c, max_chars, 2) for c in categories]
        max_lines = max(len(w) for w in wrapped)
        bottom_label_h = max_lines * 16.0 + 18.0
        H = int(math.ceil(top + plot_h + bottom_label_h + margin_b))

        def y_of(v: float) -> float:
            return top + (hi - v) / (hi - lo) * plot_h

        uid, _, out = svg_open(full_spec, "bar", W, H, chart_class)
        out.extend(leg_lines)
        # grid + y ticks
        for t in ticks:
            y = y_of(t)
            cls = "rr-baseline" if abs(t) < 1e-9 and lo < 0 < hi else "rr-grid"
            out.append(f'<line x1="{margin_l:.1f}" y1="{y:.2f}" x2="{W - margin_r:.1f}" y2="{y:.2f}" class="{cls}"/>')
            out.append(f'<text x="{margin_l - 9:.1f}" y="{y + 4.2:.2f}" text-anchor="end" class="rr-ax">{esc(fmt(t, prefix, suffix))}</text>')
        y_zero = y_of(0.0)

        if stacked:
            group_w = min(band * 0.58, 78.0)
            for i in range(n):
                cx = margin_l + band * (i + 0.5)
                x = cx - group_w / 2
                pos_base = y_zero
                neg_base = y_zero
                for s_idx, s in enumerate(series):
                    v = float(s["values"][i])
                    if v == 0:
                        continue
                    if v > 0:
                        y_top = pos_base - (v / (hi - lo)) * plot_h
                        h = pos_base - y_top
                        if h > 0.05:
                            out.append(f'<rect x="{x:.2f}" y="{y_top:.2f}" width="{group_w:.2f}" height="{h:.2f}" rx="1.5" class="rr-bar rr-c{s_idx + 1}"/>')
                        pos_base = y_top
                    else:
                        y_bot = neg_base + (-v / (hi - lo)) * plot_h
                        h = y_bot - neg_base
                        if h > 0.05:
                            out.append(f'<rect x="{x:.2f}" y="{neg_base:.2f}" width="{group_w:.2f}" height="{h:.2f}" rx="1.5" class="rr-bar rr-c{s_idx + 1}"/>')
                        neg_base = y_bot
                if show_values:
                    total_pos = sum(max(0.0, float(s["values"][i])) for s in series)
                    total_neg = sum(min(0.0, float(s["values"][i])) for s in series)
                    if total_pos > 0:
                        out.append(f'<text x="{cx:.2f}" y="{pos_base - 7:.2f}" text-anchor="middle" class="rr-val">{esc(fmt(total_pos, prefix, suffix, decimals))}</text>')
                    if total_neg < 0:
                        out.append(f'<text x="{cx:.2f}" y="{neg_base + 15:.2f}" text-anchor="middle" class="rr-val">{esc(fmt(total_neg, prefix, suffix, decimals))}</text>')
        elif k == 1:
            group_w = min(band * 0.6, 82.0)
            s = series[0]
            for i in range(n):
                cx = margin_l + band * (i + 0.5)
                x = cx - group_w / 2
                v = float(s["values"][i])
                d = rounded_bar_vertical(x, y_zero, y_of(v), group_w)
                if d:
                    out.append(f'<path d="{d}" class="rr-bar rr-c1"/>')
                if show_values:
                    if v >= 0:
                        out.append(f'<text x="{cx:.2f}" y="{y_of(v) - 7:.2f}" text-anchor="middle" class="rr-val">{esc(fmt(v, prefix, suffix, decimals))}</text>')
                    else:
                        out.append(f'<text x="{cx:.2f}" y="{y_of(v) + 16:.2f}" text-anchor="middle" class="rr-val">{esc(fmt(v, prefix, suffix, decimals))}</text>')
        else:
            gap = 3.0
            group_w = min(band * 0.78, band - 12.0)
            bar_w = max(3.0, (group_w - gap * (k - 1)) / k)
            group_w = bar_w * k + gap * (k - 1)
            for i in range(n):
                cx = margin_l + band * (i + 0.5)
                x0 = cx - group_w / 2
                for s_idx, s in enumerate(series):
                    v = float(s["values"][i])
                    x = x0 + s_idx * (bar_w + gap)
                    d = rounded_bar_vertical(x, y_zero, y_of(v), bar_w, r=min(4.0, bar_w / 2))
                    if d:
                        out.append(f'<path d="{d}" class="rr-bar rr-c{s_idx + 1}"/>')
                    if show_values and k <= 3 and bar_w >= 20:
                        if v >= 0:
                            out.append(f'<text x="{x + bar_w / 2:.2f}" y="{y_of(v) - 6:.2f}" text-anchor="middle" class="rr-val">{esc(fmt(v, prefix, suffix, decimals))}</text>')
                        else:
                            out.append(f'<text x="{x + bar_w / 2:.2f}" y="{y_of(v) + 15:.2f}" text-anchor="middle" class="rr-val">{esc(fmt(v, prefix, suffix, decimals))}</text>')

        # x labels
        base_y = top + plot_h + 22.0
        for i, lines in enumerate(wrapped):
            cx = margin_l + band * (i + 0.5)
            out.extend(text_lines(lines, cx, base_y, "rr-ax"))

    else:
        # Horizontal bars
        margin_r, margin_t = 64.0, 12.0
        row_h = 36.0
        max_label_chars = 24
        wrapped_all = [wrap_label(c, max_label_chars, 2) for c in categories]
        max_label_px = max(est_width(line, 13) for lines in wrapped_all for line in lines)
        margin_l = max(84.0, min(208.0, max_label_px + 18.0))
        leg_lines, leg_h = legend_layout(legend_entries, W, margin_l, margin_t, W - margin_l - margin_r)
        top = margin_t + leg_h + (8 if leg_h else 6)
        bottom_h = 34.0
        plot_w = W - margin_l - margin_r
        H = int(math.ceil(top + n * row_h + bottom_h))

        def x_of(v: float) -> float:
            return margin_l + (v - lo) / (hi - lo) * plot_w

        uid, _, out = svg_open(full_spec, "bar", W, H, chart_class)
        out.extend(leg_lines)
        x_zero = x_of(0.0)
        # vertical grid + bottom ticks
        tick_y = top + n * row_h + 20.0
        for t in ticks:
            x = x_of(t)
            cls = "rr-baseline" if abs(t) < 1e-9 and lo < 0 < hi else "rr-grid"
            out.append(f'<line x1="{x:.2f}" y1="{top:.1f}" x2="{x:.2f}" y2="{top + n * row_h:.1f}" class="{cls}"/>')
            anchor = "middle"
            if abs(x - x_of(ticks[0])) < 1:
                anchor = "start"
            if abs(x - x_of(ticks[-1])) < 1:
                anchor = "end"
            out.append(f'<text x="{x:.2f}" y="{tick_y:.1f}" text-anchor="{anchor}" class="rr-ax">{esc(fmt(t, prefix, suffix))}</text>')

        if stacked:
            bar_h = min(20.0, row_h * 0.56)
            for i in range(n):
                cy = top + row_h * (i + 0.5)
                y = cy - bar_h / 2
                x_pos = x_zero
                x_neg = x_zero
                for s_idx, s in enumerate(series):
                    v = float(s["values"][i])
                    if v == 0:
                        continue
                    w = abs(v) / (hi - lo) * plot_w
                    if v > 0:
                        out.append(f'<rect x="{x_pos:.2f}" y="{y:.2f}" width="{w:.2f}" height="{bar_h:.2f}" rx="1.5" class="rr-bar rr-c{s_idx + 1}"/>')
                        x_pos += w
                    else:
                        x_neg -= w
                        out.append(f'<rect x="{x_neg:.2f}" y="{y:.2f}" width="{w:.2f}" height="{bar_h:.2f}" rx="1.5" class="rr-bar rr-c{s_idx + 1}"/>')
                if show_values:
                    total_pos = sum(max(0.0, float(s["values"][i])) for s in series)
                    total_neg = sum(min(0.0, float(s["values"][i])) for s in series)
                    tx = x_pos + 8 if total_pos > 0 else x_zero + 8
                    anchor = "start"
                    if tx > W - 8:
                        tx = x_pos - 8
                        anchor = "end"
                    out.append(f'<text x="{tx:.2f}" y="{cy + 4.2:.2f}" text-anchor="{anchor}" class="rr-val">{esc(fmt(total_pos, prefix, suffix, decimals))}</text>')
                    if total_neg < 0:
                        out.append(f'<text x="{x_neg - 8:.2f}" y="{cy + 4.2:.2f}" text-anchor="end" class="rr-val">{esc(fmt(total_neg, prefix, suffix, decimals))}</text>')
        elif k == 1:
            bar_h = min(19.0, row_h * 0.56)
            s = series[0]
            for i in range(n):
                cy = top + row_h * (i + 0.5)
                v = float(s["values"][i])
                d = rounded_bar_horizontal(x_zero, x_of(v), cy - bar_h / 2, bar_h)
                if d:
                    out.append(f'<path d="{d}" class="rr-bar rr-c1"/>')
                if show_values:
                    xv = x_of(v)
                    if v >= 0:
                        near_edge = xv > W - margin_r + 6
                        tx, anchor = (xv - 8, "end") if near_edge else (xv + 8, "start")
                    else:
                        tx, anchor = (xv - 8, "end")
                    out.append(f'<text x="{tx:.2f}" y="{cy + 4.2:.2f}" text-anchor="{anchor}" class="rr-val">{esc(fmt(v, prefix, suffix, decimals))}</text>')
        else:
            gap = 2.0
            bar_h = max(3.0, min(11.0, (row_h * 0.62 - gap * (k - 1)) / k))
            total_bars_h = bar_h * k + gap * (k - 1)
            for i in range(n):
                cy = top + row_h * (i + 0.5)
                y0 = cy - total_bars_h / 2
                for s_idx, s in enumerate(series):
                    v = float(s["values"][i])
                    y = y0 + s_idx * (bar_h + gap)
                    d = rounded_bar_horizontal(x_zero, x_of(v), y, bar_h, r=min(3.5, bar_h / 2))
                    if d:
                        out.append(f'<path d="{d}" class="rr-bar rr-c{s_idx + 1}"/>')
                    if show_values and k <= 3 and bar_h >= 8:
                        xv = x_of(v)
                        if v >= 0:
                            near_edge = xv > W - margin_r + 6
                            tx, anchor = (xv - 8, "end") if near_edge else (xv + 8, "start")
                        else:
                            tx, anchor = (xv - 8, "end")
                        out.append(f'<text x="{tx:.2f}" y="{y + bar_h / 2 + 4:.2f}" text-anchor="{anchor}" class="rr-val">{esc(fmt(v, prefix, suffix, decimals))}</text>')

        # row labels
        for i, lines in enumerate(wrapped_all):
            cy = top + row_h * (i + 0.5)
            first_y = cy + 4.2 - (len(lines) - 1) * 7.0
            out.extend(text_lines(lines, margin_l - 10.0, first_y, "rr-ax", anchor="end", line_height=14.0))

    out.append("</svg>")
    return "\n".join(out)


# ─────────────────────────────────────────────────────────────────────────────
# Line chart
# ─────────────────────────────────────────────────────────────────────────────

def chart_line(spec: dict[str, Any]) -> str:
    categories, series = validate_series_list(spec, allow_null=True, max_categories=60)
    k = len(series)
    n = len(categories)
    prefix, suffix = prefix_suffix(spec)
    decimals = decimals_for(spec)
    flat = [float(v) for s in series for v in s["values"] if v is not None]
    require(len(flat) > 0, "line chart needs at least one numeric value")
    data_min, data_max = min(flat), max(flat)

    y_min_spec, y_max_spec = spec.get("yMin"), spec.get("yMax")
    if y_min_spec is not None:
        require(is_number(y_min_spec), "yMin must be a number")
    if y_max_spec is not None:
        require(is_number(y_max_spec), "yMax must be a number")
    if y_min_spec is not None:
        lo_in = float(y_min_spec)
    else:
        lo_in = 0.0 if (data_min >= 0 and data_max > 0 and (data_max - data_min) <= 0.4 * data_max) else data_min
    hi_in = float(y_max_spec) if y_max_spec is not None else data_max
    require(hi_in > lo_in, "line chart y range is empty (check yMin/yMax)")
    lo, hi, ticks = nice_ticks(lo_in, hi_in, target=5)
    # Auto bounds expand to contain every point; explicit yMin/yMax must already contain them.
    expand_lo = (y_min_spec is None and lo > data_min) or (y_min_spec is None and lo_in > data_min)
    expand_hi = y_max_spec is None and hi < data_max
    if expand_lo or expand_hi:
        lo, hi, ticks = nice_ticks(min(lo, data_min) if y_min_spec is None else lo, max(hi, data_max) if y_max_spec is None else hi, target=6)
    require(lo <= data_min + 1e-9 and hi >= data_max - 1e-9, "yMin/yMax exclude some data values; widen the range or omit them")

    autoc_desc = (
        f"Line chart: {spec['title']}. {k} series across {n} points ({categories[0]} to {categories[-1]}). "
        + "Series: " + ", ".join(f"{s['name']} (from {next((v for v in s['values'] if v is not None), 0):g} to {next((v for v in reversed(s['values']) if v is not None), 0):g})" for s in series) + ". "
        + "Exact values appear at the end of each line and in the surrounding text."
    )
    full_spec = dict(spec, desc=spec.get("desc") or autoc_desc)

    W = 720
    margin_l, margin_r, margin_t = 56.0, 70.0, 12.0
    legend_entries = series_legend_entries(series)
    leg_lines, leg_h = legend_layout(legend_entries, W, margin_l, margin_t, W - margin_l - margin_r)
    top = margin_t + leg_h + (14 if leg_h else 14)
    plot_w = W - margin_l - margin_r
    plot_h = 280.0
    bottom_h = 36.0
    H = int(math.ceil(top + plot_h + bottom_h))

    def y_of(v: float) -> float:
        return top + (hi - v) / (hi - lo) * plot_h

    def x_of(i: int) -> float:
        if n == 1:
            return margin_l + plot_w / 2
        return margin_l + i * (plot_w / (n - 1))

    uid, _, out = svg_open(full_spec, "line", W, H, "rr-chart--wide")
    out.extend(leg_lines)
    for t in ticks:
        y = y_of(t)
        cls = "rr-baseline" if abs(t) < 1e-9 and lo < 0 < hi else "rr-grid"
        out.append(f'<line x1="{margin_l:.1f}" y1="{y:.2f}" x2="{W - margin_r:.1f}" y2="{y:.2f}" class="{cls}"/>')
        out.append(f'<text x="{margin_l - 9:.1f}" y="{y + 4.2:.2f}" text-anchor="end" class="rr-ax">{esc(fmt(t, prefix, suffix))}</text>')

    # X labels: skip some when crowded
    step = max(1, math.ceil(n / 8))
    indices = list(range(0, n, step))
    if indices[-1] != n - 1:
        if n - 1 - indices[-1] < step / 2 and len(indices) > 1:
            indices[-1] = n - 1
        else:
            indices.append(n - 1)
    label_y = top + plot_h + 24.0
    for i in indices:
        anchor = "middle"
        if i == 0:
            anchor = "start"
        elif i == n - 1:
            anchor = "end"
        out.append(f'<text x="{x_of(i):.2f}" y="{label_y:.1f}" text-anchor="{anchor}" class="rr-ax">{esc(categories[i])}</text>')

    # Lines + markers
    last_points: list[tuple[float, float, int, float]] = []
    for s_idx, s in enumerate(series):
        cls = s_idx + 1
        run_x: list[float] = []
        run_y: list[float] = []
        last_x = last_y = None
        last_val: float | None = None
        for i, v in enumerate(s["values"]):
            if v is None:
                if len(run_x) > 1:
                    out.append(f'<path d="{line_d(run_x, run_y)}" class="rr-line rr-s{cls}"/>')
                run_x, run_y = [], []
                continue
            v = float(v)
            x, y = x_of(i), y_of(v)
            run_x.append(x)
            run_y.append(y)
            last_x, last_y, last_val = x, y, v
        if len(run_x) > 1:
            out.append(f'<path d="{line_d(run_x, run_y)}" class="rr-line rr-s{cls}"/>')
        for i, v in enumerate(s["values"]):
            if v is None:
                continue
            r = 4.2 if n <= 12 else 3.2
            out.append(f'<circle cx="{x_of(i):.2f}" cy="{y_of(float(v)):.2f}" r="{r}" class="rr-point rr-c{cls}"/>')
        if last_x is not None and last_val is not None:
            last_points.append((last_x, last_y if last_y is not None else 0.0, cls, last_val))

    # End value labels, nudged apart so they do not collide
    placed: list[float] = []
    for lx, ly, cls, val in sorted(last_points, key=lambda p: p[1]):
        ty = ly + 4.2
        for prev in placed:
            if abs(ty - prev) < 14:
                ty = prev + 14
        placed.append(ty)
        anchor = "start"
        tx = lx + 9
        if tx > W - 60:
            anchor = "end"
            tx = lx - 9
        out.append(f'<text x="{tx:.2f}" y="{ty:.2f}" text-anchor="{anchor}" class="rr-val rr-k{cls}">{esc(fmt(val, prefix, suffix, decimals))}</text>')

    out.append("</svg>")
    return "\n".join(out)


# ─────────────────────────────────────────────────────────────────────────────
# Dot / range plot
# ─────────────────────────────────────────────────────────────────────────────

def chart_dot(spec: dict[str, Any]) -> str:
    items = spec.get("items")
    require(isinstance(items, list) and 1 <= len(items) <= 16, "items must be a list of 1 to 16 rows")
    prefix, suffix = prefix_suffix(spec)
    decimals = decimals_for(spec)
    clean: list[dict[str, Any]] = []
    groups: list[str] = []
    for i, item in enumerate(items):
        require(isinstance(item, dict), f"items[{i}] must be an object")
        label = item.get("label")
        require(isinstance(label, str) and label.strip(), f"items[{i}].label is required")
        value = item.get("value")
        low, high = item.get("low"), item.get("high")
        require(value is not None or (low is not None and high is not None), f"items[{i}] needs value, or low and high")
        if low is not None:
            require(is_number(low), f"items[{i}].low must be a number")
        if high is not None:
            require(is_number(high), f"items[{i}].high must be a number")
        if value is not None:
            require(is_number(value), f"items[{i}].value must be a number")
        if low is not None and high is not None:
            lowf, highf = float(low), float(high)
            if lowf > highf:
                lowf, highf = highf, lowf
            if value is None:
                value = (lowf + highf) / 2
        else:
            lowf = highf = None
        group = item.get("group")
        group_name = str(group) if group is not None else ""
        if group_name and group_name not in groups:
            groups.append(group_name)
        clean.append({"label": label.strip(), "value": float(value), "low": lowf, "high": highf, "group": group_name})
    require(len(groups) <= MAX_SERIES, f"group: use {MAX_SERIES} or fewer distinct groups")

    all_vals = [c["value"] for c in clean]
    for c in clean:
        if c["low"] is not None and c["high"] is not None:
            all_vals.extend([c["low"], c["high"]])
    data_min, data_max = min(all_vals), max(all_vals)
    axis_min_spec, axis_max_spec = spec.get("axisMin"), spec.get("axisMax")
    if axis_min_spec is not None:
        require(is_number(axis_min_spec), "axisMin must be a number")
    if axis_max_spec is not None:
        require(is_number(axis_max_spec), "axisMax must be a number")
    lo_in = float(axis_min_spec) if axis_min_spec is not None else (0.0 if data_min >= 0 else data_min)
    hi_in = float(axis_max_spec) if axis_max_spec is not None else data_max
    require(hi_in > lo_in, "dot chart axis range is empty (check axisMin/axisMax)")
    lo, hi, ticks = nice_ticks(lo_in, hi_in, target=5)
    if data_min < lo or data_max > hi:
        lo, hi, ticks = nice_ticks(min(lo, data_min), max(hi, data_max), target=6)
    require(lo <= data_min and hi >= data_max, "data does not fit the axis; widen axisMin/axisMax")

    groups_used = len(groups) > 1
    legend_entries = [(i + 1, g) for i, g in enumerate(groups)] if groups_used else []

    autoc_desc = (
        f"Dot plot: {spec['title']}. {len(clean)} rows. "
        + ("Each dot marks a value; the thick line shows the reported low-to-high range where present. " if any(c["low"] is not None for c in clean) else "")
        + f"Axis runs from {fmt(lo, prefix, suffix)} to {fmt(hi, prefix, suffix)}. "
        + ("Groups: " + ", ".join(groups) + ". " if legend_entries else "")
        + "Values: " + "; ".join(
            f"{c['label']} {fmt(c['value'], prefix, suffix, decimals)}" + (f" (range {fmt(c['low'], prefix, suffix, decimals)}–{fmt(c['high'], prefix, suffix, decimals)})" if c["low"] is not None else "")
            for c in clean
        ) + "."
    )
    full_spec = dict(spec, desc=spec.get("desc") or autoc_desc)

    W = 720
    margin_t = 12.0
    row_h = 40.0
    bottom_h = 34.0
    wrapped_all = [wrap_label(c["label"], 24, 2) for c in clean]
    max_label_px = max(est_width(line, _TEXT_MAIN) for lines in wrapped_all for line in lines)
    margin_l = max(84.0, min(216.0, max_label_px + 20.0))
    margin_r = 58.0
    leg_lines, leg_h = legend_layout(legend_entries, W, margin_l, margin_t, W - margin_l - margin_r)
    top = margin_t + leg_h + (10 if leg_h else 8)
    plot_w = W - margin_l - margin_r
    H = int(math.ceil(top + len(clean) * row_h + bottom_h))

    def x_of(v: float) -> float:
        return margin_l + (v - lo) / (hi - lo) * plot_w

    uid, _, out = svg_open(full_spec, "dot", W, H, "rr-chart--wide rr-chart--dot")
    out.extend(leg_lines)
    tick_y = top + len(clean) * row_h + 20.0
    for t in ticks:
        x = x_of(t)
        out.append(f'<line x1="{x:.2f}" y1="{top:.1f}" x2="{x:.2f}" y2="{top + len(clean) * row_h:.1f}" class="rr-grid"/>')
        anchor = "middle"
        if abs(x - x_of(ticks[0])) < 1:
            anchor = "start"
        if abs(x - x_of(ticks[-1])) < 1:
            anchor = "end"
        out.append(f'<text x="{x:.2f}" y="{tick_y:.1f}" text-anchor="{anchor}" class="rr-ax">{esc(fmt(t, prefix, suffix))}</text>')

    for i, c in enumerate(clean):
        cy = top + row_h * (i + 0.5)
        color = (groups.index(c["group"]) + 1) if groups_used else 1
        if c["low"] is not None and c["high"] is not None and c["high"] > c["low"]:
            x1, x2 = x_of(c["low"]), x_of(c["high"])
            out.append(f'<line x1="{x1:.2f}" y1="{cy:.2f}" x2="{x2:.2f}" y2="{cy:.2f}" class="rr-range rr-s{color}"/>')
        xv = x_of(c["value"])
        out.append(f'<circle cx="{xv:.2f}" cy="{cy:.2f}" r="6.4" class="rr-point rr-c{color}"/>')
        # Value label: right of the dot (or the range end), or left if it would hit the edge.
        label = fmt(c["value"], prefix, suffix, decimals)
        label_px = est_width(label, _TEXT_VAL, mono=True) + 6
        has_range = c["low"] is not None and c["high"] is not None and c["high"] > c["low"]
        right_x = x_of(c["high"]) if has_range else xv
        left_x = x_of(c["low"]) if has_range else xv
        tx, anchor = right_x + 12.0, "start"
        if tx + label_px > W - 4:
            tx, anchor = left_x - 12.0, "end"
        out.append(f'<text x="{tx:.2f}" y="{cy + 4.2:.2f}" text-anchor="{anchor}" class="rr-val">{esc(label)}</text>')
        # row label
        lines = wrapped_all[i]
        first_y = cy + 4.6 - (len(lines) - 1) * 7.5
        out.extend(text_lines(lines, margin_l - 12.0, first_y, "rr-ax", anchor="end", line_height=15.0))

    out.append("</svg>")
    return "\n".join(out)


# ─────────────────────────────────────────────────────────────────────────────
# Donut chart
# ─────────────────────────────────────────────────────────────────────────────

def chart_donut(spec: dict[str, Any]) -> str:
    items = spec.get("items")
    require(isinstance(items, list) and 1 <= len(items) <= MAX_SERIES, f"items must be a list of 1 to {MAX_SERIES} slices")
    clean: list[dict[str, Any]] = []
    for i, item in enumerate(items):
        require(isinstance(item, dict), f"items[{i}] must be an object")
        label = item.get("label")
        require(isinstance(label, str) and label.strip(), f"items[{i}].label is required")
        value = item.get("value")
        require(is_number(value) and float(value) >= 0, f"items[{i}].value must be a number of 0 or more")
        clean.append({"label": label.strip(), "value": float(value)})
    total = sum(c["value"] for c in clean)
    require(total > 0, "donut items must add up to more than 0")

    autoc_desc = (
        f"Donut chart: {spec['title']}. "
        + "; ".join(f"{c['label']} {c['value'] / total * 100:.1f}%" for c in clean) + ". "
        + "Values cannot be read precisely from arc length alone; the shares are written in the legend."
    )
    full_spec = dict(spec, desc=spec.get("desc") or autoc_desc)

    W = 420
    cx, cy, r = 210.0, 136.0, 84.0
    sw = 34.0
    legend_top = 262.0
    row_h = 26.0
    H = int(math.ceil(legend_top + len(clean) * row_h + 10.0))
    uid, _, out = svg_open(full_spec, "donut", W, H, "")

    # arcs via stroke-dasharray on circles
    C = 2 * math.pi * r
    gap = C * (1.0 / 360.0) if len(clean) > 1 else 0.0
    offset = 0.0
    for i, c in enumerate(clean):
        share = c["value"] / total
        arc = share * C
        dash = max(arc - gap, 0.6)
        if len(clean) == 1:
            out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" class="rr-donut-seg rr-s{i + 1}"/>')
        else:
            out.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" class="rr-donut-seg rr-s{i + 1}" '
                f'stroke-dasharray="{dash:.2f} {C - dash:.2f}" stroke-dashoffset="{-offset:.2f}" '
                f'transform="rotate(-90 {cx:.1f} {cy:.1f})"/>'
            )
        offset += arc

    center_value = spec.get("centerValue")
    center_label = spec.get("centerLabel")
    if center_value is not None:
        out.append(f'<text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle" class="rr-donut-num">{esc(center_value)}</text>')
    if center_label is not None:
        out.append(f'<text x="{cx:.1f}" y="{cy + 24:.1f}" text-anchor="middle" class="rr-donut-label">{esc(center_label)}</text>')

    # legend rows: swatch, label, share %
    for i, c in enumerate(clean):
        y = legend_top + i * row_h
        share_pct = c["value"] / total * 100
        if abs(share_pct - round(share_pct)) < 0.05:
            pct_text = f"{round(share_pct)}%"
        else:
            pct_text = f"{share_pct:.1f}%"
        out.append(f'<rect x="{cx - 108:.1f}" y="{y:.1f}" width="12" height="12" rx="3" class="rr-c{i + 1}"/>')
        out.append(f'<text x="{cx - 88:.1f}" y="{y + 10.5:.1f}" class="rr-legend">{esc(wrap_label(c["label"], 26, 1)[0])}</text>')
        out.append(f'<text x="{cx + 108:.1f}" y="{y + 10.5:.1f}" text-anchor="end" class="rr-val">{esc(pct_text)}</text>')

    out.append("</svg>")
    return "\n".join(out)


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

RENDERERS = {"bar": chart_bar, "line": chart_line, "dot": chart_dot, "donut": chart_donut}


def render(spec: dict[str, Any]) -> str:
    kind = validate_common(spec)
    return RENDERERS[kind](spec)


def main(argv: Sequence[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # keep non-ASCII labels intact when piped
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(
        description="Generate an accessible inline SVG chart (bar, line, dot/range, donut) for a research-report HTML file.",
        epilog="Example: python make_chart.py --example bar > chart.json && python make_chart.py --spec chart.json --out chart.svg",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--spec", help="path to the JSON spec, or '-' to read stdin")
    group.add_argument("--example", choices=sorted(EXAMPLES), help="print a starter JSON spec for this chart type")
    group.add_argument("--list", action="store_true", help="list chart types and exit")
    parser.add_argument("--out", help="write the SVG to this file instead of stdout")
    args = parser.parse_args(argv)

    if args.list:
        print("\n".join(f"{k}: {EXAMPLES[k]['title']}" for k in sorted(EXAMPLES)))
        return 0
    if args.example:
        print(json.dumps(EXAMPLES[args.example], indent=2, ensure_ascii=False))
        return 0
    try:
        if args.spec == "-":
            raw = sys.stdin.read()
        else:
            with open(args.spec, "rb") as fh:
                data = fh.read()
            raw = None
            # Windows PowerShell 5.1 redirects with UTF-16; accept that as well as UTF-8.
            for encoding in ("utf-8-sig", "utf-16"):
                try:
                    raw = data.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            if raw is None:
                print(f"error: spec file is not UTF-8 or UTF-16 text: {args.spec}", file=sys.stderr)
                return 2
        spec = json.loads(raw)
        svg = render(spec)
    except SpecError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError:
        print(f"error: spec file not found: {args.spec}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"error: spec is not valid JSON ({exc})", file=sys.stderr)
        return 2

    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(svg + "\n")
        print(f"wrote {args.out} ({len(svg):,} chars)")
    else:
        print(svg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
