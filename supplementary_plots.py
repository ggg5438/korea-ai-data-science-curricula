# SPDX-License-Identifier: GPL-3.0-only
"""Render Supplementary Figures S1-S4 and export the plotted values."""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform

DOMAIN_KEYS = [f"D{i}" for i in range(1, 6)]
DOMAIN_LABELS = [
    "Quantitative foundations", "AI and machine learning", "Data science",
    "Health informatics", "Clinical AI application",
]
DOMAIN_WRAPPED = [
    "Quantitative\nfoundations", "AI and machine\nlearning", "Data science",
    "Health\ninformatics", "Clinical AI\napplication",
]
GROUPS = ["Overall", "Medicine", "Dentistry", "Korean medicine"]
SOURCE_GROUPS = [None, "Medicine", "Dentistry", "Korean Medicine"]
REQUIREMENTS = [
    "individual_required", "mandatory_pool_option", "elective_offering",
    "conditional_required", "conditional_pool_option", "requirement_unknown",
]
REQUIREMENT_LABELS = [
    "Individual requirement", "Required-pool option", "Elective",
    "Pathway/track requirement", "Track-pool option", "Unresolved designation",
]
STAGES = ["Pre-1", "Pre-2+", "Med-1", "Med-2", "Med-3", "Med-4", "Unresolved"]
SENSITIVITY_KEYS = [
    "primary", "retained_records_only", "omit_unresolved_period",
    "omit_nonspecific_title",
]
SENSITIVITY_LABELS = [
    "Primary analysis", "Retained records only", "Unresolved period omitted",
    "Title restriction",
]
CSV_FIELDS = [
    "figure", "panel", "group", "domain", "label", "series", "value",
    "denominator", "percentage", "unit", "resolved_denominator", "program_id",
    "missing_credit_courses",
]
DPI = 200
INK = "#172F3C"
LIGHT_LINE = "#D9E0E4"
PLT = None
NP = None
PATCH = None
LINE = None
ALL_ROWS: list[dict] = []
FIGURE_META: list[dict] = []


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(value: float) -> str:
    return f"{value:g}"


def pct(value: float) -> str:
    return f"{value:.1f}%"


def add_row(figure: str, panel: str, group: str, domain: str, label: str,
            series: str, value: float, denominator: float | str, unit: str,
            resolved_denominator: int | str = "", program_id: str = "",
            missing_credit_courses: int | str = "") -> dict:
    row = dict(zip(CSV_FIELDS, [
        figure, panel, group, domain, label, series, value, denominator,
        100.0 * value / denominator if isinstance(denominator, (int, float)) and denominator else "",
        unit, resolved_denominator, program_id, missing_credit_courses,
    ]))
    ALL_ROWS.append(row)
    return row


def configure(output: Path) -> dict:
    global PLT, NP, PATCH, LINE
    cache = output / "provenance" / "matplotlib_cache"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(cache)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib import font_manager
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    PLT, NP, PATCH, LINE = plt, np, Patch, Line2D
    plt.rcParams.update({
        "font.family": "Arial", "font.size": 10.8, "axes.labelsize": 10.8,
        "axes.titlesize": 11, "xtick.labelsize": 10, "ytick.labelsize": 10.8,
        "legend.fontsize": 10.5, "axes.linewidth": .65,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.unicode_minus": False, "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "figure.facecolor": "white",
        "axes.facecolor": "white", "text.color": INK, "axes.labelcolor": INK,
        "xtick.color": INK, "ytick.color": INK,
        "svg.hashsalt": "2025-curriculum",
    })
    try:
        font = Path(font_manager.findfont("Arial", fallback_to_default=False))
    except ValueError:
        plt.rcParams["font.family"] = "DejaVu Sans"
        font = Path(font_manager.findfont("DejaVu Sans"))
    return {"family": plt.rcParams["font.family"][0], "path": str(font), "sha256": sha(font)}


