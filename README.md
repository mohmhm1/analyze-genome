# /analyze-genome — Genomic Analysis Skill for Claude Code

A Claude Code skill that transforms raw genetic test data into a comprehensive, interactive HTML report with an embedded summary video.

Drop in a 23andMe or AncestryDNA raw data file and get back a full genomic analysis — health risks, pharmacogenomics, traits, ancestry markers, and actionable lifestyle recommendations. Your genotypes never leave your machine — only SNP identifiers are sent to public databases for annotation.

## Installation

### Option 1: askill (recommended)

```bash
# Install askill if you don't have it
curl -fsSL https://askill.sh | sh

# Install the skill
askill add mohmhm1/analyze-genome
```

### Option 2: Manual install from GitHub

```bash
# Clone into your Claude Code skills directory
git clone https://github.com/mohmhm1/analyze-genome.git ~/.claude/skills/analyze-genome

# Install video rendering dependencies
cd ~/.claude/skills/analyze-genome/video && bun install
```

### Option 3: Direct copy

```bash
# If you already have the repo, just copy or symlink it
ln -s /path/to/analyze-genome ~/.claude/skills/analyze-genome
```

After installation, the `/analyze-genome` slash command will be available in Claude Code.

## Quick Start

```bash
# In Claude Code, just run:
/analyze-genome /path/to/your/23andme_raw_data.txt

# Works with AncestryDNA too:
/analyze-genome /path/to/your/ancestry_raw_data.txt
```

The skill auto-detects the file format and runs the full pipeline.

## What You Get

A single self-contained HTML report with:

| Tab | Description |
|-----|-------------|
| **Layman's Summary** | Visual risk meters, health insights, lifestyle recommendations, embedded video |
| **Health Risks** | Clinical significance ratings, disease associations, sortable table |
| **Pharmacogenomics** | Drug-gene interactions, metabolizer status, dosing implications |
| **Traits** | Physical, behavioral, and metabolic traits with interpretations |
| **Ancestry Markers** | Population frequency comparisons across global populations |
| **Carrier Status** | Recessive disease carrier variants |
| **Variant Browser** | Searchable, sortable, filterable table of all annotated variants |
| **Audit Trail** | Pipeline steps, database query stats, data provenance |

Plus an **embedded summary video** (1080x1920 portrait) with:
- Contextual SVG imagery per finding type
- Concise layman-friendly health insights
- Actionable lifestyle modifications
- Ambient background music
- 10-second slides for comfortable reading

## Supported Formats

| Service | Format | Columns |
|---------|--------|---------|
| **23andMe** (v3/v4/v5/GSA) | `rsid  chromosome  position  genotype` | 4 columns, genotype combined (e.g., `AG`) |
| **AncestryDNA** | `rsid  chromosome  position  allele1  allele2` | 5 columns, alleles split |

## Pipeline

All steps run as a single subprocess — Claude never sees intermediate data.

```
                    ┌─────────────────────────────────┐
  Claude only sees: │  file path in → report path out │
                    └───────────────┬─────────────────┘
                                    │
         ┌──────────────────────────┼──────────────────────────┐
         │           run_pipeline.py (single process)          │
         │                                                      │
         │  Raw Data ──▶ 1. Parse (auto-detect format)         │
         │         ──▶ 2. Prioritize (207 tier-1 + 500 tier-2) │
         │         ──▶ 3. Annotate (7 public databases)        │
         │         ──▶ 4. Interpret (curated knowledge base)   │
         │         ──▶ 5. Video (Remotion + ambient music)     │
         │         ──▶ 6. Report (interactive HTML)            │
         │                                                      │
         │  Temp files auto-deleted after report generation     │
         └──────────────────────────────────────────────────────┘
```

## Databases Queried

All freely accessible, no API keys required:

| Database | What It Provides |
|----------|-----------------|
| **Ensembl** | Gene mappings, consequence types, clinical significance |
| **ClinVar** | Pathogenic/benign ratings, disease associations |
| **GWAS Catalog** | Trait associations from published genome-wide studies |
| **dbSNP** | Allele frequencies across global populations |
| **PharmGKB** | Drug-gene interactions, pharmacogenomic annotations |
| **SNPedia** | Community-curated variant summaries and significance scores |
| **gnomAD** | Population-specific allele frequencies (v4) |

