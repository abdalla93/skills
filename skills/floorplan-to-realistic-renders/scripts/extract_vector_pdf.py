#!/usr/bin/env python3
"""Vector-PDF fast path for floorplan-to-realistic-renders.

Run this FIRST on any PDF input. Clean vector floor-plan PDFs do not need raster
archaeology: wall lines, dimension-line geometry and printed dimensions are all
in the file. This helper extracts them deterministically, estimates the drawing
scale from printed dimension labels, detects repeated panels on the same sheet,
and writes JSON + one annotated PNG for visual confirmation.

Usage:
  python -X utf8 extract_vector_pdf.py input.pdf --out-dir vector_extract
  python -X utf8 extract_vector_pdf.py input.pdf --page 0 --min-len 10 --zoom 2.0

Outputs (in --out-dir, default ./vector_extract):
  vector_extract.json          machine-readable extraction (panels, axis lines,
                               texts, calibration spans/residuals, grid candidates)
  vector_extract_annotated.png overlay on the upright page: long H/V lines,
                               numeric labels (green=used, orange=conflict,
                               gray=unresolved), repeated-panel boxes + scale

Exit codes: 0 = extraction written (even when no vector content or scale could
not be calibrated -- read `status`/`notes`), 2 = input/argument error.

Requires: pymupdf, Pillow.  Host Python has these; Blender's Python is not used.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

try:
    import pymupdf
    from PIL import Image, ImageDraw, ImageFont
except Exception as exc:  # pragma: no cover
    print("extract_vector_pdf requires pymupdf and Pillow:", exc)
    sys.exit(2)

AXIS_TOL = 0.35          # pt: a segment counts as horizontal/vertical within this
CLUSTER_TOL = 0.6        # pt: collinear coordinate clustering tolerance
GAP_FACTORS = (0.6, 1.2, 2.2, 3.4)   # x font size; candidate merge gaps
INLIER_TOL = 0.006       # 0.6% relative residual accepted for calibration inliers
CONFIDENCE_TOL = 0.06    # <=6% deviation from consensus on a label-gap span = likely conflict
VALUE_RE = re.compile(r"\d{1,3}\.\d{2}")


def _transform_point(page, pt):
    q = pt * page.rotation_matrix
    return (q.x, q.y)


def _display_bbox(page, raw_bbox):
    x0, y0, x1, y1 = raw_bbox
    pts = [_transform_point(page, pymupdf.Point(x0, y0)), _transform_point(page, pymupdf.Point(x1, y0)),
           _transform_point(page, pymupdf.Point(x0, y1)), _transform_point(page, pymupdf.Point(x1, y1))]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def _add_axis_segment(H, V, a, b, gid, min_len=1.5):
    """Classify a display-space segment as horizontal/vertical and append it."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    if length < min_len:
        return False
    if abs(dy) <= AXIS_TOL and abs(dx) > 0:
        H.append({"coord": (a[1] + b[1]) / 2.0, "a": min(a[0], b[0]), "b": max(a[0], b[0]), "gid": gid, "width": None})
        return True
    if abs(dx) <= AXIS_TOL and abs(dy) > 0:
        V.append({"coord": (a[0] + b[0]) / 2.0, "a": min(a[1], b[1]), "b": max(a[1], b[1]), "gid": gid, "width": None})
        return True
    return False


def extract_axis_segments(page):
    """Return (H segments, V segments, stats) in upright display coordinates."""
    H, V = [], []
    stats = {"paths": 0, "line_items": 0, "rect_items": 0, "quad_items": 0,
             "curve_items": 0, "diagonal_items": 0, "axis_segments": 0}
    for gid, drawing in enumerate(page.get_drawings()):
        stats["paths"] += 1
        width = drawing.get("width")
        for item in drawing.get("items", []):
            kind = item[0]
            if kind == "l":
                stats["line_items"] += 1
                a = _transform_point(page, item[1])
                b = _transform_point(page, item[2])
                before = len(H) + len(V)
                if _add_axis_segment(H, V, a, b, gid):
                    stats["axis_segments"] += 1
                    if len(H) + len(V) > before:
                        (H[-1] if abs(a[1] - b[1]) <= AXIS_TOL else V[-1])["width"] = width
                else:
                    stats["diagonal_items"] += 1
            elif kind == "re":
                stats["rect_items"] += 1
                r = item[1]
                corners = [_transform_point(page, pymupdf.Point(r.x0, r.y0)), _transform_point(page, pymupdf.Point(r.x1, r.y0)),
                           _transform_point(page, pymupdf.Point(r.x1, r.y1)), _transform_point(page, pymupdf.Point(r.x0, r.y1))]
                for i in range(4):
                    if _add_axis_segment(H, V, corners[i], corners[(i + 1) % 4], gid):
                        stats["axis_segments"] += 1
                        (H[-1] if i in (0, 2) else V[-1])["width"] = width
            elif kind == "qu":
                stats["quad_items"] += 1
                q = item[1]
                corners = [_transform_point(page, p) for p in (q.ul, q.ur, q.lr, q.ll)]
                for i in range(4):
                    if _add_axis_segment(H, V, corners[i], corners[(i + 1) % 4], gid):
                        stats["axis_segments"] += 1
                        (H[-1] if i in (0, 2) else V[-1])["width"] = width
            elif kind == "c":
                stats["curve_items"] += 1
            else:
                stats["diagonal_items"] += 1
    return H, V, stats


