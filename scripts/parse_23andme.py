#!/usr/bin/env python3
"""
Genetic test raw data parser.
Supports 23andMe (v3, v4, v5, GSA) and AncestryDNA files.

Input: path to raw data .txt file
Output: JSON summary to stdout, parsed data to /tmp/genome_parsed.json
"""

import json
import re
import sys
import os
from collections import Counter

VALID_RSID = re.compile(r'^rs\d+$', re.IGNORECASE)
VALID_GENOTYPE = re.compile(r'^[ACGT]{1,2}$', re.IGNORECASE)
VALID_INTERNAL = re.compile(r'^i\d+$', re.IGNORECASE)
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB


def normalize_genotype(raw: str) -> str:
    """Normalize genotype to sorted allele pair: AG → A/G, AA → A/A, -- → None"""
    if not raw or raw == '--' or raw == '..':
        return None
    raw = raw.upper().strip()
    if len(raw) == 1:
        return f"{raw}/{raw}"
    alleles = sorted([raw[0], raw[1]])
    return f"{alleles[0]}/{alleles[1]}"


def detect_chip_version(header_lines: list) -> str:
    """Detect 23andMe chip version from header comments."""
    header_text = '\n'.join(header_lines).lower()
    if 'build 37' in header_text or 'annotation release 104' in header_text:
        return 'v4/v5 (GRCh37)'
    if 'build 36' in header_text:
        return 'v3 (GRCh36)'
    if 'build 38' in header_text or 'grch38' in header_text:
        return 'GSA (GRCh38)'
    return 'unknown'


def detect_file_format(filepath: str) -> str:
    """Detect whether the file is 23andMe or AncestryDNA format."""
    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith('#'):
                if '23andme' in line.lower():
                    return '23andme'
                if 'ancestrydna' in line.lower() or 'ancestry' in line.lower():
                    return 'ancestry'
                continue
            # AncestryDNA header row: rsid  chromosome  position  allele1  allele2
            lower = line.lower()
            if 'allele1' in lower and 'allele2' in lower:
                return 'ancestry'
            # 23andMe data: 4 columns (rsid, chrom, pos, genotype)
            parts = line.split('\t')
            if len(parts) == 5 and parts[3].strip() in 'ACGT0' and parts[4].strip() in 'ACGT0':
                return 'ancestry'
            if len(parts) == 4:
                return '23andme'
            break
    return '23andme'  # default


def parse_ancestry(filepath: str) -> dict:
    """Parse an AncestryDNA raw data file.
    Format: rsid\tchromosome\tposition\tallele1\tallele2
    """
    file_size = os.path.getsize(filepath)
    header_lines = []
    snps = []
    chromosomes = Counter()
    no_calls = 0
    internal_ids = 0
    header_row_seen = False

    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith('#'):
                header_lines.append(line)
                continue
            # Skip the column header row
            if not header_row_seen and 'rsid' in line.lower():
                header_row_seen = True
                continue

            parts = line.split('\t')
            if len(parts) < 5:
                continue

            rsid_raw = parts[0].strip()
            chrom = parts[1].strip()
            position = parts[2].strip()
            allele1 = parts[3].strip().upper()
            allele2 = parts[4].strip().upper()

            if VALID_INTERNAL.match(rsid_raw):
                internal_ids += 1
                continue
            if not VALID_RSID.match(rsid_raw):
                continue

            # AncestryDNA uses "0" for no-calls
            if allele1 == '0' or allele2 == '0':
                no_calls += 1
                continue

            genotype_raw = allele1 + allele2
            genotype = normalize_genotype(genotype_raw)
            if genotype is None:
                no_calls += 1
                continue

            chromosomes[chrom] += 1
            try:
                pos = int(position)
            except (ValueError, TypeError):
                pos = None

            snps.append({
                'rsid': rsid_raw.lower(),
                'chrom': chrom,
                'pos': pos,
                'genotype': genotype,
                'raw_genotype': genotype_raw,
            })

    if len(snps) < 100:
        raise ValueError(
            f"Only {len(snps)} valid rsID SNPs found (expected 100+). "
            "This may not be a valid AncestryDNA file."
        )

    return {
        'file': os.path.basename(filepath),
        'file_size_mb': round(file_size / 1024 / 1024, 1),
        'source': 'AncestryDNA',
        'is_23andme_header': False,
        'chip_version': 'AncestryDNA (GRCh37)',
        'total_rsid_snps': len(snps),
        'internal_ids_skipped': internal_ids,
        'no_calls': no_calls,
        'chromosomes': dict(sorted(chromosomes.items(), key=lambda x: (
            int(x[0]) if x[0].isdigit() else 100 + ord(x[0][0])
        ))),
        'snps': snps,
    }


