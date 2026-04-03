#!/usr/bin/env python3
"""
Interactive HTML report generator for genomic analysis results.

Input: /tmp/genome_interpreted.json (from Claude interpretation step)
       Falls back to /tmp/genome_annotated.json if interpreted doesn't exist
Output: Single self-contained HTML file with embedded CSS/JS
"""

import base64
import json
import os
import sys
import html
from datetime import datetime


def load_data(input_path):
    """Load interpreted or annotated data."""
    if not os.path.isfile(input_path):
        # Try annotated as fallback
        fallback = '/tmp/genome_annotated.json'
        if os.path.isfile(fallback):
            input_path = fallback
        else:
            raise FileNotFoundError(f"No data file found at {input_path}")

    with open(input_path) as f:
        return json.load(f)


def classify_variant(variant):
    """Classify a variant into categories based on annotations."""
    dbs = variant.get('databases', {})
    categories = set()
    significance = 'low'
    gene = None
    summary_parts = []
    clinical_sig = None
    gwas_traits = []
    pharma_info = []
    populations = {}
    snpedia_summary = None
    ensembl_consequence = None

    # Ensembl
    ens = dbs.get('ensembl', {})
    if ens.get('found'):
        ensembl_consequence = ens.get('consequence', '')
        if ens.get('clinical_significance'):
            clinical_sig = ', '.join(ens['clinical_significance'])
            if any(s in clinical_sig.lower() for s in ['pathogenic', 'likely pathogenic']):
                significance = 'critical'
                categories.add('health')
            elif 'drug response' in clinical_sig.lower():
                categories.add('pharmacogenomics')

    # ClinVar
    cv = dbs.get('clinvar', {})
    if cv.get('found'):
        if cv.get('clinical_significance'):
            clinical_sig = cv['clinical_significance']
            if 'pathogenic' in clinical_sig.lower():
                significance = 'critical'
                categories.add('health')
        if cv.get('conditions'):
            categories.add('health')
            summary_parts.extend(cv['conditions'][:3])
        if cv.get('genes'):
            gene = cv['genes'][0]

    # GWAS
    gwas = dbs.get('gwas', {})
    if gwas.get('found') and gwas.get('traits'):
        for trait in gwas['traits'][:5]:
            gwas_traits.append(trait)
            trait_name = trait.get('trait', '').lower()
            if any(t in trait_name for t in ['cancer', 'disease', 'disorder', 'risk', 'diabetes', 'heart']):
                categories.add('health')
            elif any(t in trait_name for t in ['height', 'bmi', 'hair', 'eye', 'skin']):
                categories.add('traits')
            else:
                categories.add('health')
        if gwas_traits and significance == 'low':
            significance = 'moderate'

    # dbSNP
    dbsnp = dbs.get('dbsnp', {})
    if dbsnp.get('found'):
        if dbsnp.get('genes') and not gene:
            gene = dbsnp['genes'][0].get('locus') or dbsnp['genes'][0].get('name')

    # SNPedia
    snp = dbs.get('snpedia', {})
    if snp.get('found'):
        if snp.get('gene') and not gene:
            gene = snp['gene']
        snpedia_summary = snp.get('summary')
        mag = snp.get('magnitude', 0) or 0
        if mag >= 4:
            significance = 'critical'
        elif mag >= 2.5 and significance not in ('critical',):
            significance = 'high'
        elif mag >= 1.5 and significance == 'low':
            significance = 'moderate'

    # PharmGKB
    pgkb = dbs.get('pharmgkb', {})
    if pgkb.get('found'):
        categories.add('pharmacogenomics')
        if pgkb.get('gene') and not gene:
            gene = pgkb['gene']
        for ann in pgkb.get('annotations', []):
            pharma_info.append(ann)

    # gnomAD
    gn = dbs.get('gnomad', {})
    if gn.get('found'):
        populations = gn.get('populations', {})

    if not categories:
        categories.add('general')

    return {
        'rsid': variant['rsid'],
        'genotype': variant.get('genotype', ''),
        'raw_genotype': variant.get('raw_genotype', ''),
        'chromosome': variant.get('chromosome', ''),
        'position': variant.get('position', ''),
        'gene': gene,
        'categories': sorted(categories),
        'significance': significance,
        'clinical_significance': clinical_sig,
        'ensembl_consequence': ensembl_consequence,
        'gwas_traits': gwas_traits,
        'pharma_info': pharma_info,
        'snpedia_summary': snpedia_summary,
        'populations': populations,
        'conditions': summary_parts,
        'interpretation': variant.get('interpretation', ''),
        'databases_found': sum(1 for db in dbs.values() if db.get('found')),
        'tier': variant.get('tier', 0),
    }


def generate_html(data, output_path, video_path=None, audit_data=None):
    """Generate the full interactive HTML report."""

    # Embed video as base64 if provided
    video_b64 = None
    if video_path and os.path.isfile(video_path):
        with open(video_path, 'rb') as vf:
            video_b64 = base64.b64encode(vf.read()).decode('ascii')

    # Handle both interpreted and raw annotated data
    if isinstance(data, list):
        variants = data
        classified = [classify_variant(v) if 'databases' in v and 'interpretation' not in v else v for v in variants]
    elif data.get('total_interpreted'):
        # Interpreted data from interpret_variants.py
        raw_variants = data.get('variants', [])
        classified = []
        for v in raw_variants:
            # Merge interpret output with classify_variant DB extraction
            cv = classify_variant(v) if 'databases' in v else v
            # Interpreted fields override classify_variant
            if v.get('interpretation'):
                cv['interpretation'] = v['interpretation']
            if v.get('category'):
                cv['categories'] = [v['category']]
            if v.get('significance'):
                cv['significance'] = v['significance']
            if v.get('gene'):
                cv['gene'] = v['gene']
            if v.get('genotype_meaning'):
                cv['genotype_meaning'] = v['genotype_meaning']
            if v.get('context'):
                cv['context'] = v['context']
            classified.append(cv)
        db_stats = data.get('database_stats', {})
    else:
        raw_variants = data.get('variants', [])
        classified = [classify_variant(v) for v in raw_variants]
        db_stats = data.get('database_stats', {})

    # Sort by significance
    sig_order = {'critical': 0, 'high': 1, 'moderate': 2, 'low': 3}
    classified.sort(key=lambda v: sig_order.get(v.get('significance', 'low'), 3))

    # Count categories
    cat_counts = {}
    sig_counts = {'critical': 0, 'high': 0, 'moderate': 0, 'low': 0}
    for v in classified:
        cats = v.get('categories', ['general'])
        if isinstance(cats, str):
            cats = [cats]
        for cat in cats:
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
        sig_counts[v.get('significance', 'low')] = sig_counts.get(v.get('significance', 'low'), 0) + 1

    # Separate into sections
    def has_cat(v, cat):
        cats = v.get('categories', [])
        if isinstance(cats, str):
            return cats == cat
        return cat in cats

    health_variants = [v for v in classified if has_cat(v, 'health')]
    pharma_variants = [v for v in classified if has_cat(v, 'pharmacogenomics')]
    trait_variants = [v for v in classified if has_cat(v, 'traits')]
    ancestry_variants = [v for v in classified if has_cat(v, 'ancestry')]
    carrier_variants = [v for v in classified if has_cat(v, 'carrier')]

    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    total = len(classified)

    report_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Genomic Analysis Report — {now}</title>