def extract_text(page):
    """Return text spans + numeric label tokens in display coordinates."""
    spans = []
    labels = []
    for block in page.get_text("dict").get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = (span.get("text") or "").strip()
                if not text:
                    continue
                bbox = _display_bbox(page, span["bbox"])
                w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
                entry = {"text": text, "bbox": [round(v, 2) for v in bbox], "font_size": round(span.get("size", 0.0), 2),
                         "orient": "H" if w >= h else "V", "span_index": len(spans), "values": []}
                # Only numeric-looking spans can be dimension labels; this rejects title-block
                # text such as "DATE:0.6.2025" while keeping concatenated printed labels ("1.552.16").
                numeric_span = re.fullmatch(r"[+\-\u00b1]?\d+(?:[.,]\d+)*(?:\s*(?:m|cm|mm|ft|in))?", text, re.I) is not None
                for m in (VALUE_RE.finditer(text) if numeric_span else []):
                    try:
                        value = float(m.group(0))
                    except ValueError:
                        continue
                    if not (0.30 <= value <= 100.0):
                        continue
                    tok = {"value": value, "text": m.group(0), "char_start": m.start(), "char_end": m.end(),
                           "span_index": len(spans), "value_index": len(entry["values"])}
                    entry["values"].append(tok)
                    labels.append({**tok, "raw_text": text, "bbox": entry["bbox"], "font_size": entry["font_size"],
                                   "orient": entry["orient"]})
                spans.append(entry)
    return spans, labels


def cluster_axis(segments):
    """Group segments by their collinear coordinate (cluster tolerance)."""
    clusters = []
    for s in sorted(segments, key=lambda x: x["coord"]):
        if clusters and abs(s["coord"] - clusters[-1]["coord_last"]) <= CLUSTER_TOL:
            c = clusters[-1]
            c["segs"].append(s)
            c["coords"].append(s["coord"])
            c["coord"] = sum(c["coords"]) / len(c["coords"])
            c["coord_last"] = s["coord"]
        else:
            clusters.append({"coord": s["coord"], "coord_last": s["coord"], "coords": [s["coord"]], "segs": [s]})
    for c in clusters:
        c["segs"].sort(key=lambda x: x["a"])
        c["coord"] = round(sum(c["coords"]) / len(c["coords"]), 3)
        del c["coords"], c["coord_last"]
    return clusters


def merge_intervals(segs, gap):
    ivs = sorted((s["a"], s["b"]) for s in segs)
    merged = []
    for a, b in ivs:
        if merged and a - merged[-1][1] <= gap:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def _online_label_centers(labels, axis, coord):
    """Numeric label centers that sit on a given dimension-line coordinate."""
    out = []
    for lb in labels:
        x0, y0, x1, y1 = lb["bbox"]
        if axis == "H" and y0 - 1.0 <= coord <= y1 + 1.0:
            out.append((lb["span_index"], (x0 + x1) / 2.0))
        elif axis == "V" and x0 - 1.0 <= coord <= x1 + 1.0:
            out.append((lb["span_index"], (y0 + y1) / 2.0))
    return out


