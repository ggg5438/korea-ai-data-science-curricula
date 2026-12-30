# SPDX-License-Identifier: GPL-3.0-only
"""Compare course offerings, requirements, credits, and timing."""
import argparse
from pathlib import Path

from descriptive_tables_v2 import generate
from domain_statistics import run
from pairs import analyse
from panel_counts import build
from routes import summarize, read, save, groups


def coverage(data, out):
    frame = read(data / "programs.csv")
    rows = read(data / "courses.csv")
    table = []
    for profession in groups:
        programs = {p["Program_ID"] for p in frame
                    if profession == "Overall" or p["Profession"] == profession}
        result = dict(profession=profession, programs=len(programs))
        for name in ("listed", "required"):
            courses = [r for r in rows if r["Program_ID"] in programs
                       and (name == "listed" or r["Requirement_State"] == "individual_required")]
            ai, ds = [{r["Program_ID"] for r in courses if r[d] == "1"}
                      for d in ("D2", "D3")]
            result[name + "_either"] = len(ai | ds)
            result[name + "_both"] = len(ai & ds)
        table.append(result)
    save(out / "program_coverage.csv", table)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, required=True, help="Validated local study directory")
    parser.add_argument("--out", type=Path, required=True, help="New local folder for analysis outputs")
    parser.add_argument("--ratings", type=Path, help="Optional workbook with independent ratings in columns C and D")
    parser.add_argument("--figures", action="store_true", help="Render main and supplementary plots")
    parser.add_argument("--exclude-title", required=True, help="Title omitted in the title-specific sensitivity analysis")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without -O to keep consistency checks enabled.")
    data, out = args.data.resolve(), args.out.resolve()
    if out.is_relative_to(data) or out.is_relative_to(Path(__file__).resolve().parent):
        parser.error("Choose an output directory separate from the code and inputs.")
    out.mkdir(exist_ok=False, parents=True)
    generate(data, out / "tables")
    run(data, out / "reporting", args.exclude_title)
    results = out / "summaries"
    summarize(data, results)
    analyse(data, results, args.exclude_title)
    build(data, results)
    coverage(data, results)
    if args.ratings:
        from coding_agreement import generate as agreement
        agreement(args.ratings, out / "tables" / "original_agreement.json")
    if args.figures:
        from publication_plots import main as draw
        from supplementary_plots import main as supplement
        draw(results, out / "figures")
        supplement(out / "reporting" / "manuscript_statistics.json", out / "supplementary")


if __name__ == "__main__":
    main()