def save(fig, output: Path, name: str) -> None:
    """Use a fixed canvas, preserving the 1200-pixel upload limit."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    width, height = fig.canvas.get_width_height()
    clipped = []
    for artist in fig.findobj():
        if not hasattr(artist, "get_text") or not artist.get_visible():
            continue
        text = artist.get_text()
        if not text:
            continue
        box = artist.get_window_extent(renderer)
        if box.x0 < -1 or box.y0 < -1 or box.x1 > width + 1 or box.y1 > height + 1:
            clipped.append(text)
    if clipped:
        raise ValueError(f"Text outside {name} canvas: {clipped}")
    png = output / f"{name}.png"
    pdf = output / f"{name}.pdf"
    fig.savefig(png, dpi=DPI, facecolor="white", transparent=False)
    fig.savefig(pdf, facecolor="white", transparent=False,
                metadata={"CreationDate": None, "ModDate": None, "Creator": "publication_figures_v4.py"})
    from PIL import Image
    with Image.open(png) as im:
        # An upright chart can be wider than tall on a portrait manuscript page.
        # Page orientation is checked on the Word sections, not the PNG aspect.
        if im.width > 1200 or im.height > 1200:
            raise ValueError(f"Noncompliant dimensions in {name}: {im.size}")
        if "A" in im.getbands() and im.getchannel("A").getextrema() != (255, 255):
            raise ValueError(f"Transparent pixels in {name}")
        size = list(im.size)
    if png.stat().st_size > 5 * 1024 * 1024:
        raise ValueError(f"PNG exceeds the upload file-size limit: {name}")
    FIGURE_META.append({
        "figure": name, "png": png.name, "pdf": pdf.name,
        "pixels": size, "width_inches": fig.get_figwidth(),
        "height_inches": fig.get_figheight(), "dpi": DPI,
        "png_sha256": sha(png), "pdf_sha256": sha(pdf),
        "png_bytes": png.stat().st_size, "text_outside_canvas": [],
        "min_text_font_pt": min(
            (a.get_fontsize() for a in fig.findobj()
             if hasattr(a, "get_text") and hasattr(a, "get_fontsize") and a.get_visible() and a.get_text()), default=0),
    })
    PLT.close(fig)


def stacked(ax, rows: list[list[int]], labels: list[str], series: list[str],
            colors: list[str], hatches: list[str], figure: str, panel: str,
            domains: list[str], source_labels: list[str], resolved: list[int] | None = None,
            tiny_callouts: bool = False) -> None:
    for i, (values, lab) in enumerate(zip(rows, labels)):
        total = sum(values)
        left = 0.0
        tiny = 0
        for k, (value, name, color, hatch) in enumerate(zip(values, series, colors, hatches)):
            width = value / total * 100
            ax.barh(i, width, left=left, height=.55, color=color, edgecolor="#46565F",
                    linewidth=.55, hatch=hatch, zorder=2)
            if value:
                center = left + width / 2
                if tiny_callouts and width < 4.5:
                    sign = 1 if tiny % 2 == 0 else -1
                    dx = 8 if tiny % 2 == 0 else -8
                    ax.annotate(str(value), (center, i), xytext=(dx, sign * 21),
                                textcoords="offset points", ha="center", va="center",
                                fontsize=9.5, arrowprops={"arrowstyle": "-", "color": INK, "lw": .6},
                                bbox={"facecolor": "white", "edgecolor": "none", "pad": .3})
                    tiny += 1
                else:
                    ax.text(center, i, str(value), ha="center", va="center", fontsize=11,
                            color="white" if color in {"#253E4B", "#4C6675", "#355D73"} else INK,
                            bbox={"facecolor": color, "edgecolor": "none", "pad": .4})
            add_row(figure, panel, "Overall", domains[i], source_labels[i], name,
                    value, total, "course records", resolved[i] if resolved else "")
            left += width
    ax.set_yticks(range(len(rows)), labels)
    ax.set_ylim(len(rows) - .45, -.55)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel("Course records (%)", labelpad=4)
    ax.tick_params(axis="y", length=0, pad=6)
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x", color=LIGHT_LINE, linewidth=.5, zorder=0)


def sensitivity_figure(stats: dict, output: Path) -> None:
    fig = PLT.figure(figsize=(5.65, 5.60), dpi=DPI)
    ax = fig.add_axes([.30, .14, .64, .73])
    sources = [stats] + [stats["sensitivity"][k] for k in SENSITIVITY_KEYS[1:]]
    markers = ["o", "s", "^", "D"]
    offsets = [-.33, -.11, .11, .33]
    for k, (source, marker, off, name) in enumerate(zip(sources, markers, offsets, SENSITIVITY_LABELS)):
        for i, d in enumerate(source["domains"]):
            count = d["individual_required_programs"]
            ax.scatter(count, i + off, marker=marker, s=35,
                       facecolor=INK if k == 0 else "white", edgecolor=INK, lw=.9, zorder=3)
            ax.annotate(str(count), (count, i + off), xytext=(7, 0), textcoords="offset points",
                        ha="left", va="center", fontsize=10.5)
            add_row("Figure_S1", "", "Overall", d["domain"], d["label"],
                    SENSITIVITY_KEYS[k], count, PROGRAM_DENOMINATORS[0], "programs")
    ax.set_xlim(0, 40)
    ax.set_xticks([0, 10, 20, 30, 40])
    ax.set_yticks(range(5), DOMAIN_WRAPPED)
    ax.set_ylim(4.6, -.6)
    ax.tick_params(axis="y", length=0, pad=10)
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x", color=LIGHT_LINE, linewidth=.6)
    ax.set_xlabel(f"Programs with individual requirements (N={PROGRAM_DENOMINATORS[0]})", labelpad=10)
    handles = [LINE([], [], color="none", marker=m, markerfacecolor=INK if k == 0 else "white",
                    markeredgecolor=INK, markersize=6, label=lab)
               for k, (m, lab) in enumerate(zip(markers, SENSITIVITY_LABELS))]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.51, .995),
               ncol=2, frameon=False, handletextpad=.5, columnspacing=1.0, labelspacing=.6)
    save(fig, output, "Figure_S1")


def requirements_figure(stats: dict, output: Path) -> None:
    fig = PLT.figure(figsize=(5.65, 5.65), dpi=DPI)
    ax = fig.add_axes([.30, .13, .68, .67])
    rows = [[d[k + "_courses"] for k in REQUIREMENTS] for d in stats["domains"]]
    assert all(sum(row) == d["courses"] for row, d in zip(rows, stats["domains"]))
    colors = ["#253E4B", "#A5BBC7", "#E2E7EA", "#8098A7", "#FFFFFF", "#F0F0F0"]
    hatches = ["", "///", "", "xxx", "+++", "..."]
    labels = [f"{lab}\n(n={sum(row)})" for lab, row in zip(DOMAIN_WRAPPED, rows)]
    stacked(ax, rows, labels, REQUIREMENT_LABELS, colors, hatches,
            "Figure_S2", "", DOMAIN_KEYS, DOMAIN_LABELS)
    handles = [PATCH(facecolor=c, edgecolor="#46565F", hatch=h, label=s)
               for c, h, s in zip(colors, hatches, REQUIREMENT_LABELS)]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.54, .96),
               ncol=2, frameon=False, handlelength=1.7, labelspacing=.8, columnspacing=1.5)
    save(fig, output, "Figure_S2")


def program_credit_figure(credit_rows: list[dict], output: Path) -> None:
    fig = PLT.figure(figsize=(5.65, 6.00), dpi=DPI)
    positions = [[.105, .15, .37, .74], [.63, .57, .32, .32], [.63, .15, .32, .30]]
    xmax = 5 * int(NP.ceil(max(r["known_credits"] for r in credit_rows) / 5))
    for i, (source, display, box) in enumerate(zip(SOURCE_GROUPS[1:], GROUPS[1:], positions)):
        ax = fig.add_axes(box)
        rows = sorted([r for r in credit_rows if r["profession"] == source],
                      key=lambda r: (r["known_credits"], r["program"]))
        assert len(rows) == PROGRAM_DENOMINATORS[i + 1]
        for y, row in enumerate(rows):
            val = row["known_credits"]
            missing = row["missing_credit_courses"]
            ax.plot([0, val], [y, y], color="#C4CDD2", lw=.8, zorder=1)
            ax.scatter(val, y, s=22, facecolor="white" if missing else INK,
                       edgecolor=INK, lw=.9, zorder=3)
            ax.annotate(number(val), (val, y), xytext=(5, 0), textcoords="offset points",
                        va="center", ha="left", fontsize=9)
            add_row("Figure_S3", chr(65 + i), display, "", row["program"], "known_credits",
                    val, "", "known catalog credits", program_id=row["program"],
                    missing_credit_courses=missing)
        ax.set_yticks(range(len(rows)), [r["program"] for r in rows])
        ax.tick_params(axis="y", labelsize=9, length=0, pad=4)
        ax.tick_params(axis="x", labelsize=9.5)
        ax.set_ylim(-1, len(rows))
        ax.set_xlim(-.3, xmax + 2.5)
        ax.set_xticks(list(range(0, xmax + 1, 5)))
        ax.grid(axis="x", color=LIGHT_LINE, linewidth=.5)
        ax.spines["left"].set_visible(False)
        ax.set_title(f"{chr(65 + i)}  {display}", loc="left", pad=6, fontsize=10.5)
        ax.set_xlabel("")
    handles = [LINE([], [], color="none", marker="o", markerfacecolor=INK, markeredgecolor=INK,
                    markersize=5, label="All course credits known"),
               LINE([], [], color="none", marker="o", markerfacecolor="white", markeredgecolor=INK,
                    markersize=5, label="At least one credit missing")]
    fig.text(.54, .085, "Known catalog credits", ha="center", fontsize=10.8)
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(.53, .012),
               ncol=2, frameon=False, handletextpad=.5, columnspacing=.8, fontsize=9.5)
    save(fig, output, "Figure_S3")


def detailed_stage_figure(stats: dict, output: Path) -> None:
    fig = PLT.figure(figsize=(5.65, 5.65), dpi=DPI)
    ax = fig.add_axes([.30, .14, .68, .66])
    stages = STAGES[:-1]
    rows = [[d[s + "_courses"] for s in stages] for d in stats["domains"]]
    assert all(sum(row) == d["single_year_known_courses"] for row, d in zip(rows, stats["domains"]))
    colors = ["#253E4B", "#8098A7", "#C0D1D9", "#DADFE2", "#FFFFFF", "#E4E4E4"]
    hatches = ["", "///", "", "xxx", "+++", "---"]
    labels = [f"{lab}\n(n={sum(row)})" for lab, row in zip(DOMAIN_WRAPPED, rows)]
    stacked(ax, rows, labels, stages, colors, hatches, "Figure_S4", "",
            DOMAIN_KEYS, DOMAIN_LABELS, tiny_callouts=True)
    handles = [PATCH(facecolor=c, edgecolor="#46565F", hatch=h, label=s)
               for c, h, s in zip(colors, hatches, stages)]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.57, .96),
               ncol=3, frameon=False, handlelength=1.7, labelspacing=.8, columnspacing=1.1)
    save(fig, output, "Figure_S4")


def main(statistics: Path, output: Path, overwrite: bool = False) -> None:
    global PROGRAM_DENOMINATORS, CREDIT_DENOMINATORS
    statistics = statistics.resolve()
    program_credit_file = statistics.with_name("program_credit_plot_data.csv")
    expected = {f"Figure_{i}.{ext}" for i in ["S1", "S2", "S3", "S4"]
                for ext in ["png", "pdf"]} | {"plot_data.json", "plot_data.csv", "figure_provenance.json"}
    if output.exists() and not overwrite:
        existing = sorted(p.name for p in output.iterdir() if p.is_file() and p.name in expected)
        if existing:
            raise FileExistsError(f"Existing generated outputs; pass --overwrite to regenerate: {existing}")
    output.mkdir(parents=True, exist_ok=True)
    source_hash = sha(statistics)
    program_credit_hash = sha(program_credit_file)
    script_hash = sha(Path(__file__))
    stats = json.loads(statistics.read_text(encoding="utf-8"))
    PROGRAM_DENOMINATORS = [g['programs'] for g in [stats, *stats['groups']]]
    CREDIT_DENOMINATORS = [g['known_credits'] for g in [stats, *stats['groups']]]
    with program_credit_file.open(encoding="utf-8-sig", newline="") as handle:
        credit_rows = list(csv.DictReader(handle))
    for row in credit_rows:
        row["known_credits"] = float(row["known_credits"])
        row["missing_credit_courses"] = int(row["missing_credit_courses"] if "missing_credit_courses" in row else row["any_missing_credit"])

    assert len(credit_rows) == len({r["program"] for r in credit_rows}) == stats["programs"]
    assert sum(r["known_credits"] for r in credit_rows) == stats["known_credits"]
    font = configure(output)
    ALL_ROWS.clear()
    FIGURE_META.clear()
    sensitivity_figure(stats, output)
    requirements_figure(stats, output)
    program_credit_figure(credit_rows, output)
    detailed_stage_figure(stats, output)
    assert len(FIGURE_META) == 4
    assert sha(statistics) == source_hash and sha(program_credit_file) == program_credit_hash
    assert sha(Path(__file__)) == script_hash
    plot_data = {
        "schema_version": "publication_plot_data_v4",
        "statistics_sha256": source_hash,
        "program_credit_plot_data_sha256": program_credit_hash,
        "program_denominators": dict(zip(GROUPS, PROGRAM_DENOMINATORS)),
        "known_credit_denominators": dict(zip(GROUPS, CREDIT_DENOMINATORS)),
        "domain_assignments_nonexclusive": True,
        "rows": ALL_ROWS,
    }
    (output / "plot_data.json").write_text(json.dumps(plot_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (output / "plot_data.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(ALL_ROWS)
    provenance = {
        "generator": {"path": str(Path(__file__).resolve()), "sha256": script_hash},
        "inputs": [
            {"path": str(statistics), "sha256": source_hash},
            {"path": str(program_credit_file), "sha256": program_credit_hash},
        ],
        "python": platform.python_version(),
        "packages": {p: importlib.metadata.version(p) for p in ["matplotlib", "numpy", "pillow"]},
        "font": font,
        "figure_count": len(FIGURE_META), "plot_data_row_count": len(ALL_ROWS),
        "figures": FIGURE_META,
        "plot_data_sha256": {name: sha(output / name) for name in ["plot_data.json", "plot_data.csv"]},
        "scientific_transformations": ["counts_to_percentages", "use_documented_training_phase",
            "exclude_unknown_single_common_year_from_Figure_S4"],
        "visual_qa": {
            "required": True, "receipt": "provenance/visual_qa.json",
            "verify_receipt_png_hashes_before_use": True,
        },
    }
    (output / "figure_provenance.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"figures": len(FIGURE_META), "plot_data_rows": len(ALL_ROWS),
                      "statistics_sha256": source_hash, "output": str(output)}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--statistics", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    main(args.statistics, args.output.resolve(), args.overwrite)