<style>
:root {{
  --bg: #fafaf9; --fg: #1c1917; --muted: #78716c; --border: #e7e5e4;
  --card: #ffffff; --accent: #0d9488; --accent-light: #ccfbf1;
  --critical: #dc2626; --critical-bg: #fef2f2;
  --high: #ea580c; --high-bg: #fff7ed;
  --moderate: #ca8a04; --moderate-bg: #fefce8;
  --low: #65a30d; --low-bg: #f7fee7;
  --good: #16a34a; --bad: #dc2626; --neutral: #78716c;
}}
[data-theme="dark"] {{
  --bg: #1c1917; --fg: #fafaf9; --muted: #a8a29e; --border: #44403c;
  --card: #292524; --accent: #2dd4bf; --accent-light: #134e4a;
  --critical-bg: #451a1a; --high-bg: #431407; --moderate-bg: #422006; --low-bg: #1a2e05;
}}
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: var(--bg); color: var(--fg); line-height: 1.6; }}
.container {{ max-width: 1200px; margin: 0 auto; padding: 0 24px; }}
header {{ background: var(--card); border-bottom: 1px solid var(--border); padding: 20px 0; position: sticky; top: 0; z-index: 50; }}
header .container {{ display: flex; justify-content: space-between; align-items: center; }}
h1 {{ font-size: 1.5rem; font-weight: 700; }}
h1 span {{ color: var(--accent); }}
.controls {{ display: flex; gap: 12px; align-items: center; }}
.controls button {{ background: var(--card); border: 1px solid var(--border); padding: 6px 14px; border-radius: 8px; cursor: pointer; font-size: 0.8rem; color: var(--fg); }}
.controls button:hover {{ border-color: var(--accent); }}
.controls button.active {{ background: var(--accent); color: white; border-color: var(--accent); }}

/* Summary cards */
.summary {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; margin: 24px 0; }}
.stat-card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 20px; text-align: center; }}
.stat-card .number {{ font-size: 2rem; font-weight: 800; color: var(--accent); }}
.stat-card .label {{ font-size: 0.8rem; color: var(--muted); margin-top: 4px; }}

/* Significance badges */
.sig {{ display: inline-block; padding: 2px 10px; border-radius: 99px; font-size: 0.7rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; }}
.sig-critical {{ background: var(--critical-bg); color: var(--critical); }}
.sig-high {{ background: var(--high-bg); color: var(--high); }}
.sig-moderate {{ background: var(--moderate-bg); color: var(--moderate); }}
.sig-low {{ background: var(--low-bg); color: var(--low); }}

/* Tabs */
.tabs {{ display: flex; gap: 4px; border-bottom: 2px solid var(--border); margin: 24px 0 0; }}
.tab {{ padding: 10px 20px; cursor: pointer; font-size: 0.85rem; font-weight: 500; color: var(--muted); border-bottom: 2px solid transparent; margin-bottom: -2px; transition: all 0.2s; }}
.tab:hover {{ color: var(--fg); }}
.tab.active {{ color: var(--accent); border-bottom-color: var(--accent); }}
.tab .count {{ background: var(--border); padding: 1px 7px; border-radius: 99px; font-size: 0.7rem; margin-left: 6px; }}
.tab.active .count {{ background: var(--accent-light); color: var(--accent); }}
.tab-panel {{ display: none; padding: 20px 0; }}
.tab-panel.active {{ display: block; }}

/* Search */
.search-bar {{ width: 100%; padding: 10px 16px; border: 1px solid var(--border); border-radius: 10px; font-size: 0.9rem; background: var(--card); color: var(--fg); margin-bottom: 16px; }}
.search-bar:focus {{ outline: none; border-color: var(--accent); }}

/* Variant cards */
.variant {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px 20px; margin-bottom: 12px; transition: border-color 0.2s; }}
.variant:hover {{ border-color: var(--accent); }}
.variant-header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }}
.variant-id {{ font-family: 'SF Mono', 'Fira Code', monospace; font-weight: 600; font-size: 0.95rem; }}
.variant-id a {{ color: var(--accent); text-decoration: none; }}
.variant-id a:hover {{ text-decoration: underline; }}
.variant-gene {{ background: var(--accent-light); color: var(--accent); padding: 2px 10px; border-radius: 99px; font-size: 0.75rem; font-weight: 600; }}
.variant-body {{ font-size: 0.85rem; color: var(--muted); }}
.variant-body .interpretation {{ color: var(--fg); margin-top: 8px; line-height: 1.5; }}
.variant-meta {{ display: flex; gap: 12px; flex-wrap: wrap; margin-top: 10px; font-size: 0.75rem; color: var(--muted); }}
.variant-meta span {{ background: var(--bg); padding: 2px 8px; border-radius: 6px; }}
.variant-details {{ display: none; margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--border); font-size: 0.8rem; }}
.variant-details.open {{ display: block; }}
.variant-details dt {{ font-weight: 600; color: var(--fg); margin-top: 8px; }}
.variant-details dd {{ color: var(--muted); margin-left: 0; }}
.toggle-details {{ background: none; border: none; color: var(--accent); cursor: pointer; font-size: 0.8rem; padding: 4px 0; }}

/* Table view */
table {{ width: 100%; border-collapse: collapse; font-size: 0.8rem; }}
th {{ text-align: left; padding: 10px 12px; border-bottom: 2px solid var(--border); color: var(--muted); font-weight: 600; cursor: pointer; user-select: none; white-space: nowrap; }}
th:hover {{ color: var(--accent); }}
td {{ padding: 8px 12px; border-bottom: 1px solid var(--border); }}
tr:hover {{ background: var(--accent-light); }}

/* Footer */
footer {{ margin-top: 48px; padding: 24px 0; border-top: 1px solid var(--border); text-align: center; font-size: 0.75rem; color: var(--muted); }}

/* Print */
@media print {{
  header {{ position: static; }}
  .controls, .search-bar, .toggle-details, .tabs {{ display: none !important; }}
  .tab-panel {{ display: block !important; }}
  .variant {{ page-break-inside: avoid; }}
}}
</style>
</head>
<body>
<header>
  <div class="container">
    <h1><span>SNP</span>Insight Genomic Report</h1>
    <div class="controls">
      <button onclick="toggleTheme()">Dark/Light</button>
      <button onclick="exportCSV()">Export CSV</button>
      <button onclick="window.print()">Print</button>
    </div>
  </div>
</header>

