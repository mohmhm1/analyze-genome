#!/usr/bin/env python3
"""
Multi-database variant annotation pipeline.
Queries 7 public databases and merges results per variant.

Databases: Ensembl, ClinVar, GWAS Catalog, dbSNP, PharmGKB, SNPedia, gnomAD
All free, no API keys required.

Input: /tmp/genome_prioritized.json
Output: /tmp/genome_annotated.json
"""

import asyncio
import hashlib
import json
import os
import sys
import time
import urllib.request
import urllib.parse
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CACHE_DIR = Path.home() / '.cache' / 'genomics-skill'
CACHE_TTL_DAYS = 30
USER_AGENT = 'GenomicsSkill/1.0 (educational genomics analysis tool)'


# ─── Caching ───────────────────────────────────────────────────

def get_cache_path(db_name, rsid):
    key = f"{db_name}:{rsid}"
    h = hashlib.md5(key.encode()).hexdigest()
    return CACHE_DIR / db_name / f"{h}.json"


def read_cache(db_name, rsid):
    path = get_cache_path(db_name, rsid)
    if not path.exists():
        return None
    try:
        stat = path.stat()
        age_days = (time.time() - stat.st_mtime) / 86400
        if age_days > CACHE_TTL_DAYS:
            return None
        with open(path) as f:
            return json.load(f)
    except Exception:
        return None


def write_cache(db_name, rsid, data):
    path = get_cache_path(db_name, rsid)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, 'w') as f:
            json.dump(data, f)
    except Exception:
        pass


# ─── HTTP helpers ──────────────────────────────────────────────

def fetch_json(url, headers=None, timeout=15):
    """Simple HTTP GET returning parsed JSON."""
    req = urllib.request.Request(url)
    req.add_header('User-Agent', USER_AGENT)
    req.add_header('Accept', 'application/json')
    if headers:
        for k, v in headers.items():
            req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError, Exception) as e:
        return None


def fetch_text(url, timeout=15):
    """Simple HTTP GET returning text."""
    req = urllib.request.Request(url)
    req.add_header('User-Agent', USER_AGENT)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode('utf-8')
    except Exception:
        return None


# ─── Database Clients ──────────────────────────────────────────

def query_ensembl(rsid):
    """Ensembl REST API — consequence type, gene, clinical significance."""
    cached = read_cache('ensembl', rsid)
    if cached is not None:
        return cached

    url = f"https://rest.ensembl.org/variation/human/{rsid}?content-type=application/json"
    data = fetch_json(url)
    if not data or 'error' in data:
        result = {'source': 'ensembl', 'found': False}
        write_cache('ensembl', rsid, result)
        return result

    mappings = data.get('mappings', [])
    location = None
    consequence = None
    if mappings:
        m = mappings[0]
        location = f"{m.get('seq_region_name', '?')}:{m.get('start', '?')}"
        consequence = m.get('assembly_exception_type') or None

    # Get consequence from most_severe_consequence
    most_severe = data.get('most_severe_consequence', '').replace('_', ' ')

    clinical = data.get('clinical_significance', [])

    result = {
        'source': 'ensembl',
        'found': True,
        'name': data.get('name'),
        'ancestral_allele': data.get('ancestral_allele'),
        'minor_allele': data.get('minor_allele'),
        'maf': data.get('MAF'),
        'consequence': most_severe,
        'clinical_significance': clinical if clinical else None,
        'synonyms': data.get('synonyms', [])[:5],
        'location': location,
    }
    write_cache('ensembl', rsid, result)
    return result