def candidate_spans_for_label(lb, HC, VC, labels):
    """Candidate dimension-line spans for one numeric label token.

    A label may sit in a break in a line (in-gap) or beside a line (chain dims).
    We sweep several merge gaps, drop over-merged spans that swallow another
    on-line numeric label, and keep all plausible (span, ratio) pairs; consensus
    across labels selects the real scale.
    """
    x0, y0, x1, y1 = lb["bbox"]
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    sz = max(lb["font_size"], 1.0)
    value = lb["value"]
    cands = []
    for axis, clusters, lo, hi, center, b_lo, b_hi in (
            ("H", HC, x0, x1, cx, x0, x1), ("V", VC, y0, y1, cy, y0, y1)):
        for cl in clusters:
            coord = cl["coord"]
            if axis == "H":
                perp = 0.0 if y0 <= coord <= y1 else min(abs(coord - y0), abs(coord - y1))
            else:
                perp = 0.0 if x0 <= coord <= x1 else min(abs(coord - x0), abs(coord - x1))
            if perp > 3.2 * sz:
                continue
            online = _online_label_centers(labels, axis, coord)
            for gk in GAP_FACTORS:
                for a, b in merge_intervals(cl["segs"], gk * sz):
                    length = b - a
                    if length < 0.35 * sz:
                        continue
                    # span along the reading axis must cover/hold the label
                    if not (a - 0.5 * sz <= center <= b + 0.5 * sz):
                        continue
                    ov = max(0.0, min(b, b_hi) - max(a, b_lo))
                    center_in = (a <= center <= b)
                    if perp > 0.0 and not center_in:
                        continue
                    if perp == 0.0 and ov <= 0.0 and not center_in:
                        continue
                    # drop over-merged spans that swallow a different on-line label
                    swallowed = any(si != lb["span_index"] and a - 2.0 <= oc <= b + 2.0 for si, oc in online)
                    if swallowed:
                        continue
                    # does the label sit in a break in this span (high-confidence gap span)?
                    gaps = [(s1["b"], s2["a"]) for s1, s2 in zip(cl["segs"], cl["segs"][1:]) if s2["a"] > s1["b"]]
                    in_gap = any(ga >= a - 1e-6 and gb <= b + 1e-6 and ga <= b_hi + 0.5 * sz and gb >= b_lo - 0.5 * sz
                                 for ga, gb in gaps)
                    cands.append({"axis": axis, "coord": round(coord, 2), "a": round(a, 2), "b": round(b, 2),
                                  "length_pt": round(length, 3), "value_m": value, "ratio_pt_per_m": length / value,
                                  "perp_dist_pt": round(perp, 2), "in_gap": bool(in_gap),
                                  "confidence": "label_in_line_gap" if in_gap else "label_beside_line",
                                  "merge_gap_pt": round(gk * sz, 2)})
    return cands


