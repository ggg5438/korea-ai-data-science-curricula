# Health professions curricula in South Korea

This Python code compares course offerings, requirements, credits, and timing across 63 medical, dental, and Korean medicine programs.

## Usage

Use Python 3.11 or 3.12. Place the validated files `programs.csv`, `courses.csv`, `placement_reconciliation.csv`, and `dataset_manifest.json` in `../inputs`. Run the analysis from the repository directory.

```sh
python analysis.py --data ../inputs --exclude-title "TITLE" --out ../results
```

Replace `TITLE` with the exact course title for the sensitivity analysis. Choose a new output directory outside the repository. Add `--figures` to generate plots (Matplotlib, NumPy, Pillow) or `--ratings PATH` to assess reviewer agreement (openpyxl).

## Data availability

Study data are available from the corresponding authors upon reasonable request. This repository contains no study data.