def parse_file(filepath: str) -> dict:
    """Parse a genetic test raw data file (23andMe or AncestryDNA)."""
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")

    file_size = os.path.getsize(filepath)
    if file_size > MAX_FILE_SIZE:
        raise ValueError(f"File too large: {file_size / 1024 / 1024:.1f}MB (max 100MB)")
    if file_size == 0:
        raise ValueError("File is empty")

    file_format = detect_file_format(filepath)

    if file_format == 'ancestry':
        return parse_ancestry(filepath)

    # 23andMe parsing
    header_lines = []
    snps = []
    chromosomes = Counter()
    no_calls = 0
    internal_ids = 0
    is_23andme = False

    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        for line_num, raw_line in enumerate(f, 1):
            line = raw_line.strip()
            if not line:
                continue

            # Header lines
            if line.startswith('#'):
                header_lines.append(line)
                if '23andme' in line.lower():
                    is_23andme = True
                continue

            parts = line.split('\t')
            if len(parts) < 4:
                continue

            rsid_raw, chrom, position, genotype_raw = parts[0], parts[1], parts[2], parts[3]

            # Count internal IDs but don't include them
            if VALID_INTERNAL.match(rsid_raw):
                internal_ids += 1
                continue

            if not VALID_RSID.match(rsid_raw):
                continue

            genotype = normalize_genotype(genotype_raw.strip())
            if genotype is None:
                no_calls += 1
                continue

            if not VALID_GENOTYPE.match(genotype_raw.strip()) and genotype_raw.strip() not in ('--', '..'):
                continue

            chrom = chrom.strip()
            chromosomes[chrom] += 1

            try:
                pos = int(position.strip())
            except (ValueError, TypeError):
                pos = None

            snps.append({
                'rsid': rsid_raw.lower(),
                'chrom': chrom,
                'pos': pos,
                'genotype': genotype,
                'raw_genotype': genotype_raw.strip().upper(),
            })

    if len(snps) < 100:
        raise ValueError(
            f"Only {len(snps)} valid rsID SNPs found (expected 100+). "
            "This may not be a valid 23andMe file."
        )

    chip_version = detect_chip_version(header_lines)

    result = {
        'file': os.path.basename(filepath),
        'file_size_mb': round(file_size / 1024 / 1024, 1),
        'source': '23andMe',
        'is_23andme_header': is_23andme,
        'chip_version': chip_version,
        'total_rsid_snps': len(snps),
        'internal_ids_skipped': internal_ids,
        'no_calls': no_calls,
        'chromosomes': dict(sorted(chromosomes.items(), key=lambda x: (
            int(x[0]) if x[0].isdigit() else 100 + ord(x[0][0])
        ))),
        'snps': snps,
    }

    return result


def main():
    if len(sys.argv) < 2:
        print(json.dumps({'error': 'Usage: parse_23andme.py <filepath>'}))
        sys.exit(1)

    filepath = sys.argv[1]

    try:
        result = parse_file(filepath)
    except (FileNotFoundError, ValueError) as e:
        print(json.dumps({'error': str(e)}))
        sys.exit(1)

    # Write full parsed data to temp file
    output_path = '/tmp/genome_parsed.json'
    with open(output_path, 'w') as f:
        json.dump(result, f)

    # Print summary to stdout (without the massive snps array)
    summary = {k: v for k, v in result.items() if k != 'snps'}
    summary['output_file'] = output_path
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