def calibrate(labels, HC, VC):
    """Consensus-cluster candidate ratios, then least-squares fit on inliers."""
    pseudo = []
    for lb in labels:
        pseudo.append({"key": f"{lb['span_index']}:{lb['value_index']}", "text": lb["text"], "raw_text": lb["raw_text"],
                       "value": lb["value"], "bbox": lb["bbox"], "font_size": lb["font_size"],
                       "span_index": lb["span_index"], "orient": lb["orient"]})
    cands_by = []
    for pl in pseudo:
        cands_by.append(candidate_spans_for_label(pl, HC, VC, labels))

    flat = [(i, c) for i, cs in enumerate(cands_by) for c in cs if 5.0 <= c["ratio_pt_per_m"] <= 500.0]
    if not flat:
        return {"status": "failed", "scale_pt_per_m": None, "method": "no usable numeric label / line candidates",
                "spans_used": [], "excluded": [], "notes": ["No numeric label (e.g. 4.30) could be paired with a nearby dimension line."]}

    def support_for(r):
        labs = set()
        for i, cs in enumerate(cands_by):
            if any(abs(c["ratio_pt_per_m"] - r) / r <= INLIER_TOL for c in cs):
                labs.add(i)
        return labs

    best = None
    for i, c in flat:
        r = c["ratio_pt_per_m"]
        labs = support_for(r)
        # tie-break: tighter median relative deviation among supported labels
        devs = []
        for j in labs:
            devs.append(min(abs(x["ratio_pt_per_m"] - r) / r for x in cands_by[j]))
        score = (len(labs), -sum(devs) / max(len(devs), 1))
        if best is None or score > best[0]:
            best = (score, r)
    r0 = best[1]
    # refine consensus ratio as median of the closest candidates of the supporting labels
    support = support_for(r0)
    near = []
    for j in support:
        near.append(min(cands_by[j], key=lambda x: abs(x["ratio_pt_per_m"] - r0) / r0)["ratio_pt_per_m"])
    if near:
        near_sorted = sorted(near)
        r0 = near_sorted[len(near_sorted) // 2]

    used, excluded = [], []
    for i, pl in enumerate(pseudo):
        cs = cands_by[i]
        if not cs:
            excluded.append({**pl, "reason": "no_candidate_span", "best_ratio_pt_per_m": None, "rel_deviation_pct": None})
            continue
        cs_sorted = sorted(cs, key=lambda x: abs(math.log(x["ratio_pt_per_m"] / r0)))
        best_c = cs_sorted[0]
        rel = (best_c["ratio_pt_per_m"] - r0) / r0
        if abs(rel) <= INLIER_TOL:
            used.append({**pl, "span": best_c})
            continue
        confident = best_c["in_gap"] or best_c["perp_dist_pt"] <= 0.75 * max(pl["font_size"], 1.0)
        if confident and abs(rel) <= CONFIDENCE_TOL:
            reason = "conflict_printed_vs_drawn"
        else:
            reason = "unresolved_no_confident_span"
        excluded.append({**pl, "reason": reason, "best_ratio_pt_per_m": round(best_c["ratio_pt_per_m"], 4),
                         "rel_deviation_pct": round(rel * 100.0, 3), "best_span": best_c})

    if not used:
        return {"status": "failed", "scale_pt_per_m": None, "method": "no inlier spans at consensus scale",
                "spans_used": [], "excluded": excluded, "notes": ["Candidate ratios did not agree on a 0.6% cluster."]}

    # initial LS fit, then one residual-based re-selection (drop spans > INLIER_TOL)
    def ls_fit(rows):
        num = sum(r["span"]["length_pt"] * r["value"] for r in rows)
        den = sum(r["value"] ** 2 for r in rows)
        s = num / den if den else 0.0
        out = []
        for r in rows:
            pred = s * r["value"]
            resid = r["span"]["length_pt"] - pred
            pct = resid / pred * 100.0 if pred else 0.0
            out.append({**r, "residual_pt": round(resid, 4), "residual_pct": round(pct, 4)})
        return s, out

    scale, used_fit = ls_fit(used)
    kept, dropped = [], []
    for r in used_fit:
        if abs(r["residual_pct"]) / 100.0 <= INLIER_TOL:
            kept.append(r)
        else:
            dropped.append(r)
    if dropped and kept:
        scale, kept_fit = ls_fit(kept)
        kept = kept_fit
        for r in dropped:
            c = r["span"]
            rel = (c["ratio_pt_per_m"] - scale) / scale if scale else 0.0
            excluded.append({"key": r["key"], "text": r["text"], "raw_text": r["raw_text"], "value": r["value"],
                             "bbox": r["bbox"], "font_size": r["font_size"], "span_index": r["span_index"],
                             "reason": "conflict_printed_vs_drawn" if abs(rel) <= CONFIDENCE_TOL else "residual_outlier",
                             "best_ratio_pt_per_m": round(c["ratio_pt_per_m"], 4),
                             "rel_deviation_pct": round(rel * 100.0, 3), "best_span": c})
    else:
        kept = used_fit

    resid_pt = [abs(r["residual_pt"]) for r in kept]
    resid_pct = [abs(r["residual_pct"]) for r in kept]
    spans_clean = []
    for r in kept:
        c = r["span"]
        spans_clean.append({
            "label": r["raw_text"], "value_m": r["value"], "length_pt": c["length_pt"],
            "axis": c["axis"], "line_coord_pt": c["coord"], "span_start_pt": c["a"], "span_end_pt": c["b"],
            "confidence": c["confidence"], "ratio_pt_per_m": round(c["ratio_pt_per_m"], 4),
            "residual_pt": r["residual_pt"], "residual_pct": r["residual_pct"],
        })
    excl_clean = []
    for e in excluded:
        item = {"label": e.get("raw_text", e.get("text", "")), "value_m": e.get("value"),
                "reason": e.get("reason"), "bbox": e.get("bbox"),
                "best_ratio_pt_per_m": e.get("best_ratio_pt_per_m"), "rel_deviation_pct": e.get("rel_deviation_pct")}
        excl_clean.append(item)

    status = "ok" if len(spans_clean) >= 5 else ("weak" if len(spans_clean) >= 2 else "failed")
    notes = []
    if status != "ok":
        notes.append("Fewer than 5 printed spans matched dimension lines; inspect annotated PNG and calibrate manually from ticks.")
    conflicts = [e for e in excl_clean if e["reason"] == "conflict_printed_vs_drawn"]
    if conflicts:
        notes.append("Printed-vs-drawn conflicts (label sits in a line gap but its span ratio deviates 0.6-6%): " +
                     ", ".join(f"{c['label']} ({c['value_m']} m, {c['rel_deviation_pct']:+.2f}%)" for c in conflicts) +
                     ". Printed values govern; log as C# conflicts.")
    unresolved = [e for e in excl_clean if e["reason"] != "conflict_printed_vs_drawn"]
    if unresolved:
        notes.append("Unresolved labels (no confident single-dimension line span): " + ", ".join(e["label"] for e in unresolved[:12]) +
                     (" ..." if len(unresolved) > 12 else "") + ". Check the annotated PNG or use manual tick spans.")
    return {
        "status": status,
        "scale_pt_per_m": round(scale, 6),
        "method": "least-squares fit over printed-number/dimension-line spans; consensus cluster (0.6%) then inlier refit (0.6%)",
        "n_spans_used": len(spans_clean), "n_excluded_conflicts": len(conflicts), "n_unresolved": len(unresolved),
        "max_abs_residual_pt": round(max(resid_pt), 4) if resid_pt else None,
        "max_abs_residual_pct": round(max(resid_pct), 4) if resid_pct else None,
        "std_pct": round(_std(resid_pct), 4) if resid_pct else None,
        "spans_used": spans_clean, "excluded": excl_clean, "notes": notes,
    }


def _std(values):
    if not values:
        return 0.0
    m = sum(values) / len(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / len(values))


def detect_panels(H, V, labels, panel_min_seg=12.0, min_votes=8, search_span=80.0):
    """Detect repeated plan panels as a dominant translation between line segments."""
    segs = []
    for o, arr in (("H", H), ("V", V)):
        for s in arr:
            segs.append({"orient": o, "coord": s["coord"], "a": s["a"], "b": s["b"], "length": s["b"] - s["a"]})
    long = [s for s in segs if s["length"] >= panel_min_seg]
    votes = defaultdict(list)
    for i, s1 in enumerate(long):
        for s2 in long[i + 1:]:
            if s1["orient"] != s2["orient"] or abs(s1["length"] - s2["length"]) > 1.5:
                continue
            if s1["orient"] == "H":
                d = (s2["a"] - s1["a"], s2["coord"] - s1["coord"])
            else:
                d = (s2["coord"] - s1["coord"], s2["a"] - s1["a"])
            if abs(d[0]) + abs(d[1]) < search_span:
                continue
            key = (int(round(d[0])), int(round(d[1])))
            votes[key].append((i, s2))
    if not votes:
        return {"repeated_panels_detected": False, "translation_candidates": [], "panels": []}
    # merge neighbouring integer keys (+-2 pt) for robust vote counts
    ranked = sorted(votes.items(), key=lambda kv: -len(kv[1]))[:12]
    candidates = [{"translation_pt": list(k), "matched_segments": len(v), "approx_abs_pt": round(math.hypot(*k), 2)} for k, v in ranked]
    best_key, best_pairs = ranked[0]
    if len(best_pairs) < min_votes:
        return {"repeated_panels_detected": False, "translation_candidates": candidates, "panels": []}
    # collect all matched segments around the dominant offset (+-2 pt)
    dx, dy = best_key
    matched = []
    for i, s1 in enumerate(long):
        for s2 in long:
            if s1 is s2 or s1["orient"] != s2["orient"] or abs(s1["length"] - s2["length"]) > 1.5:
                continue
            if s1["orient"] == "H":
                ddx, ddy = s2["a"] - s1["a"], s2["coord"] - s1["coord"]
            else:
                ddx, ddy = s2["coord"] - s1["coord"], s2["a"] - s1["a"]
            if abs(ddx - dx) <= 2.0 and abs(ddy - dy) <= 2.0:
                matched.append((s1, s2))
    if not matched:
        return {"repeated_panels_detected": False, "translation_candidates": candidates, "panels": []}

    def bbox_of(group):
        x0 = y0 = float("inf")
        x1 = y1 = -float("inf")
        for s in group:
            if s["orient"] == "H":
                xa, xb, ya, yb = s["a"], s["b"], s["coord"], s["coord"]
            else:
                xa, xb, ya, yb = s["coord"], s["coord"], s["a"], s["b"]
            x0, x1 = min(x0, xa), max(x1, xb)
            y0, y1 = min(y0, ya), max(y1, yb)
        return [round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2)]

    b_a = bbox_of([m[0] for m in matched])
    b_b = bbox_of([m[1] for m in matched])

    def labels_in(bbox, pad=12.0):
        x0, y0, x1, y1 = bbox
        out = []
        for lb in labels:
            lx0, ly0, lx1, ly1 = lb["bbox"]
            cx, cy = (lx0 + lx1) / 2.0, (ly0 + ly1) / 2.0
            if x0 - pad <= cx <= x1 + pad and y0 - pad <= cy <= y1 + pad:
                out.append(lb)
        return out

    panels = []
    for tag, bb in (("A", b_a), ("B", b_b)):
        labs = labels_in(bb)
        uniq = sorted({lb["text"] for lb in labs})
        panels.append({"panel": tag, "bbox_display_pt": bb, "matched_segments": len(matched),
                       "numeric_label_tokens": len(labs), "numeric_labels": uniq,
                       "has_dimensions": len(labs) > 0})
    panels.sort(key=lambda p: -p["numeric_label_tokens"])
    if len(panels) == 2:
        panels[0]["suggested"] = "dimensioned (use if user chose this scope)"
        panels[1]["suggested"] = "repeated / undimensioned or fewer labels"
    return {"repeated_panels_detected": True, "dominant_translation_pt": list(best_key),
            "matched_segment_pairs": len(matched), "translation_candidates": candidates, "panels": panels}