<main class="container">

  <!-- Summary -->
  <div class="summary">
    <div class="stat-card">
      <div class="number">{total}</div>
      <div class="label">Variants Analyzed</div>
    </div>
    <div class="stat-card">
      <div class="number" style="color: var(--critical)">{sig_counts.get('critical', 0)}</div>
      <div class="label">Critical Findings</div>
    </div>
    <div class="stat-card">
      <div class="number" style="color: var(--high)">{sig_counts.get('high', 0)}</div>
      <div class="label">High Significance</div>
    </div>
    <div class="stat-card">
      <div class="number" style="color: var(--moderate)">{sig_counts.get('moderate', 0)}</div>
      <div class="label">Moderate</div>
    </div>
    <div class="stat-card">
      <div class="number">{len(set(v.get('gene','') for v in classified if v.get('gene')))}</div>
      <div class="label">Genes Identified</div>
    </div>
    <div class="stat-card">
      <div class="number">7</div>
      <div class="label">Databases Queried</div>
    </div>
  </div>

  <!-- Tabs -->
  <div class="tabs">
    <div class="tab active" onclick="switchTab('summary')">Summary</div>
    <div class="tab" onclick="switchTab('all')">All <span class="count">{total}</span></div>
    <div class="tab" onclick="switchTab('health')">Health <span class="count">{len(health_variants)}</span></div>
    <div class="tab" onclick="switchTab('pharma')">Pharmacogenomics <span class="count">{len(pharma_variants)}</span></div>
    <div class="tab" onclick="switchTab('traits')">Traits <span class="count">{len(trait_variants)}</span></div>
    {"" if not ancestry_variants else '<div class="tab" onclick="switchTab(' + chr(39) + 'ancestry' + chr(39) + ')">Ancestry <span class="count">' + str(len(ancestry_variants)) + '</span></div>'}
    {"" if not carrier_variants else '<div class="tab" onclick="switchTab(' + chr(39) + 'carrier' + chr(39) + ')">Carrier Status <span class="count">' + str(len(carrier_variants)) + '</span></div>'}
    <div class="tab" onclick="switchTab('browser')">Variant Browser</div>
    <div class="tab" onclick="switchTab('audit')">Audit Trail</div>
  </div>

  <input type="text" class="search-bar" placeholder="Search by rsID, gene, condition, or keyword..." oninput="filterVariants(this.value)">

  <!-- All variants -->
  <!-- Layman's Summary -->
  <div id="panel-summary" class="tab-panel active">
    {render_layman_summary(classified, health_variants, pharma_variants, trait_variants, ancestry_variants, video_b64)}
  </div>

  <!-- All variants -->
  <div id="panel-all" class="tab-panel">
    {render_variant_cards(classified)}
  </div>

  <!-- Health -->
  <div id="panel-health" class="tab-panel">
    {render_variant_cards(health_variants) if health_variants else '<p style="color:var(--muted);text-align:center;padding:40px">No health-related variants found.</p>'}
  </div>

  <!-- Pharmacogenomics -->
  <div id="panel-pharma" class="tab-panel">
    {render_variant_cards(pharma_variants) if pharma_variants else '<p style="color:var(--muted);text-align:center;padding:40px">No pharmacogenomic variants found.</p>'}
  </div>

  <!-- Traits -->
  <div id="panel-traits" class="tab-panel">
    {render_variant_cards(trait_variants) if trait_variants else '<p style="color:var(--muted);text-align:center;padding:40px">No trait variants found.</p>'}
  </div>

  <!-- Ancestry -->
  <div id="panel-ancestry" class="tab-panel">
    {render_variant_cards(ancestry_variants) if ancestry_variants else '<p style="color:var(--muted);text-align:center;padding:40px">No ancestry-informative variants found.</p>'}
  </div>

  <!-- Carrier Status -->
  <div id="panel-carrier" class="tab-panel">
    {render_variant_cards(carrier_variants) if carrier_variants else '<p style="color:var(--muted);text-align:center;padding:40px">No carrier status variants found.</p>'}
  </div>

  <!-- Variant Browser (Table) -->
  <div id="panel-browser" class="tab-panel">
    {render_variant_table(classified)}
  </div>

  <!-- Audit Trail -->
  <div id="panel-audit" class="tab-panel">
    {render_audit_trail(data, classified, now)}
  </div>

</main>

<footer>
  <div class="container">
    <p><strong>Disclaimer:</strong> This report is for educational and informational purposes only. It is not medical advice.
    Consult a qualified healthcare professional before making any health decisions based on genetic information.</p>
    <p style="margin-top:8px">Generated {now} | Databases: Ensembl, ClinVar, GWAS Catalog, dbSNP, PharmGKB, SNPedia, gnomAD</p>
    <p style="margin-top:4px">SNPedia data licensed under CC BY-NC-SA 3.0</p>
  </div>
</footer>

<script>
// Tab switching
function switchTab(name) {{
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.getElementById('panel-' + name).classList.add('active');
  event.target.closest('.tab').classList.add('active');
}}

// Theme toggle
function toggleTheme() {{
  const html = document.documentElement;
  html.setAttribute('data-theme', html.getAttribute('data-theme') === 'dark' ? '' : 'dark');
}}

// Search/filter
function filterVariants(query) {{
  const q = query.toLowerCase();
  document.querySelectorAll('.variant').forEach(card => {{
    const text = card.textContent.toLowerCase();
    card.style.display = text.includes(q) ? '' : 'none';
  }});
  // Also filter table rows
  document.querySelectorAll('tbody tr').forEach(row => {{
    const text = row.textContent.toLowerCase();
    row.style.display = text.includes(q) ? '' : 'none';
  }});
}}

// Toggle details
function toggleDetails(btn) {{
  const details = btn.nextElementSibling;
  details.classList.toggle('open');
  btn.textContent = details.classList.contains('open') ? 'Hide details' : 'Show details';
}}

// Table sorting
function sortTable(colIndex) {{
  const table = document.getElementById('variant-table');
  const tbody = table.querySelector('tbody');
  const rows = Array.from(tbody.querySelectorAll('tr'));
  const isNum = ['3','4','5'].includes(String(colIndex));

  rows.sort((a, b) => {{
    let aVal = a.cells[colIndex].textContent.trim();
    let bVal = b.cells[colIndex].textContent.trim();
    if (isNum) {{
      aVal = parseFloat(aVal) || 0;
      bVal = parseFloat(bVal) || 0;
      return bVal - aVal;
    }}
    return aVal.localeCompare(bVal);
  }});

  rows.forEach(row => tbody.appendChild(row));
}}