def query_clinvar(rsid):
    """NCBI ClinVar — clinical significance, disease associations."""
    cached = read_cache('clinvar', rsid)
    if cached is not None:
        return cached

    # Step 1: Search for the rsID
    search_url = (
        f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
        f"?db=clinvar&term={rsid}&retmode=json"
    )
    search_data = fetch_json(search_url)
    if not search_data:
        result = {'source': 'clinvar', 'found': False}
        write_cache('clinvar', rsid, result)
        return result

    id_list = search_data.get('esearchresult', {}).get('idlist', [])
    if not id_list:
        result = {'source': 'clinvar', 'found': False}
        write_cache('clinvar', rsid, result)
        return result

    # Step 2: Fetch summary for first result
    uid = id_list[0]
    summary_url = (
        f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
        f"?db=clinvar&id={uid}&retmode=json"
    )
    summary_data = fetch_json(summary_url)
    if not summary_data:
        result = {'source': 'clinvar', 'found': False}
        write_cache('clinvar', rsid, result)
        return result

    doc = summary_data.get('result', {}).get(uid, {})
    if not doc:
        result = {'source': 'clinvar', 'found': False}
        write_cache('clinvar', rsid, result)
        return result

    # Parse clinical significance
    clin_sig = doc.get('clinical_significance', {})
    description = clin_sig.get('description', '') if isinstance(clin_sig, dict) else str(clin_sig)

    # Parse conditions/traits
    trait_set = doc.get('trait_set', [])
    conditions = []
    if isinstance(trait_set, list):
        for ts in trait_set:
            traits = ts.get('trait_name', '') if isinstance(ts, dict) else str(ts)
            if traits:
                conditions.append(traits)

    genes = doc.get('genes', [])
    gene_names = []
    if isinstance(genes, list):
        for g in genes:
            name = g.get('symbol', '') if isinstance(g, dict) else str(g)
            if name:
                gene_names.append(name)

    result = {
        'source': 'clinvar',
        'found': True,
        'clinical_significance': description,
        'conditions': conditions[:10],
        'genes': gene_names,
        'review_status': doc.get('clinical_significance', {}).get('review_status', '') if isinstance(clin_sig, dict) else '',
        'accession': doc.get('accession', ''),
        'title': doc.get('title', ''),
    }
    write_cache('clinvar', rsid, result)
    return result


def query_gwas_catalog(rsid):
    """EBI GWAS Catalog — trait associations from published studies."""
    cached = read_cache('gwas', rsid)
    if cached is not None:
        return cached

    url = f"https://www.ebi.ac.uk/gwas/rest/api/singleNucleotidePolymorphisms/{rsid}/associations?projection=associationBySnp"
    data = fetch_json(url, timeout=20)

    if not data:
        result = {'source': 'gwas', 'found': False}
        write_cache('gwas', rsid, result)
        return result

    embedded = data.get('_embedded', {})
    associations = embedded.get('associations', [])

    if not associations:
        result = {'source': 'gwas', 'found': False}
        write_cache('gwas', rsid, result)
        return result

    traits = []
    for assoc in associations[:20]:  # Cap at 20 associations
        trait_name = None
        # Extract trait name from EFO traits
        efo_traits = assoc.get('efoTraits', [])
        if efo_traits:
            trait_name = efo_traits[0].get('trait', None)

        p_value = assoc.get('pvalue', None)
        odds_ratio = assoc.get('orPerCopyNum', None)
        beta = assoc.get('betaNum', None)
        risk_allele = None

        strongest = assoc.get('strongestRiskAlleles', [])
        if strongest:
            risk_allele = strongest[0].get('riskAlleleName', None)

        if trait_name:
            entry = {
                'trait': trait_name,
                'p_value': float(p_value) if p_value else None,
                'odds_ratio': float(odds_ratio) if odds_ratio else None,
                'beta': float(beta) if beta else None,
                'risk_allele': risk_allele,
            }
            traits.append(entry)

    result = {
        'source': 'gwas',
        'found': len(traits) > 0,
        'association_count': len(traits),
        'traits': traits,
    }
    write_cache('gwas', rsid, result)
    return result


def query_dbsnp(rsid):
    """NCBI dbSNP — allele frequencies, gene context."""
    cached = read_cache('dbsnp', rsid)
    if cached is not None:
        return cached

    rsid_num = rsid.replace('rs', '')
    url = f"https://api.ncbi.nlm.nih.gov/variation/v0/refsnp/{rsid_num}"
    data = fetch_json(url, timeout=20)

    if not data or 'error' in data:
        result = {'source': 'dbsnp', 'found': False}
        write_cache('dbsnp', rsid, result)
        return result

    # Extract gene context
    gene_annotations = []
    for allele_ann in data.get('primary_snapshot_data', {}).get('allele_annotations', []):
        for assembly_ann in allele_ann.get('assembly_annotation', []):
            for gene in assembly_ann.get('genes', []):
                gene_annotations.append({
                    'name': gene.get('name'),
                    'locus': gene.get('locus'),
                })

    # Extract allele frequencies
    freq_data = {}
    for allele_ann in data.get('primary_snapshot_data', {}).get('allele_annotations', []):
        for freq in allele_ann.get('frequency', []):
            study = freq.get('study_name', 'unknown')
            freq_data[study] = {
                'allele_count': freq.get('allele_count'),
                'total_count': freq.get('total_count'),
            }

    result = {
        'source': 'dbsnp',
        'found': True,
        'genes': gene_annotations[:5],
        'frequencies': freq_data,
        'variant_type': data.get('primary_snapshot_data', {}).get('variant_type', ''),
    }
    write_cache('dbsnp', rsid, result)
    return result