def build_grid_summary(H, V, min_total=18.0):
    def summarize(arr):
        out = []
        for cl in cluster_axis(arr):
            total = sum(s["b"] - s["a"] for s in cl["segs"])
            if total >= min_total:
                out.append({"coord_pt": round(cl["coord"], 2), "n_segments": len(cl["segs"]),
                            "total_length_pt": round(total, 2),
                            "extent_pt": [round(min(s["a"] for s in cl["segs"]), 2), round(max(s["b"] for s in cl["segs"]), 2)]})
        return sorted(out, key=lambda x: (-x["total_length_pt"], x["coord_pt"]))
    return {"x_vertical_line_candidates": summarize(V), "y_horizontal_line_candidates": summarize(H),
            "note": "Coordinates are upright display points; convert to world with the calibrated origin/axes."}


def annotate_png(page, out_png, H, V, labels, calibration, panels, stats, min_len=8.0, zoom=2.0):
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    base = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("RGBA")
    W, Hh = base.size
    over = Image.new("RGBA", (W, Hh), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    z = zoom
    # long axis segments (subtle) -- H blue, V red
    for s in H:
        if s["b"] - s["a"] >= min_len:
            d.line([(s["a"] * z, s["coord"] * z), (s["b"] * z, s["coord"] * z)], fill=(30, 105, 215, 95), width=max(1, int(round(z))))
    for s in V:
        if s["b"] - s["a"] >= min_len:
            d.line([(s["coord"] * z, s["a"] * z), (s["coord"] * z, s["b"] * z)], fill=(215, 55, 45, 95), width=max(1, int(round(z))))

    # label verdicts
    used_spans = calibration.get("spans_used", []) or []
    excl = calibration.get("excluded", []) or []
    conflict_vals = {e["value_m"] for e in excl if e.get("reason") == "conflict_printed_vs_drawn"}
    used_vals = {s["value_m"] for s in used_spans}
    for lb in labels:
        x0, y0, x1, y1 = [v * z for v in lb["bbox"]]
        if lb["value"] in used_vals:
            col = (30, 160, 70, 255)
        elif lb["value"] in conflict_vals:
            col = (235, 120, 20, 255)
        else:
            col = (130, 130, 130, 230)
        d.rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], outline=col, width=max(2, int(round(z))))
    for s in used_spans:
        # draw the accepted line span in green
        if s["axis"] == "H":
            d.line([(s["span_start_pt"] * z, s["line_coord_pt"] * z), (s["span_end_pt"] * z, s["line_coord_pt"] * z)],
                   fill=(20, 165, 75, 220), width=max(2, int(round(2 * z))))
        else:
            d.line([(s["line_coord_pt"] * z, s["span_start_pt"] * z), (s["line_coord_pt"] * z, s["span_end_pt"] * z)],
                   fill=(20, 165, 75, 220), width=max(2, int(round(2 * z))))

    # panel boxes
    for p in panels.get("panels", []):
        x0, y0, x1, y1 = [v * z for v in p["bbox_display_pt"]]
        d.rectangle([x0 - 12, y0 - 12, x1 + 12, y1 + 12], outline=(125, 70, 200, 230), width=max(3, int(round(2 * z))))
    # corner label for panels
    try:
        f_title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 30)
        f_txt = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 22)
    except Exception:
        f_title = f_txt = ImageFont.load_default()

    # report box
    lines = ["VECTOR-PDF FAST PATH"]
    if calibration.get("scale_pt_per_m") is not None:
        lines.append(f"Scale: {calibration['scale_pt_per_m']:.5f} pt/m  |  spans used {calibration.get('n_spans_used', 0)}  |  "
                     f"max residual {calibration.get('max_abs_residual_pct')}%  |  std {calibration.get('std_pct')}%  |  status {calibration.get('status')}")
    else:
        lines.append(f"Scale: NOT CALIBRATED ({calibration.get('status')})")
    if panels.get("repeated_panels_detected"):
        dx, dy = panels["dominant_translation_pt"]
        lines.append(f"Panels: repeated panel detected, translation ({dx}, {dy}) pt, {panels['matched_segment_pairs']} matched segments")
        for p in panels["panels"]:
            lines.append(f"  panel {p['panel']}: {p['numeric_label_tokens']} numeric labels  bbox {p['bbox_display_pt']}  -> {p.get('suggested', '')}")
    else:
        lines.append("Panels: no repeated translation cluster above threshold")
    lines.append(f"Vector content: {stats['paths']} paths, {stats['axis_segments']} axis segments, {len(labels)} numeric label tokens")
    lines.append("Overlay: blue=H lines, red=V lines, green=accepted spans/labels, orange=printed-vs-drawn conflict, grey=unresolved; purple=panel boxes")
    if calibration.get("notes"):
        for n in calibration["notes"][:3]:
            lines.append("Note: " + n)
    box_h = 26 + len(lines) * 30
    d.rectangle([16, 16, W - 16, 16 + box_h], fill=(255, 253, 248, 235), outline=(40, 35, 30, 255), width=2)
    yy = 24
    for i, ln in enumerate(lines):
        d.text((30, yy), ln, font=f_title if i == 0 else f_txt, fill=(35, 30, 25, 255))
        yy += 34 if i == 0 else 30

    comp = Image.alpha_composite(base, over).convert("RGB")
    comp.save(out_png, optimize=True)


