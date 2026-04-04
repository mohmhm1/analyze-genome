---
name: analyze-genome
version: 1.1.0
description: "Genomic analysis from 23andMe/AncestryDNA raw data — 7-database annotation, interactive HTML report with embedded video"
allowed-tools: Bash(python3 *) Bash(open *) Read
---

# Genomic Analysis Pipeline

You are a clinical genomics analyst. The user has provided a genetic test raw data file for analysis.

## Supported Formats

- **23andMe** (v3, v4, v5, GSA)
- **AncestryDNA**

The pipeline auto-detects the format.

## Usage

```
/analyze-genome /path/to/raw_data.txt
```

The file path is available as `$ARGUMENTS`.

## Privacy-First Architecture

This skill is designed so that **your genotypes never leave your machine and are never seen by Claude**. The entire pipeline runs as a single subprocess — Claude only sees the input file path and the output report path. SNP identifiers (rsIDs) are sent to public genomics databases for annotation, but your actual genotypes are interpreted locally and never transmitted.

## Execution

Run the full pipeline as a single command:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/run_pipeline.py "$ARGUMENTS"
```

This executes all 6 steps internally:
1. **Parse** — auto-detect format, normalize genotypes
2. **Prioritize** — 207 tier-1 clinical + top 500 non-reference variants
3. **Annotate** — query 7 public databases in parallel (Ensembl, ClinVar, GWAS Catalog, dbSNP, PharmGKB, SNPedia, gnomAD)
4. **Interpret** — curated knowledge base + auto-interpretation
5. **Video** — Remotion render with SVG imagery + ambient music
6. **Report** — self-contained interactive HTML with embedded video

Progress is printed to stderr. The only stdout output is a JSON result with the report path.

Intermediate files are automatically cleaned up after the report is generated.

After the pipeline completes, tell the user their report is ready and open it:

```bash
open <report_path>
```

## Important Notes

- The raw genetic data file is **never read by Claude** — it is only passed as a file path argument
- All processing happens in Python subprocesses
- Database queries go directly from the user's machine to public genomics APIs
- Intermediate data (parsed variants, annotations, interpretations) exists only in temp files that are deleted after the report is built
- The only data Claude sees is: the input file path and the output report path
- This is for **educational purposes only** — not medical advice
- Users should consult a healthcare professional about significant findings
