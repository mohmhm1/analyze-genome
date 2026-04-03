---
name: analyze-genome
description: "Comprehensive genomic analysis — parse 23andMe or AncestryDNA files, annotate variants against 7 databases (Ensembl, ClinVar, GWAS Catalog, dbSNP, PharmGKB, SNPedia, gnomAD), interpret findings, generate a summary video with music, and produce an interactive HTML report"
allowed-tools: Bash(python3 *) Bash(cd *) Bash(bunx *) Bash(bun *) Bash(cp *) Bash(mkdir *) Bash(open *) Bash(ls *) Read Write Glob
---

# Genomic Analysis Pipeline

You are a clinical genomics analyst. The user has provided a genetic test raw data file for analysis.

## Supported Formats

- **23andMe** (v3, v4, v5, GSA) — tab-delimited: rsid, chromosome, position, genotype
- **AncestryDNA** — tab-delimited: rsid, chromosome, position, allele1, allele2

The parser auto-detects the format. Both use rsIDs and are processed identically after parsing.

## Usage

The user invokes this skill with a file path:
```
/analyze-genome /path/to/raw_data.txt
```

The file path is available as `$ARGUMENTS`.

## Pipeline

Execute these steps in order. Report progress to the user after each step.

### Step 1: Parse the genetic data file

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/parse_23andme.py "$ARGUMENTS"
```

This auto-detects the file format (23andMe or AncestryDNA), parses it, and writes to `/tmp/genome_parsed.json`.
If parsing fails, tell the user what went wrong and stop.

### Step 2: Prioritize variants for annotation

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/prioritize_variants.py /tmp/genome_parsed.json
```

Filters variants using a tiered strategy:
- Tier 1: 207 known clinically significant variants (always query all 7 DBs)
- Tier 2: Up to 500 non-reference genotypes (query 4 DBs)
- Tier 3: Quick cache lookup for remaining

Outputs `/tmp/genome_prioritized.json`.

### Step 3: Annotate variants against databases

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/annotate_variants.py /tmp/genome_prioritized.json
```

Queries 7 public databases in parallel:
1. **Ensembl** — consequence types, gene mappings, clinical significance
2. **ClinVar** — pathogenic/benign ratings, disease associations
3. **GWAS Catalog** — trait associations from published studies
4. **dbSNP** — allele frequencies across populations
5. **PharmGKB** — drug-gene interactions
6. **SNPedia** — crowd-curated summaries and magnitude scores
7. **gnomAD** — population-specific frequencies

Results cached in `~/.cache/genomics-skill/` for fast re-analysis (30-day TTL).
Outputs `/tmp/genome_annotated.json`.

### Step 4: Interpret findings

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/interpret_variants.py /tmp/genome_annotated.json
```

Generates plain-English interpretations using:
- Curated knowledge base of ~35 well-studied variants with genotype-specific explanations
- Auto-interpretation from database annotations for all other variants
- Categorization: Health Risk, Pharmacogenomics, Trait, Ancestry, Carrier Status
- Significance: Critical, High, Moderate, Low

Outputs `/tmp/genome_interpreted.json`.

After the script runs, review critical and high-significance findings. For critical findings, add a note highlighting them and recommending the user discuss with a healthcare provider.

IMPORTANT GUARDRAILS:
- Never say "you have" or "you will get" — use "associated with", "linked to", "research suggests"
- Never make diagnostic claims — this is educational, not medical advice
- Always recommend consulting a healthcare professional for significant findings
- Frame pharmacogenomic findings as "may affect response to" not "you cannot take"

### Step 5: Generate the summary video

First, generate the video slide data:
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/generate_video_data.py /tmp/genome_interpreted.json
```

Then generate ambient background music (duration = number of slides × 5 seconds):
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/generate_music.py <duration_seconds> /tmp/genomic_ambient.wav
```

Copy the music file to the Remotion public folder:
```bash
cp /tmp/genomic_ambient.wav ${CLAUDE_SKILL_DIR}/video/public/ambient.wav
```

Render the video:
```bash
cd ${CLAUDE_SKILL_DIR}/video && bun install && bunx remotion render GenomicReport /tmp/genomic_report_video.mp4
```

### Step 6: Generate the HTML report

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/generate_report.py /tmp/genome_interpreted.json /tmp/genomic_report.html /tmp/genomic_report_video.mp4
```

This creates a single self-contained interactive HTML file with the video embedded.

Tell the user: "Your genomic analysis report is ready at [path]. Opening in browser..."

Then open it:
```bash
open /tmp/genomic_report.html
```

## Output

The report includes:
- **Layman's Summary** — visual risk meters, health insights, lifestyle recommendations, embedded video
- **Health Risks** — sortable table with clinical significance, disease associations
- **Pharmacogenomics** — drug-gene interactions, metabolizer status
- **Traits** — physical, behavioral, metabolic traits
- **Ancestry Markers** — population frequency comparisons
- **Carrier Status** — recessive disease carrier variants
- **Full Variant Browser** — searchable/sortable/filterable table of all annotated variants
- **Audit Trail** — pipeline steps, database stats, data provenance

## Notes

- The genetic data file is processed locally and never uploaded anywhere
- Database queries are cached locally for 30 days
- All databases used are freely accessible without API keys
- SNPedia data is CC BY-NC-SA 3.0 licensed
- This is for educational purposes only — not medical advice
