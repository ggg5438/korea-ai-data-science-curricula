# AI and data science education in South Korea

This repository contains the Python code used to compare course offerings, requirements, credits, and timing across 63 medical, dental, and Korean medicine programs.

## Usage

Use Python 3.11 or 3.12. Run `python analysis.py --help` for the input file names and options. With the validated study files, run

```sh
python analysis.py --data ../inputs --exclude-title "TITLE" --out ../results
```

Replace `TITLE` with the exact course title for the sensitivity analysis. Choose a new output directory outside the repository. Add `--figures` to generate plots (Matplotlib, NumPy, Pillow) or `--ratings PATH` to assess reviewer agreement (openpyxl).

## Data availability

Study data are available from the corresponding authors upon reasonable request. This repository contains no study data.