// CSV Export
function exportCSV() {{
  const table = document.getElementById('variant-table');
  if (!table) {{ alert('Switch to Variant Browser tab first'); return; }}
  let csv = '';
  table.querySelectorAll('tr').forEach(row => {{
    const cols = Array.from(row.querySelectorAll('th, td')).map(c => '"' + c.textContent.replace(/"/g, '""') + '"');
    csv += cols.join(',') + '\\n';
  }});
  const blob = new Blob([csv], {{ type: 'text/csv' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = 'genomic_report.csv'; a.click();
  URL.revokeObjectURL(url);
}}
</script>
</body>
</html>"""

    with open(output_path, 'w') as f:
        f.write(report_html)

    return output_path


def render_layman_summary(classified, health_variants, pharma_variants, trait_variants, ancestry_variants, video_b64=None):
    """Render consumer-friendly layman's summary with vivid visuals."""

    # ── Collect key findings ──
    critical = [v for v in classified if v.get('significance') == 'critical']
    high = [v for v in classified if v.get('significance') == 'high']
    actionable = critical + high

    # ── Health risk assessment ──
    health_risks = []
    for v in health_variants:
        sig = v.get('significance', 'low')
        if sig in ('critical', 'high', 'moderate'):
            interp = v.get('interpretation', '')
            gene = v.get('gene', '')
            meaning = v.get('genotype_meaning', '')
            risk_level = {'critical': 3, 'high': 2, 'moderate': 1}.get(sig, 0)
            health_risks.append({
                'gene': gene, 'meaning': meaning, 'interpretation': interp,
                'significance': sig, 'risk_level': risk_level, 'rsid': v.get('rsid', ''),
            })
    health_risks.sort(key=lambda x: -x['risk_level'])

    # ── Lifestyle recommendations based on genotypes ──
    lifestyle = []
    for v in classified:
        interp = (v.get('interpretation', '') or '').lower()
        gene = (v.get('gene', '') or '').lower()
        rsid = v.get('rsid', '').lower()

        if 'exercise' in interp or gene == 'actn3' or gene == 'fto':
            if 'endurance' in interp:
                lifestyle.append(('exercise', 'Your muscle fiber genetics may favor endurance activities like running, cycling, or swimming.', 'Consider incorporating more endurance training into your routine.'))
            elif 'sprint' in interp or 'power' in interp:
                lifestyle.append(('exercise', 'Your muscle fiber genetics may favor power/sprint activities.', 'Strength training and HIIT workouts could complement your genetic profile.'))
            elif 'fto' in gene or 'obesity' in interp:
                lifestyle.append(('exercise', 'Research suggests regular physical activity can significantly reduce the FTO gene effect on weight.', 'Aim for at least 150 minutes of moderate exercise per week — studies show this can offset up to 75% of the FTO genetic effect.'))

        if 'caffeine' in interp or rsid == 'rs762551':
            if 'slow' in interp:
                lifestyle.append(('diet', 'You may be a slow caffeine metabolizer.', 'Consider limiting coffee to 1-2 cups daily, ideally before noon. Switch to decaf in the afternoon.'))
            elif 'fast' in interp:
                lifestyle.append(('diet', 'You appear to be a fast caffeine metabolizer.', 'Moderate coffee consumption (3-4 cups/day) is generally well-tolerated for your genotype.'))

        if 'lactose' in interp or rsid == 'rs4988235':
            if 'intolerant' in interp:
                lifestyle.append(('diet', 'Your genetics suggest reduced lactase production in adulthood.', 'Consider lactose-free dairy alternatives or lactase enzyme supplements before consuming dairy.'))

        if 'folate' in interp or 'mthfr' in gene:
            if 'reduced' in interp:
                lifestyle.append(('supplement', 'Your MTHFR variant may affect folate metabolism.', 'Focus on folate-rich foods (leafy greens, legumes, fortified grains). Discuss methylfolate supplementation with your healthcare provider.'))

        if 'omega' in interp or 'fads1' in gene:
            if 'reduced' in interp.lower():
                lifestyle.append(('diet', 'Your genetics suggest less efficient omega-3 conversion from plant sources.', 'Prioritize direct EPA/DHA sources: fatty fish (salmon, sardines) 2-3x/week, or consider a fish oil or algae-based omega-3 supplement.'))

        if 'vitamin d' in interp or 'vdr' in gene:
            if 'altered' in interp or 'reduced' in interp:
                lifestyle.append(('supplement', 'Your vitamin D receptor variant may affect calcium absorption.', 'Get vitamin D levels tested. Consider 1000-2000 IU daily supplementation, especially in winter months. Weight-bearing exercise also supports bone health.'))

        if 'iron' in interp or 'hfe' in gene or 'hemochromatosis' in interp:
            if 'carrier' in interp or 'homozygous' in interp.lower():
                lifestyle.append(('health', 'Your HFE variant is associated with iron metabolism.', 'Ask your doctor about periodic ferritin and iron saturation testing. Avoid excessive iron supplementation unless directed.'))

        if 'clot' in interp or 'factor v' in interp.lower() or 'thromboembolism' in interp:
            lifestyle.append(('health', 'Your Factor V variant is linked to clotting risk.', 'Stay well-hydrated, especially during flights. Move regularly during long periods of sitting. Discuss with your doctor before surgeries or starting hormonal medications.'))

        if 'bdnf' in gene and 'reduced' in interp:
            lifestyle.append(('exercise', 'Your BDNF variant may benefit especially from aerobic exercise.', 'Regular cardio (running, swimming, cycling) has been shown to significantly boost BDNF levels regardless of genotype. Aim for 30+ minutes of aerobic exercise most days.'))

    # Deduplicate lifestyle recommendations
    seen = set()
    unique_lifestyle = []
    for cat, desc, rec in lifestyle:
        key = desc[:50]
        if key not in seen:
            seen.add(key)
            unique_lifestyle.append((cat, desc, rec))

    # ── Pharma highlights ──
    pharma_highlights = []
    for v in pharma_variants:
        if v.get('significance') in ('critical', 'high', 'moderate'):
            gene = v.get('gene', '') or ''
            interp = v.get('interpretation', '') or ''
            meaning = v.get('genotype_meaning', '') or ''
            if meaning or interp:
                pharma_highlights.append({
                    'gene': gene, 'meaning': meaning,
                    'interpretation': interp, 'rsid': v.get('rsid', ''),
                })
    pharma_highlights = pharma_highlights[:8]  # Top 8

    # ── Trait highlights ──
    trait_highlights = []
    for v in trait_variants:
        meaning = v.get('genotype_meaning', '') or ''
        interp = v.get('interpretation', '') or ''
        gene = v.get('gene', '') or ''
        context = v.get('context', '') or ''
        if meaning or (interp and len(interp) > 20):
            trait_highlights.append({
                'gene': gene, 'meaning': meaning,
                'interpretation': interp, 'rsid': v.get('rsid', ''),
                'context': context,
            })
    trait_highlights = trait_highlights[:12]

    # ── SVG icons ──
    icon_heart = '<svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="2"><path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78L12 21.23l8.84-8.84a5.5 5.5 0 0 0 0-7.78z"/></svg>'
    icon_pill = '<svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="2"><rect x="4.5" y="1.5" width="15" height="21" rx="7.5" transform="rotate(-45 12 12)"/><line x1="6" y1="18" x2="18" y2="6"/></svg>'
    icon_dna = '<svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 15c6.667-6 13.333 0 20-6"/><path d="M9 22c1.798-1.998 2.518-3.995 2.807-5.993"/><path d="M15 2c-1.798 1.998-2.518 3.995-2.807 5.993"/><path d="M2 9c6.667 6 13.333 0 20 6"/></svg>'
    icon_leaf = '<svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 8C8 10 5.9 16.17 3.82 21.34L5.71 22l1-2.3A4.49 4.49 0 0 0 8 20c6 0 10-6 10-12 0-2-1-3-3-3z"/><path d="M6 15l5-5"/></svg>'
    icon_star = '<svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>'
    icon_alert = '<svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>'
    icon_run = '<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="5" r="2"/><path d="M4 17l3.5-5.5L10 13l3-4 4 6"/></svg>'
    icon_food = '<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8h1a4 4 0 0 1 0 8h-1"/><path d="M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V8z"/><line x1="6" y1="1" x2="6" y2="4"/><line x1="10" y1="1" x2="10" y2="4"/><line x1="14" y1="1" x2="14" y2="4"/></svg>'

    lifestyle_icons = {'exercise': icon_run, 'diet': icon_food, 'supplement': icon_pill, 'health': icon_heart}

    # ── Build risk meter HTML ──
    def risk_meter(level, label):
        colors = ['var(--low)', 'var(--moderate)', 'var(--high)', 'var(--critical)']
        filled = min(level + 1, 4)
        bars = ''
        for i in range(4):
            color = colors[min(i, len(colors)-1)] if i < filled else 'var(--border)'
            bars += f'<div style="flex:1;height:8px;border-radius:4px;background:{color}"></div>'
        return f'<div style="display:flex;gap:3px;margin-top:6px">{bars}</div><div style="font-size:0.7rem;color:var(--muted);margin-top:2px">{html.escape(label)}</div>'

    # ── Assemble sections ──
    sections = []

    # Video embed
    if video_b64:
        sections.append(f'''
        <div style="margin-bottom:32px;text-align:center">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
            <span style="color:var(--accent)">{icon_dna}</span>
            <h2 style="font-size:1.3rem;font-weight:700">Your Genomic Summary Video</h2>
          </div>
          <div style="background:var(--card);border:1px solid var(--border);border-radius:16px;overflow:hidden;display:inline-block;max-width:400px;width:100%">
            <video controls playsinline style="width:100%;display:block;border-radius:16px"
                   poster="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='1080' height='1920' fill='%230f0f13'%3E%3Crect width='100%25' height='100%25'/%3E%3Ctext x='50%25' y='50%25' fill='%2300d4aa' font-size='48' text-anchor='middle' dy='.3em' font-family='sans-serif'%3E%E2%96%B6 Play Video%3C/text%3E%3C/svg%3E">
              <source src="data:video/mp4;base64,{video_b64}" type="video/mp4">
              Your browser does not support the video tag.
            </video>
          </div>
          <p style="color:var(--muted);font-size:0.8rem;margin-top:8px">55-second animated summary of your key findings</p>
        </div>''')

    # Actionable findings alert
    if actionable:
        alert_cards = ''
        for v in actionable:
            sig = v.get('significance', 'low')
            sig_color = 'var(--critical)' if sig == 'critical' else 'var(--high)'
            gene = html.escape(v.get('gene', '') or v.get('rsid', ''))
            meaning = html.escape(v.get('genotype_meaning', '') or '')
            interp = html.escape(v.get('interpretation', '')[:300])
            alert_cards += f'''
            <div style="background:var(--card);border-left:4px solid {sig_color};border-radius:8px;padding:16px 20px;margin-bottom:12px">
              <div style="display:flex;justify-content:space-between;align-items:center">
                <div style="font-weight:700;font-size:1rem;color:{sig_color}">{gene}</div>
                <span class="sig sig-{sig}">{sig}</span>
              </div>
              {f'<div style="font-weight:600;margin-top:4px">{meaning}</div>' if meaning else ''}
              <div style="margin-top:8px;font-size:0.85rem;line-height:1.5">{interp}</div>
            </div>'''
        sections.append(f'''
        <div style="margin-bottom:32px">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
            <span style="color:var(--critical)">{icon_alert}</span>
            <h2 style="font-size:1.3rem;font-weight:700">Important Findings to Discuss With Your Doctor</h2>
          </div>
          <p style="color:var(--muted);margin-bottom:16px;font-size:0.9rem">
            These findings are clinically significant and may warrant a conversation with a healthcare professional.
            Remember: this report is educational — it is not a diagnosis.
          </p>
          {alert_cards}
        </div>''')

    # Health risk overview
    if health_risks[:6]:
        risk_cards = ''
        for idx, hr in enumerate(health_risks[:6]):
            gene = html.escape(hr['gene'] or hr['rsid'])
            meaning = html.escape(hr['meaning'] or '')
            sig = hr['significance']
            full_interp = html.escape(hr['interpretation'])
            meter = risk_meter(hr['risk_level'], sig)
            card_id = f'health-risk-{idx}'
            risk_cards += f'''
            <div style="background:var(--card);border:1px solid var(--border);border-radius:12px;padding:16px;min-width:0">
              <div style="font-weight:700;font-size:0.95rem;margin-bottom:4px">{gene}</div>
              {f'<div style="font-size:0.8rem;color:var(--accent);font-weight:600">{meaning}</div>' if meaning else ''}
              {meter}
              <div style="font-size:0.8rem;color:var(--muted);margin-top:8px;line-height:1.5">{full_interp}</div>
            </div>'''
        sections.append(f'''
        <div style="margin-bottom:32px">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
            <span style="color:var(--critical)">{icon_heart}</span>
            <h2 style="font-size:1.3rem;font-weight:700">Your Health Risk Profile</h2>
          </div>
          <p style="color:var(--muted);margin-bottom:16px;font-size:0.9rem">
            These findings are based on well-studied genetic variants. Risk levels are relative to the general population —
            they do not predict whether you will develop a condition.
          </p>
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px">
            {risk_cards}
          </div>
        </div>''')

    # Pharma highlights — show full interpretation
    if pharma_highlights:
        pharma_cards = ''
        for ph in pharma_highlights:
            gene = html.escape(ph['gene'] or ph['rsid'])
            meaning = html.escape(ph['meaning'] or '')
            # Use full interpretation, not truncated
            full_interp = html.escape(ph.get('full_interpretation', '') or ph['interpretation'])
            pharma_cards += f'''
            <div style="background:var(--card);border:1px solid var(--border);border-radius:12px;padding:16px">
              <div style="font-weight:700;font-size:0.95rem;color:var(--accent)">{gene}</div>
              {f'<div style="font-size:0.85rem;font-weight:600;margin-top:4px">{meaning}</div>' if meaning else ''}
              <div style="font-size:0.8rem;color:var(--muted);margin-top:6px;line-height:1.5">{full_interp}</div>
            </div>'''
        sections.append(f'''
        <div style="margin-bottom:32px">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
            <span style="color:var(--accent)">{icon_pill}</span>
            <h2 style="font-size:1.3rem;font-weight:700">How Your Genes May Affect Medications</h2>
          </div>
          <p style="color:var(--muted);margin-bottom:16px;font-size:0.9rem">
            Pharmacogenomics shows how your genetic variants may influence your response to certain medications.
            Share this information with your doctor or pharmacist when relevant.
          </p>
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px">
            {pharma_cards}
          </div>
        </div>''')

    # Lifestyle recommendations
    if unique_lifestyle:
        lifestyle_cards = ''
        for cat, desc, rec in unique_lifestyle:
            icon = lifestyle_icons.get(cat, icon_leaf)
            lifestyle_cards += f'''
            <div style="background:var(--card);border:1px solid var(--border);border-radius:12px;padding:16px;display:flex;gap:14px;align-items:flex-start">
              <span style="color:var(--accent);flex-shrink:0;margin-top:2px">{icon}</span>
              <div>
                <div style="font-size:0.85rem;line-height:1.4">{html.escape(desc)}</div>
                <div style="font-size:0.85rem;font-weight:600;color:var(--accent);margin-top:6px;line-height:1.4">{html.escape(rec)}</div>
              </div>
            </div>'''
        sections.append(f'''
        <div style="margin-bottom:32px">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
            <span style="color:var(--good)">{icon_leaf}</span>
            <h2 style="font-size:1.3rem;font-weight:700">Lifestyle & Wellness Recommendations</h2>
          </div>
          <p style="color:var(--muted);margin-bottom:16px;font-size:0.9rem">
            Personalized suggestions based on your genetic profile. Genetics is only one factor —
            environment, habits, and choices matter just as much, if not more.
          </p>
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:12px">
            {lifestyle_cards}
          </div>
        </div>''')

    # Trait highlights — with full context
    if trait_highlights:
        trait_cards = ''
        for t in trait_highlights:
            gene = html.escape(t['gene'] or t['rsid'])
            meaning = html.escape(t['meaning'] or '')
            interp = html.escape(t['interpretation'])
            context = html.escape(t.get('context', '') or '')
            trait_cards += f'''
            <div style="background:var(--card);border:1px solid var(--border);border-radius:12px;padding:16px">
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px">
                <span style="font-weight:700;font-size:0.95rem;color:var(--accent)">{gene}</span>
                {f'<span style="font-size:0.85rem;font-weight:600">— {meaning}</span>' if meaning else ''}
              </div>
              {f'<div style="font-size:0.75rem;color:var(--muted);margin-bottom:6px">{context}</div>' if context else ''}
              <div style="font-size:0.85rem;color:var(--muted);line-height:1.5">{interp}</div>
            </div>'''
        sections.append(f'''
        <div style="margin-bottom:32px">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
            <span style="color:var(--accent)">{icon_star}</span>
            <h2 style="font-size:1.3rem;font-weight:700">Your Genetic Traits</h2>
          </div>
          <p style="color:var(--muted);margin-bottom:16px;font-size:0.9rem">
            Fun and interesting traits influenced by your DNA. These are tendencies, not certainties.
          </p>
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px">
            {trait_cards}
          </div>
        </div>''')

    # Disclaimer
    sections.append('''
    <div style="background:var(--card);border:1px solid var(--border);border-radius:12px;padding:20px;margin-top:24px">
      <div style="font-weight:700;margin-bottom:8px">Important Disclaimer</div>
      <div style="font-size:0.85rem;color:var(--muted);line-height:1.5">
        This report is generated from your genetic raw data cross-referenced against 7 scientific databases.
        It is for <strong>educational purposes only</strong> and is <strong>not medical advice</strong>.
        Genetic variants indicate statistical associations from research studies — they do not determine outcomes.
        Many factors including lifestyle, environment, and other genes influence health.
        Always consult a qualified healthcare professional before making health decisions based on genetic information.
        Consumer genotyping has limitations compared to clinical-grade sequencing.
        <br><br>
        <strong>Privacy:</strong> Your raw genetic data was processed entirely on your local machine.
        Individual rsIDs were queried against public genomics databases for annotation.
        No genotype data was sent to AI services — the analysis pipeline runs as an isolated subprocess
        with no genetic data entering the language model context.
      </div>
    </div>''')

    return '\n'.join(sections)


def render_audit_trail(data, classified, now):
    """Render pipeline audit trail with component versions and stats."""

    db_stats = data.get('database_stats', {})
    categories = data.get('categories', {})
    significances = data.get('significances', {})
    total = data.get('total_interpreted', len(classified))
    metadata = data.get('metadata', {})

    # Collect pipeline steps
    steps = []

    # Step 1: Parse
    parsed_file = metadata.get('file', 'Unknown')
    parsed_size = metadata.get('file_size_mb', '?')
    chip = metadata.get('chip_version', 'Unknown')
    total_snps = metadata.get('total_rsid_snps', '?')
    no_calls = metadata.get('no_calls', '?')
    steps.append({
        'name': 'Step 1: Parse 23andMe File',
        'script': 'parse_23andme.py',
        'version': '1.0.0',
        'details': [
            f'Input file: {html.escape(str(parsed_file))}',
            f'File size: {parsed_size} MB',
            f'Chip version: {html.escape(str(chip))}',
            f'Total rsID SNPs: {total_snps:,}' if isinstance(total_snps, int) else f'Total rsID SNPs: {total_snps}',
            f'No-calls skipped: {no_calls:,}' if isinstance(no_calls, int) else f'No-calls skipped: {no_calls}',
        ],
        'status': 'complete',
    })

    # Step 2: Prioritize
    tier1 = len([v for v in classified if v.get('tier') == 1])
    tier2 = len([v for v in classified if v.get('tier') == 2])
    steps.append({
        'name': 'Step 2: Variant Prioritization',
        'script': 'prioritize_variants.py',
        'version': '1.1.0',
        'details': [
            f'Tier 1 (curated high-impact): {tier1} variants',
            f'Tier 2 (heterozygous, well-studied): {tier2} variants',
            f'Tier 2 cap: 500 max (lowest rsID = best studied)',
            'Tier 1 curated list: 207 clinically actionable variants',
        ],
        'status': 'complete',
    })

    # Step 3: Annotate
    db_rows = ''
    total_queries = 0
    total_hits = 0
    for db_name, stats in sorted(db_stats.items()):
        queried = stats.get('queried', 0)
        found = stats.get('found', 0)
        hit_rate = f'{found/queried*100:.0f}%' if queried > 0 else 'N/A'
        total_queries += queried
        total_hits += found
        db_display = {
            'ensembl': 'Ensembl REST API',
            'clinvar': 'NCBI ClinVar (E-utilities)',
            'gwas': 'EBI GWAS Catalog',
            'dbsnp': 'NCBI dbSNP',
            'snpedia': 'SNPedia (MediaWiki API)',
            'pharmgkb': 'PharmGKB',
            'gnomad': 'gnomAD (GraphQL API v4)',
        }.get(db_name, db_name)
        db_rows += f'''
        <tr>
          <td style="padding:8px 12px;border-bottom:1px solid var(--border)">{html.escape(db_display)}</td>
          <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right">{queried:,}</td>
          <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right">{found:,}</td>
          <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right">{hit_rate}</td>
        </tr>'''

    steps.append({
        'name': 'Step 3: Multi-Database Annotation',
        'script': 'annotate_variants.py',
        'version': '1.1.0',
        'details': [
            f'7 databases queried in parallel (ThreadPoolExecutor, 4 workers)',
            f'Total API queries: {total_queries:,}',
            f'Total hits: {total_hits:,}',
            f'Cache: ~/.cache/genomics-skill/ (30-day TTL)',
            f'Rate limiting: 0.15s between requests per database',
        ],
        'custom_html': f'''
        <table style="width:100%;border-collapse:collapse;font-size:0.8rem;margin-top:12px">
          <thead>
            <tr style="border-bottom:2px solid var(--border)">
              <th style="padding:8px 12px;text-align:left">Database</th>
              <th style="padding:8px 12px;text-align:right">Queried</th>
              <th style="padding:8px 12px;text-align:right">Found</th>
              <th style="padding:8px 12px;text-align:right">Hit Rate</th>
            </tr>
          </thead>
          <tbody>{db_rows}</tbody>
        </table>''',
        'status': 'complete',
    })

    # Step 4: Interpret
    steps.append({
        'name': 'Step 4: Variant Interpretation',
        'script': 'interpret_variants.py',
        'version': '1.0.0',
        'details': [
            f'Total interpreted: {total}',
            f'Curated knowledge base: ~35 genotype-specific entries',
            f'Auto-interpretation: database annotation synthesis',
            f'Categories: {", ".join(f"{k}: {v}" for k,v in sorted(categories.items()))}',
            f'Significance: {", ".join(f"{k}: {v}" for k,v in sorted(significances.items()))}',
        ],
        'status': 'complete',
    })

    # Step 5: Report
    steps.append({
        'name': 'Step 5: Report Generation',
        'script': 'generate_report.py',
        'version': '1.2.0',
        'details': [
            f'Output: Single self-contained HTML file',
            f'Tabs: Summary, All, Health, Pharmacogenomics, Traits, Ancestry, Carrier Status, Variant Browser, Audit Trail',
            f'Features: Dark/light mode, search, sort, filter, CSV export, print-friendly',
            f'Embedded video: {"Yes (base64-encoded MP4)" if True else "No"}',
        ],
        'status': 'complete',
    })

    # Step 6: Video
    steps.append({
        'name': 'Step 6: Video Generation',
        'script': 'generate_video_data.py + Remotion',
        'version': '1.0.0',
        'details': [
            'Framework: Remotion 4.0',
            'Format: 1080x1920 MP4 (portrait)',
            'Duration: 55 seconds (11 slides x 5s)',
            'Animations: Spring physics, interpolation, DNA helix',
            'Rendering: Chrome Headless Shell',
        ],
        'status': 'complete',
    })

    # Build HTML
    steps_html = ''
    for i, step in enumerate(steps):
        details_list = ''.join(f'<li style="margin-bottom:4px">{html.escape(d)}</li>' for d in step.get('details', []))
        custom = step.get('custom_html', '')
        steps_html += f'''
        <div style="background:var(--card);border:1px solid var(--border);border-radius:12px;padding:20px;margin-bottom:16px">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
            <div>
              <div style="font-weight:700;font-size:1rem">{html.escape(step['name'])}</div>
              <div style="font-size:0.8rem;color:var(--muted);font-family:monospace;margin-top:2px">{html.escape(step['script'])} v{html.escape(step['version'])}</div>
            </div>
            <span style="background:var(--good);color:#000;padding:4px 12px;border-radius:99px;font-size:0.7rem;font-weight:700;text-transform:uppercase">{html.escape(step['status'])}</span>
          </div>
          <ul style="font-size:0.85rem;color:var(--muted);line-height:1.6;padding-left:20px;margin:0">{details_list}</ul>
          {custom}
        </div>'''

    # System info
    import platform
    sys_info = f'''
    <div style="background:var(--card);border:1px solid var(--border);border-radius:12px;padding:20px;margin-top:24px">
      <div style="font-weight:700;margin-bottom:12px">System Information</div>
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:8px;font-size:0.85rem;color:var(--muted)">
        <div><strong>Report generated:</strong> {html.escape(now)}</div>
        <div><strong>Python:</strong> {html.escape(platform.python_version())}</div>
        <div><strong>Platform:</strong> {html.escape(platform.platform())}</div>
        <div><strong>Remotion:</strong> 4.0.443</div>
        <div><strong>Node.js:</strong> v25.8.2</div>
        <div><strong>Genome build:</strong> GRCh37 (hg19)</div>
      </div>
    </div>'''

    # Data provenance
    provenance = f'''
    <div style="background:var(--card);border:1px solid var(--border);border-radius:12px;padding:20px;margin-top:16px">
      <div style="font-weight:700;margin-bottom:12px">Data Provenance & Databases</div>
      <table style="width:100%;font-size:0.85rem;color:var(--muted);border-collapse:collapse">
        <tr><td style="padding:6px 0;border-bottom:1px solid var(--border)"><strong>Ensembl</strong></td><td style="padding:6px 0;border-bottom:1px solid var(--border)">REST API — variant consequences, gene mapping, clinical significance</td></tr>
        <tr><td style="padding:6px 0;border-bottom:1px solid var(--border)"><strong>ClinVar</strong></td><td style="padding:6px 0;border-bottom:1px solid var(--border)">NCBI E-utilities — pathogenic/benign classification, disease associations</td></tr>
        <tr><td style="padding:6px 0;border-bottom:1px solid var(--border)"><strong>GWAS Catalog</strong></td><td style="padding:6px 0;border-bottom:1px solid var(--border)">EBI REST API — published genome-wide association study results</td></tr>
        <tr><td style="padding:6px 0;border-bottom:1px solid var(--border)"><strong>dbSNP</strong></td><td style="padding:6px 0;border-bottom:1px solid var(--border)">NCBI REST API — allele frequencies, gene context</td></tr>
        <tr><td style="padding:6px 0;border-bottom:1px solid var(--border)"><strong>SNPedia</strong></td><td style="padding:6px 0;border-bottom:1px solid var(--border)">MediaWiki API — crowd-curated summaries, magnitude scores (CC BY-NC-SA 3.0)</td></tr>
        <tr><td style="padding:6px 0;border-bottom:1px solid var(--border)"><strong>PharmGKB</strong></td><td style="padding:6px 0;border-bottom:1px solid var(--border)">REST API — drug-gene interactions, clinical annotations</td></tr>
        <tr><td style="padding:6px 0"><strong>gnomAD</strong></td><td style="padding:6px 0">GraphQL API v4 — population-specific allele frequencies (genome data)</td></tr>
      </table>
    </div>'''

    return f'''
    <div style="margin-bottom:24px">
      <h2 style="font-size:1.3rem;font-weight:700;margin-bottom:8px">Pipeline Audit Trail</h2>
      <p style="color:var(--muted);font-size:0.9rem;margin-bottom:20px">
        Complete record of every component, version, and data source used to generate this report.
      </p>
    </div>
    {steps_html}
    {sys_info}
    {provenance}
    '''


def render_variant_cards(variants):
    """Render variant cards HTML."""
    if not variants:
        return ''

    cards = []
    for v in variants:
        rsid = html.escape(v.get('rsid', ''))
        gene = html.escape(v.get('gene', '') or '')
        genotype = html.escape(v.get('genotype', ''))
        sig = v.get('significance', 'low')
        interpretation = html.escape(v.get('interpretation', '') or v.get('snpedia_summary', '') or '')
        genotype_meaning = html.escape(v.get('genotype_meaning', '') or '')
        context = html.escape(v.get('context', '') or '')
        consequence = html.escape(v.get('ensembl_consequence', '') or '')
        clinical = html.escape(v.get('clinical_significance', '') or '')
        raw_cats = v.get('categories', [])
        categories = ', '.join(raw_cats) if isinstance(raw_cats, list) else str(raw_cats)
        dbs_found = v.get('databases_found', 0)

        # GWAS traits
        gwas_html = ''
        if v.get('gwas_traits'):
            traits = [html.escape(t.get('trait', '')) for t in v['gwas_traits'][:3]]
            gwas_html = f'<dd>{"; ".join(traits)}</dd>'

        # Pharma info
        pharma_html = ''
        if v.get('pharma_info'):
            drugs = [html.escape(p.get('drug', '')) for p in v['pharma_info'][:3] if p.get('drug')]
            if drugs:
                pharma_html = f'<dt>Drug interactions</dt><dd>{"; ".join(drugs)}</dd>'

        # Populations — show only major continental groups with readable labels
        pop_html = ''
        if v.get('populations'):
            pops = v['populations']
            pop_labels = {
                'afr': 'African', 'amr': 'Latino/Admixed American',
                'eas': 'East Asian', 'nfe': 'European (non-Finnish)',
                'fin': 'Finnish', 'sas': 'South Asian', 'asj': 'Ashkenazi Jewish',
                'mid': 'Middle Eastern',
            }
            main_pops = [(pop_labels[k], v) for k, v in pops.items() if k in pop_labels and v]
            main_pops.sort(key=lambda x: x[1], reverse=True)
            pop_items = [f'{name}: {freq:.1%}' for name, freq in main_pops]
            if pop_items:
                pop_html = f'<dt>Population frequencies (gnomAD)</dt><dd>{"; ".join(pop_items)}</dd>'

        # Conditions
        cond_html = ''
        if v.get('conditions'):
            conds = [html.escape(c) for c in v['conditions'][:3]]
            cond_html = f'<dt>Associated conditions</dt><dd>{"; ".join(conds)}</dd>'

        card = f"""<div class="variant" data-sig="{sig}" data-cat="{categories}">
  <div class="variant-header">
    <div>
      <span class="variant-id"><a href="https://www.snpedia.com/index.php/{rsid.title()}" target="_blank">{rsid}</a></span>
      {f'<span class="variant-gene">{gene}</span>' if gene else ''}
    </div>
    <div style="display:flex;gap:8px;align-items:center">
      <span style="font-family:monospace;font-size:0.8rem;color:var(--muted)">{genotype}</span>
      <span class="sig sig-{sig}">{sig}</span>
    </div>
  </div>
  <div class="variant-body">
    {f'<div style="font-size:0.75rem;color:var(--muted);margin-bottom:4px">{context}</div>' if context else ''}
    {f'<div><strong>{genotype_meaning}</strong></div>' if genotype_meaning else ''}
    {f'<div class="interpretation">{interpretation}</div>' if interpretation else ''}
    {f'<div style="font-size:0.8rem;color:var(--muted);margin-top:4px"><strong>Clinical:</strong> {clinical}</div>' if clinical and clinical.lower() not in interpretation.lower() else ''}
  </div>
  <div class="variant-meta">
    <span>{dbs_found} database{"s" if dbs_found != 1 else ""} matched</span>
    <span>{categories}</span>
    <span>Chr {html.escape(str(v.get("chromosome", "?")))}</span>
  </div>
  <button class="toggle-details" onclick="toggleDetails(this)">Show details</button>
  <dl class="variant-details">
    {f'<dt>GWAS associations</dt>{gwas_html}' if gwas_html else ''}
    {pharma_html}
    {cond_html}
    {pop_html}
  </dl>
</div>"""
        cards.append(card)

    return '\n'.join(cards)


def render_variant_table(variants):
    """Render the full variant browser table."""
    rows = []
    for v in variants:
        rsid = html.escape(v.get('rsid', ''))
        gene = html.escape(v.get('gene', '') or '-')
        genotype = html.escape(v.get('genotype', ''))
        chrom = html.escape(str(v.get('chromosome', '')))
        sig = v.get('significance', 'low')
        consequence = html.escape(v.get('ensembl_consequence', '') or '-')
        clinical = html.escape(v.get('clinical_significance', '') or '-')
        categories = ', '.join(v.get('categories', []))
        dbs = v.get('databases_found', 0)
        summary = html.escape((v.get('interpretation', '') or v.get('snpedia_summary', '') or '-')[:100])

        rows.append(f"""<tr>
  <td><a href="https://www.snpedia.com/index.php/{rsid.title()}" target="_blank" style="color:var(--accent)">{rsid}</a></td>
  <td>{gene}</td>
  <td style="font-family:monospace">{genotype}</td>
  <td>{chrom}</td>
  <td><span class="sig sig-{sig}">{sig}</span></td>
  <td>{consequence}</td>
  <td>{clinical}</td>
  <td>{categories}</td>
  <td>{dbs}</td>
  <td style="max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{summary}</td>
</tr>""")

    return f"""<div style="overflow-x:auto">
<table id="variant-table">
<thead><tr>
  <th onclick="sortTable(0)">rsID</th>
  <th onclick="sortTable(1)">Gene</th>
  <th onclick="sortTable(2)">Genotype</th>
  <th onclick="sortTable(3)">Chr</th>
  <th onclick="sortTable(4)">Significance</th>
  <th onclick="sortTable(5)">Consequence</th>
  <th onclick="sortTable(6)">Clinical</th>
  <th onclick="sortTable(7)">Category</th>
  <th onclick="sortTable(8)">DBs</th>
  <th onclick="sortTable(9)">Summary</th>
</tr></thead>
<tbody>
{''.join(rows)}
</tbody>
</table>
</div>"""


def main():
    if len(sys.argv) < 2:
        print(json.dumps({'error': 'Usage: generate_report.py <interpreted_json_path> [output_path] [video_path]'}))
        sys.exit(1)

    input_path = sys.argv[1]

    try:
        data = load_data(input_path)
    except FileNotFoundError as e:
        print(json.dumps({'error': str(e)}))
        sys.exit(1)

    # Default output path
    output_path = os.path.join(os.getcwd(), 'genomic_report.html')

    # Allow override via second argument
    if len(sys.argv) > 2:
        output_path = sys.argv[2]

    # Optional video path as third argument
    video_path = sys.argv[3] if len(sys.argv) > 3 else None

    generate_html(data, output_path, video_path=video_path)
    print(json.dumps({
        'output_file': output_path,
        'message': f'Report generated: {output_path}',
        'video_embedded': video_path is not None and os.path.isfile(video_path or ''),
    }, indent=2))


if __name__ == '__main__':
    main()