Results are cached locally (`~/.cache/genomics-skill/`) with a 30-day TTL for fast re-analysis.

## Examples

The `examples/` directory contains:

- **`demo_23andme.txt`** — Synthetic 23andMe file (~5,000 SNPs) with interesting demo variants
- **`demo_ancestry.txt`** — Same data in AncestryDNA format
- **`demo_report.html`** — Pre-generated report from the demo data

These files contain **entirely fictional genotypes** and do not represent any real person.

To generate the demo report yourself:
```bash
/analyze-genome examples/demo_23andme.txt
```

## Requirements

- **Python 3.8+** with `numpy` (for music generation)
- **Bun** (package manager for Remotion video rendering)
- **Node.js** (for Remotion)
- Internet connection (for database queries; cached after first run)

## Project Structure

```
analyze-genome/
├── SKILL.md              # Skill definition (Claude Code entry point)
├── README.md             # This file
├── scripts/
│   ├── run_pipeline.py        # Single-command pipeline runner (privacy boundary)
│   ├── parse_23andme.py       # File parser (23andMe + AncestryDNA)
│   ├── prioritize_variants.py # Tiered variant prioritization
│   ├── annotate_variants.py   # 7-database parallel annotation
│   ├── interpret_variants.py  # Curated + auto interpretation
│   ├── generate_video_data.py # Layman-friendly video slides
│   ├── generate_music.py      # Ambient music generation (numpy)
│   ├── generate_report.py     # Interactive HTML report builder
│   └── generate_demo_data.py  # Synthetic test data generator
├── video/
│   ├── src/
│   │   ├── GenomicReport.tsx  # Remotion video component (SVG icons, animations)
│   │   ├── Root.tsx           # Composition config
│   │   ├── index.ts           # Entry point
│   │   └── data.ts            # Generated slide data
│   ├── public/
│   │   └── ambient.wav        # Generated background music
│   ├── package.json
│   ├── tsconfig.json
│   └── remotion.config.ts
└── examples/
    ├── demo_23andme.txt       # Synthetic 23andMe test file
    ├── demo_ancestry.txt      # Synthetic AncestryDNA test file
    └── demo_report.html       # Pre-generated demo report
```

## Privacy & Data Flow

This skill is designed so that **your genotypes never leave your machine and are never seen by Claude**.

### What Claude sees

Claude receives **only two things**: the input file path (a string like `/tmp/mydata.txt`) and the output report path. It never sees your raw genetic data, individual genotypes, interpreted results, or video content. The entire pipeline — parsing, annotation, interpretation, video generation, and report building — runs as a single Python subprocess.

### What leaves your machine

**SNP identifiers (rsIDs)** like `rs6025` or `rs7903146` are sent to 7 public genomics databases (Ensembl, ClinVar, GWAS Catalog, dbSNP, PharmGKB, SNPedia, gnomAD) for annotation. These are standard variant IDs that identify a position in the genome — they do not reveal your personal genotype at that position. These queries go directly from your machine to the public APIs; nothing is routed through Anthropic's servers.

### What stays local

- Your **raw genetic file** — read only by local Python scripts
- Your **genotypes** (e.g., A/G, T/T) — matched against a local knowledge base, never sent anywhere
- **Interpreted results** — generated locally, written to temp files, auto-deleted after the report is built
- **Video slide data** — generated locally from interpreted results, rendered locally by Remotion
- **Database response cache** — stored in `~/.cache/genomics-skill/` on your machine only

### Summary table

| Data | Where it goes |
|------|--------------|
| Raw genetic file | Read locally by Python only — never sent to any API or LLM |
| SNP identifiers (rsIDs) | Sent to 7 public genomics databases for annotation |
| Your genotypes | Processed and interpreted locally — never sent externally |
| Interpreted results & video | Generated locally — never seen by Claude |
| Final report file path | Visible to Claude (just the path string, not the contents) |

No accounts or API keys required — all databases are freely accessible.

## Disclaimer

- **Educational use only** — this is not medical advice
- **Consult a professional** — significant findings should be discussed with a healthcare provider
- Genetic risk associations are probabilistic, not deterministic

## License

MIT