def query_snpedia(rsid):
    """SNPedia MediaWiki API — curated summaries, magnitude, repute."""
    cached = read_cache('snpedia', rsid)
    if cached is not None:
        return cached

    # SNPedia uses title-case Rs
    title = rsid[0].upper() + rsid[1:]
    params = urllib.parse.urlencode({
        'action': 'query',
        'titles': title,
        'prop': 'revisions',
        'rvprop': 'content',
        'rvslots': 'main',
        'format': 'json',
        'formatversion': '2',
    })
    url = f"https://bots.snpedia.com/api.php?{params}"
    data = fetch_json(url)

    if not data:
        result = {'source': 'snpedia', 'found': False}
        write_cache('snpedia', rsid, result)
        return result

    pages = data.get('query', {}).get('pages', [])
    if not pages or pages[0].get('missing'):
        result = {'source': 'snpedia', 'found': False}
        write_cache('snpedia', rsid, result)
        return result

    wikitext = pages[0].get('revisions', [{}])[0].get('slots', {}).get('main', {}).get('content', '')

    import re
    gene_match = re.search(r'\|\s*[Gg]ene\s*=\s*([^\n|}]+)', wikitext)
    mag_match = re.search(r'\|\s*[Mm]agnitude\s*=\s*([0-9.]+)', wikitext)
    rep_match = re.search(r'\|\s*[Rr]epute\s*=\s*(\w+)', wikitext)
    sum_match = re.search(r'\|\s*[Ss]ummary\s*=\s*([^\n|}]+)', wikitext)

    result = {
        'source': 'snpedia',
        'found': True,
        'gene': gene_match.group(1).strip() if gene_match else None,
        'magnitude': float(mag_match.group(1)) if mag_match else None,
        'repute': rep_match.group(1).strip().lower() if rep_match else None,
        'summary': sum_match.group(1).strip()[:500] if sum_match else None,
        'url': f"https://www.snpedia.com/index.php/{title}",
    }
    write_cache('snpedia', rsid, result)
    return result


def query_pharmgkb(rsid):
    """PharmGKB — drug-gene interactions."""
    cached = read_cache('pharmgkb', rsid)
    if cached is not None:
        return cached

    url = f"https://api.pharmgkb.org/v1/data/variant?symbol={rsid}"
    data = fetch_json(url, timeout=20)

    if not data or not isinstance(data, dict):
        result = {'source': 'pharmgkb', 'found': False}
        write_cache('pharmgkb', rsid, result)
        return result

    # PharmGKB returns { data: [...] }
    entries = data.get('data', [])
    if not entries:
        result = {'source': 'pharmgkb', 'found': False}
        write_cache('pharmgkb', rsid, result)
        return result

    entry = entries[0] if isinstance(entries, list) else entries

    annotations = []
    clinical_annotations = entry.get('clinicalAnnotations', [])
    if isinstance(clinical_annotations, list):
        for ann in clinical_annotations[:10]:
            annotations.append({
                'drug': ann.get('relatedChemicals', [{}])[0].get('name', '') if ann.get('relatedChemicals') else '',
                'phenotype': ann.get('phenotypeCategory', ''),
                'significance': ann.get('significance', ''),
            })

    result = {
        'source': 'pharmgkb',
        'found': True,
        'name': entry.get('name', rsid),
        'gene': entry.get('gene', {}).get('symbol', '') if isinstance(entry.get('gene'), dict) else '',
        'annotations': annotations,
    }
    write_cache('pharmgkb', rsid, result)
    return result


def query_gnomad(rsid):
    """gnomAD GraphQL API — population-specific allele frequencies."""
    cached = read_cache('gnomad', rsid)
    if cached is not None:
        return cached

    query_str = '{ variant(rsid: "%s", dataset: gnomad_r4) { variant_id rsids genome { ac an af populations { id ac an } } } }' % rsid

    url = "https://gnomad.broadinstitute.org/api"
    post_data = json.dumps({'query': query_str}).encode('utf-8')

    req = urllib.request.Request(url, data=post_data, method='POST')
    req.add_header('Content-Type', 'application/json')
    req.add_header('User-Agent', USER_AGENT)

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode('utf-8'))
    except Exception:
        result = {'source': 'gnomad', 'found': False}
        write_cache('gnomad', rsid, result)
        return result

    variant = data.get('data', {}).get('variant')
    if not variant:
        result = {'source': 'gnomad', 'found': False}
        write_cache('gnomad', rsid, result)
        return result

    genome = variant.get('genome', {})
    if not genome:
        result = {'source': 'gnomad', 'found': False}
        write_cache('gnomad', rsid, result)
        return result

    populations = {}
    for pop in genome.get('populations', []):
        pop_id = pop.get('id', '')
        ac = pop.get('ac', 0)
        an = pop.get('an', 0)
        if pop_id and an > 0:
            populations[pop_id] = round(ac / an, 6)

    result = {
        'source': 'gnomad',
        'found': True,
        'variant_id': variant.get('variant_id'),
        'global_af': genome.get('af'),
        'global_ac': genome.get('ac'),
        'global_an': genome.get('an'),
        'populations': populations,
    }
    write_cache('gnomad', rsid, result)
    return result


