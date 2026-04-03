# /analyze-genome — Genomic Analysis Skill for Claude Code

A Claude Code skill that transforms raw genetic test data into a comprehensive, interactive HTML report with an embedded summary video.

Drop in a 23andMe or AncestryDNA raw data file and get back a full genomic analysis — health risks, pharmacogenomics, traits, ancestry markers, and actionable lifestyle recommendations — all processed locally with no data leaving your machine.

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

```
Raw Data File
     │
     ▼
┌─────────────┐
│  1. Parse    │  Auto-detect format, normalize genotypes
└──────┬──────┘
       ▼
┌─────────────┐
│ 2. Prioritize│  207 tier-1 clinical variants + top 500 non-reference
└──────┬──────┘
       ▼
┌─────────────┐
│ 3. Annotate  │  Query 7 public databases in parallel
└──────┬──────┘
       ▼
┌─────────────┐
│ 4. Interpret │  Curated knowledge base + auto-interpretation
└──────┬──────┘
       ▼
┌─────────────┐
│ 5. Video     │  Remotion render + ambient music generation
└──────┬──────┘
       ▼
┌─────────────┐
│ 6. Report    │  Self-contained HTML with embedded video
└─────────────┘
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
│   ├── parse_23andme.py      # File parser (23andMe + AncestryDNA)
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

## Privacy & Disclaimer

- **All processing is local** — genetic data never leaves your machine
- **No accounts or API keys** — all databases are freely accessible
- **Educational use only** — this is not medical advice
- **Consult a professional** — significant findings should be discussed with a healthcare provider

## License

MIT