def main():
    ap = argparse.ArgumentParser(description="Vector-PDF fast path for floorplan-to-realistic-renders")
    ap.add_argument("pdf", help="input vector PDF")
    ap.add_argument("--page", type=int, default=0, help="0-based page index (default 0)")
    ap.add_argument("--out-dir", default="vector_extract", help="output directory (default ./vector_extract)")
    ap.add_argument("--min-len", type=float, default=8.0, help="minimum length (pt) for segments listed/annotated (default 8)")
    ap.add_argument("--zoom", type=float, default=2.0, help="raster zoom for annotated PNG (default 2.0)")
    ap.add_argument("--no-png", action="store_true", help="skip annotated PNG")
    ap.add_argument("--max-listed", type=int, default=700, help="cap axis segments written to JSON (longest kept)")
    args = ap.parse_args()

    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        print("PDF not found:", pdf_path)
        return 2
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        doc = pymupdf.open(pdf_path)
    except Exception as exc:
        print("Cannot open PDF:", exc)
        return 2
    if args.page < 0 or args.page >= len(doc):
        print(f"Page {args.page} out of range (document has {len(doc)} pages)")
        return 2
    page = doc[args.page]

    image_count = len(page.get_images(full=True))
    drawings = page.get_drawings()
    H, V, seg_stats = extract_axis_segments(page)
    spans, labels = extract_text(page)
    HC, VC = cluster_axis(H), cluster_axis(V)
    calibration = calibrate(labels, HC, VC)
    panels = detect_panels(H, V, labels)
    grid = build_grid_summary(H, V)

    is_vector = (len(drawings) > 0 or seg_stats["axis_segments"] > 0) and image_count == 0
    if is_vector:
        notes = ["Vector PDF detected (paths present, no embedded raster images): start from this extraction, not raster zooming."]
    elif len(drawings) > 0:
        notes = ["Mixed PDF: vector paths plus embedded raster image(s); verify which layer carries the plan before trusting the extraction."]
    else:
        notes = ["No vector paths found (scanned/raster PDF): use the OCR + visual inspection route instead."]
    if calibration.get("notes"):
        notes += calibration["notes"]

    long_H = sorted([s for s in H if s["b"] - s["a"] >= args.min_len], key=lambda s: -(s["b"] - s["a"]))[:args.max_listed]
    long_V = sorted([s for s in V if s["b"] - s["a"] >= args.min_len], key=lambda s: -(s["b"] - s["a"]))[:args.max_listed]

    result = {
        "meta": {
            "input_pdf": str(pdf_path.resolve()), "page_index": args.page, "page_count": len(doc),
            "page_rotation_deg": page.rotation, "display_size_pt": [round(page.rect.width, 2), round(page.rect.height, 2)],
            "is_vector_pdf": bool(is_vector), "embedded_images": image_count, "vector_paths": len(drawings),
            "segment_stats": seg_stats, "units": "display-space points after page rotation (upright)",
            "coordinate_note": "All coordinates are upright display points. World conversion is a later spec-boundary step: x = (px-ox)/scale, y = -(py-oy)/scale or equivalent origin.",
            "notes": notes,
        },
        "panels": panels,
        "calibration": calibration,
        "axis_segments": {
            "horizontal": [{"y": round(s["coord"], 2), "x0": round(s["a"], 2), "x1": round(s["b"], 2),
                            "length_pt": round(s["b"] - s["a"], 2), "width_pt": s.get("width")} for s in long_H],
            "vertical": [{"x": round(s["coord"], 2), "y0": round(s["a"], 2), "y1": round(s["b"], 2),
                          "length_pt": round(s["b"] - s["a"], 2), "width_pt": s.get("width")} for s in long_V],
            "listed_min_length_pt": args.min_len,
        },
        "grid_candidates": grid,
        "text_spans": spans,
        "numeric_labels": [{k: v for k, v in lb.items() if k in ("text", "value", "raw_text", "bbox", "font_size", "orient")} for lb in labels],
        "artifacts": {},
    }
    if not args.no_png:
        png = out_dir / "vector_extract_annotated.png"
        annotate_png(page, png, H, V, labels, calibration, panels, seg_stats, min_len=args.min_len, zoom=args.zoom)
        result["artifacts"]["annotated_png"] = str(png.resolve())
    out_json = out_dir / "vector_extract.json"
    out_json.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    result["artifacts"]["json"] = str(out_json.resolve())

    print(f"vector_pdf: {pdf_path.name} page {args.page} | paths={len(drawings)} images={image_count} axis_segments={seg_stats['axis_segments']} numeric_labels={len(labels)}")
    if is_vector:
        print("is_vector_pdf: YES (fast path applies)")
    else:
        print("is_vector_pdf: NO / MIXED -> read meta.notes")
    if calibration.get("scale_pt_per_m") is not None:
        print(f"calibration: {calibration['status']} | scale={calibration['scale_pt_per_m']} pt/m | spans={calibration['n_spans_used']} "
              f"| excluded_conflicts={calibration['n_excluded_conflicts']} unresolved={calibration['n_unresolved']} "
              f"| max_residual={calibration['max_abs_residual_pct']}% std={calibration['std_pct']}%")
    else:
        print("calibration: FAILED ->", "; ".join(calibration.get("notes", [])[:2]))
    if panels.get("repeated_panels_detected"):
        print(f"panels: repeated translation {panels['dominant_translation_pt']} pt, {panels['matched_segment_pairs']} matched pairs")
        for p in panels["panels"]:
            print(f"  panel {p['panel']}: labels={p['numeric_label_tokens']} bbox={p['bbox_display_pt']} {p.get('suggested','')}")
    else:
        print("panels: none repeated detected")
    for n in notes[1:5] if is_vector else notes:
        print("note:", n)
    print("wrote:", out_json, ("+ " + result["artifacts"].get("annotated_png", "")) if result["artifacts"].get("annotated_png") else "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