# ─── Pipeline Orchestration ────────────────────────────────────

DB_FUNCTIONS = {
    'ensembl': query_ensembl,
    'clinvar': query_clinvar,
    'gwas': query_gwas_catalog,
    'dbsnp': query_dbsnp,
    'snpedia': query_snpedia,
    'pharmgkb': query_pharmgkb,
    'gnomad': query_gnomad,
}

# Tier 1 queries all DBs, Tier 2 queries essential DBs only
TIER2_DBS = ['ensembl', 'clinvar', 'gwas', 'snpedia']


def annotate_variant(rsid, genotype, raw_genotype, chrom, pos, tier):
    """Annotate a single variant against relevant databases."""
    dbs_to_query = list(DB_FUNCTIONS.keys()) if tier == 1 else TIER2_DBS

    annotations = {
        'rsid': rsid,
        'genotype': genotype,
        'raw_genotype': raw_genotype,
        'chromosome': chrom,
        'position': pos,
        'tier': tier,
        'databases': {},
    }

    for db_name in dbs_to_query:
        try:
            result = DB_FUNCTIONS[db_name](rsid)
            annotations['databases'][db_name] = result
        except Exception as e:
            annotations['databases'][db_name] = {
                'source': db_name,
                'found': False,
                'error': str(e),
            }

    return annotations


def run_pipeline(prioritized_data):
    """Run the full annotation pipeline with progress reporting."""
    tier1 = prioritized_data.get('tier1', [])
    tier2 = prioritized_data.get('tier2', [])

    all_variants = [(v, 1) for v in tier1] + [(v, 2) for v in tier2]
    total = len(all_variants)

    print(f"Annotating {total} variants ({len(tier1)} tier 1, {len(tier2)} tier 2)...", file=sys.stderr)

    results = []
    db_stats = {db: {'queried': 0, 'found': 0} for db in DB_FUNCTIONS}

    # Process with thread pool for parallelism
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = []
        for snp, tier in all_variants:
            future = executor.submit(
                annotate_variant,
                snp['rsid'], snp['genotype'], snp.get('raw_genotype', ''),
                snp.get('chrom', ''), snp.get('pos'), tier
            )
            futures.append(future)

        for i, future in enumerate(futures):
            try:
                result = future.result(timeout=60)
                results.append(result)

                # Update stats
                for db_name, db_result in result.get('databases', {}).items():
                    db_stats[db_name]['queried'] += 1
                    if db_result.get('found'):
                        db_stats[db_name]['found'] += 1

                # Progress every 25 variants
                if (i + 1) % 25 == 0 or (i + 1) == total:
                    print(f"  Progress: {i + 1}/{total} variants annotated", file=sys.stderr)
            except Exception as e:
                print(f"  Error annotating variant {i}: {e}", file=sys.stderr)

    # Sort by significance: variants with more findings first
    results.sort(key=lambda r: sum(
        1 for db in r.get('databases', {}).values() if db.get('found')
    ), reverse=True)

    output = {
        'total_annotated': len(results),
        'database_stats': db_stats,
        'variants': results,
    }

    return output


def main():
    if len(sys.argv) < 2:
        print(json.dumps({'error': 'Usage: annotate_variants.py <prioritized_json_path>'}))
        sys.exit(1)

    input_path = sys.argv[1]

    if not os.path.isfile(input_path):
        print(json.dumps({'error': f'File not found: {input_path}'}))
        sys.exit(1)

    with open(input_path, 'r') as f:
        prioritized_data = json.load(f)

    output = run_pipeline(prioritized_data)

    output_path = '/tmp/genome_annotated.json'
    with open(output_path, 'w') as f:
        json.dump(output, f)

    # Summary to stdout
    summary = {
        'total_annotated': output['total_annotated'],
        'database_stats': output['database_stats'],
        'output_file': output_path,
    }
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
