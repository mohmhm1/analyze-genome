#!/usr/bin/env python3
"""
Variant prioritization — smart filtering of 23andMe variants.

Tier 1: Known clinically significant / pharmacogenomic (always query all DBs)
Tier 2: Non-reference genotype in well-studied regions (query Ensembl + ClinVar)
Tier 3: Everything else (quick cache check only)

Input: /tmp/genome_parsed.json
Output: /tmp/genome_prioritized.json
"""

import json
import os
import sys

# Tier 1: Curated high-impact variants — always query all 7 databases
# These are well-studied, clinically actionable, or commonly reported
TIER1_RSIDS = {
    # ── ACMG-recommended / high-impact health ──
    'rs429358', 'rs7412',       # APOE — Alzheimer's risk
    'rs334',                     # HBB — Sickle cell
    'rs6025',                    # F5 — Factor V Leiden, clotting
    'rs1801133', 'rs1801131',   # MTHFR — Folate metabolism
    'rs7903146',                 # TCF7L2 — Type 2 diabetes
    'rs9939609',                 # FTO — Obesity
    'rs1799945', 'rs1800562', 'rs1800730',  # HFE — Hemochromatosis
    'rs80357906', 'rs80357713', 'rs28897696',  # BRCA1/2 common variants
    'rs121913529',               # KRAS
    'rs121912651', 'rs121912617',  # TP53
    'rs11571833',                # BRCA2
    'rs1042522',                 # TP53 — Cancer
    'rs1800795',                 # IL6 — Inflammation
    'rs2228570', 'rs731236',    # VDR — Vitamin D receptor
    'rs6265',                    # BDNF — Brain plasticity
    'rs2476601',                 # PTPN22 — Autoimmune
    'rs3087243',                 # CTLA4 — Autoimmune thyroid
    'rs7574865',                 # STAT4 — RA/Lupus
    'rs2187668',                 # HLA-DQA1 — Celiac
    'rs3135388',                 # HLA-DRB1 — Multiple sclerosis

    # ── Cardiovascular ──
    'rs10757274', 'rs2383206',  # 9p21.3 — CAD risk (strongest known locus)
    'rs1333049',                 # 9p21.3 — Heart disease
    'rs10455872', 'rs3798220',  # LPA — Lipoprotein(a), CVD risk
    'rs20455',                   # KIF6 — Statin response
    'rs1801394',                 # MTRR — Homocysteine metabolism
    'rs662',                     # PON1 — Paraoxonase, atherosclerosis
    'rs5186',                    # AGTR1 — Angiotensin receptor, hypertension
    'rs699',                     # AGT — Angiotensinogen, hypertension
    'rs4340',                    # ACE — ACE inhibitor response

    # ── Cancer risk ──
    'rs1799950', 'rs4986850',   # BRCA1 additional
    'rs144848',                  # BRCA2 — N372H
    'rs1800566',                 # NQO1 — Cancer susceptibility
    'rs25487',                   # XRCC1 — DNA repair
    'rs1048943',                 # CYP1A1 — Carcinogen metabolism
    'rs1056836',                 # CYP1B1 — Estrogen metabolism
    'rs4986764',                 # CYP2C8 — Cancer drug metabolism
    'rs1800896',                 # IL10 — Cancer/immune
    'rs1800629',                 # TNF-alpha — Inflammation/cancer
    'rs763110',                  # FASL — Apoptosis/cancer

    # ── Metabolic / Endocrine ──
    'rs1801282',                 # PPARG — T2D meds
    'rs5219',                    # KCNJ11 — Diabetes/sulfonylureas
    'rs13266634',                # SLC30A8 — Zinc transport, T2D
    'rs7578597',                 # THADA — T2D risk
    'rs10811661',                # CDKN2A/B — T2D risk
    'rs8050136',                 # FTO — Additional obesity SNP
    'rs17782313',                # MC4R — Obesity/satiety
    'rs571312',                  # MC4R — BMI
    'rs1801260',                 # CLOCK — Circadian rhythm
    'rs57920786',                # PCSK9 — LDL cholesterol

    # ── Neuropsychiatric ──
    'rs4680',                    # COMT — Dopamine metabolism
    'rs53576',                   # OXTR — Empathy / social behavior
    'rs1800497',                 # DRD2/ANKK1 — Dopamine receptors
    'rs6311',                    # HTR2A — Serotonin receptor
    'rs1800544',                 # ADRA2A — Attention
    'rs1800955',                 # DRD4 — Novelty seeking
    'rs4570625',                 # TPH2 — Serotonin/anxiety
    'rs25531',                   # SLC6A4 — Serotonin transporter (5-HTTLPR)
    'rs6295',                    # HTR1A — Serotonin, depression
    'rs1799913',                 # TPH1 — Tryptophan hydroxylase
    'rs1800532',                 # TPH1 — Serotonin synthesis
    'rs165599',                  # COMT — Anxiety
    'rs4713916',                 # FKBP5 — Stress response/PTSD
    'rs1360780',                 # FKBP5 — Cortisol regulation
    'rs6313',                    # HTR2A — Antidepressant response

    # ── Pharmacogenomics (CPIC genes) ──
    'rs1695',                    # GSTP1
    'rs1799930', 'rs1799931', 'rs1801280',  # NAT2 — Acetylator status
    'rs1042713', 'rs1042714',   # ADRB2 — Asthma meds
    'rs3837091', 'rs12720461',  # DPYD — 5-FU toxicity
    'rs2395029',                 # HLA-B*5701 — Abacavir
    'rs4149056',                 # SLCO1B1 — Statin myopathy
    'rs9923231',                 # VKORC1 — Warfarin dosing
    'rs12248560', 'rs28399504', 'rs41291556',  # CYP2C19
    'rs1065852', 'rs3892097', 'rs5030655',  # CYP2D6
    'rs776746',                  # CYP3A5
    'rs2032582', 'rs1045642',   # ABCB1 — Drug transport
    'rs28371725',                # CYP2D6
    'rs4244285',                 # CYP2C19 — Clopidogrel
    'rs1057910',                 # CYP2C9 — Warfarin
    'rs1799853',                 # CYP2C9*2 — Warfarin/NSAIDs
    'rs28371706',                # CYP2D6*10 — Common in East Asian
    'rs16947',                   # CYP2D6*2 — Ultrarapid metabolizer
    'rs1799971',                 # OPRM1 — Opioid receptor
    'rs762551',                  # CYP1A2 — Caffeine metabolism
    'rs12979860',                # IL28B/IFNL3 — Hep C treatment response
    'rs8175347',                 # UGT1A1 — Gilbert syndrome/irinotecan
    'rs1128503',                 # ABCB1 — Additional drug transport
    'rs2273697',                 # ABCC2 — Drug transport
    'rs4986893',                 # CYP2C19*3 — Loss of function
    'rs28399499',                # CYP2B6 — Efavirenz metabolism

    # ── Traits ──
    'rs12913832',                # HERC2/OCA2 — Eye color
    'rs1426654',                 # SLC24A5 — Skin pigmentation
    'rs1805007', 'rs1805008', 'rs1805009',  # MC1R — Red hair / melanoma
    'rs1815739',                 # ACTN3 — Muscle fiber type
    'rs4988235',                 # LCT — Lactose tolerance
    'rs16891982',                # SLC45A2 — Skin pigmentation
    'rs2228479',                 # MC1R — Red hair
    'rs1393350',                 # TYR — Eye color
    'rs1667394',                 # OCA2 — Hair color
    'rs4778138', 'rs4778241',   # OCA2 — Eye color
    'rs12896399',                # SLC24A4 — Hair/eye color
    'rs12821256',                # KITLG — Blond hair
    'rs1800401',                 # OCA2 — Eye color
    'rs12203592',                # IRF4 — Freckles / sun sensitivity
    'rs1980493',                 # ABCC9 — Sleep duration
    'rs174546', 'rs174547',     # FADS1 — Omega-3 metabolism
    'rs8176719',                 # ABO — Blood type
    'rs1726866', 'rs713598', 'rs10246939',  # TAS2R38 — Bitter taste
    'rs17822931',                # ABCC11 — Earwax type / body odor
    'rs4481887',                 # ALDH2 — Alcohol flush
    'rs671',                     # ALDH2 — Alcohol flush (East Asian)
    'rs1229984',                 # ADH1B — Alcohol metabolism
    'rs2070744',                 # NOS3 — Exercise performance
    'rs1800012',                 # COL1A1 — Bone density / injury risk
    'rs4646994',                 # ACE — Endurance performance
    'rs7495174',                 # OCA2 — Eye color
    'rs2733832',                 # SLC45A2 — Skin color
    'rs4911414',                 # EDN1 — Skin pigmentation
    'rs11803731',                # TCHH — Curly hair
    'rs17646946',                # LRRC15 — Male pattern baldness
    'rs6152',                    # AR — Androgenetic alopecia

    # ── Carrier status (recessive disease) ──
    'rs75961395',                # CFTR — Cystic fibrosis (F508del proxy)
    'rs113993960',               # CFTR — Cystic fibrosis (F508del)
    'rs76151636',                # CFTR — G542X
    'rs1800247',                 # GJB2 — Hearing loss
    'rs80338939',                # GJB2 — Hearing loss (35delG)
    'rs1801131',                 # MTHFR — A1298C
    'rs72558190',                # PAH — Phenylketonuria
    'rs28940579',                # HEXA — Tay-Sachs
    'rs28941770',                # HEXA — Tay-Sachs
    'rs76904798',                # LRRK2 — Parkinson's
    'rs34637584',                # LRRK2 — Parkinson's (G2019S)
    'rs387906309',               # GBA — Gaucher/Parkinson's
    'rs35801418',                # SERPINA1 — Alpha-1 antitrypsin
    'rs28929474',                # SERPINA1 — Alpha-1 antitrypsin (Z allele)
    'rs1800460', 'rs1142345',   # TPMT — Thiopurine metabolism

    # ── Ancestry-informative ──
    'rs3827760',                 # EDAR — Hair thickness (East Asian)
    'rs2814778',                 # ACKR1 — Duffy / malaria resistance
    'rs2395029',                 # HLA — Population differentiation
    'rs4833103',                 # BNC2 — Skin pigmentation
    'rs1545397',                 # OCA2 — Blue eyes
    'rs1800404',                 # OCA2 — Eye/skin color
    'rs6058017',                 # ASIP — Skin/hair pigmentation
    'rs2402130',                 # SLC24A4 — Hair color

    # ── Immune / Infectious disease ──
    'rs333',                     # CCR5-delta32 — HIV resistance
    'rs12252',                   # IFITM3 — Influenza severity
    'rs8099917',                 # IL28B — Hepatitis C clearance
    'rs2569190',                 # CD14 — Innate immunity
    'rs1800896',                 # IL10 — Anti-inflammatory cytokine
    'rs1800629',                 # TNF — Inflammatory response
    'rs3177928',                 # HLA — Immune function
    'rs9264942',                 # HLA-C — HIV viral load
    'rs2395029',                 # HCP5/HLA-B — HIV progression

    # ── Longevity / Aging ──
    'rs2802292',                 # FOXO3 — Longevity
    'rs7762395',                 # FOXO3 — Additional longevity
    'rs2075650',                 # TOMM40/APOE — Aging
    'rs4420638',                 # APOC1/APOE — Longevity
    'rs1042725',                 # HMGA2 — Height
    'rs6060535',                 # TERT — Telomere length

    # ── Additional well-studied GWAS hits ──
    'rs1801275',                 # IL4R — Allergy/asthma
    'rs2066847', 'rs2066844', 'rs2066845',  # NOD2 — Crohn's disease
    'rs1800896',                 # IL10 — Inflammatory bowel disease
    'rs11209026',                # IL23R — Crohn's/psoriasis
    'rs12979860',                # IFNL3 — Hep C treatment
    'rs10830963',                # MTNR1B — Fasting glucose
    'rs1558902',                 # FTO — BMI (additional)
    'rs4402960',                 # IGF2BP2 — T2D
    'rs560887',                  # G6PC2 — Fasting glucose
    'rs174537',                  # FADS1 — Lipid levels
    'rs964184',                  # ZPR1/APOA5 — Triglycerides
    'rs1260326',                 # GCKR — Metabolic traits
    'rs780094',                  # GCKR — Triglycerides
    'rs6511720',                 # LDLR — LDL cholesterol
    'rs12740374',                # CELSR2/SORT1 — LDL cholesterol
    'rs629301',                  # SORT1 — LDL cholesterol
    'rs10889353',                # CETP — HDL cholesterol
    'rs3764261',                 # CETP — HDL cholesterol
    'rs1800588',                 # LIPC — HDL cholesterol
    'rs328',                     # LPL — Triglycerides
    'rs1800775',                 # CETP — Cholesterol
    'rs2228145',                 # IL6R — Inflammation/CVD
    'rs6983267',                 # 8q24 — Colorectal/prostate cancer
    'rs13281615',                # 8q24 — Cancer risk
    'rs1447295',                 # 8q24 — Prostate cancer
    'rs10993994',                # MSMB — Prostate cancer
    'rs17070145',                # KIBRA — Memory
}

# Genes where any variant is worth querying
TIER1_GENES_CHROMOSOMES = {
    # Well-known pharmacogenomic and health genes (chromosome locations)
    # We'll match by position in known gene regions
}

# Reference alleles for common SNPs (GRCh37)
# If user's genotype matches reference homozygous, it's less interesting
REFERENCE_ALLELES = {
    'rs429358': 'T/T',
    'rs7412': 'C/C',
    'rs6025': 'C/C',
    'rs334': 'A/A',
}


MAX_TIER2 = 500  # Cap tier 2 to keep annotation time reasonable


def prioritize(parsed_data):
    """Assign variants to tiers based on clinical/scientific importance."""
    snps = parsed_data.get('snps', [])

    tier1 = []
    tier2_candidates = []
    tier3 = []

    tier1_set = {r.lower() for r in TIER1_RSIDS}

    for snp in snps:
        rsid = snp['rsid'].lower()
        genotype = snp.get('genotype')

        if not genotype:
            continue  # Skip no-calls

        if rsid in tier1_set:
            tier1.append(snp)
        elif is_non_reference(snp):
            tier2_candidates.append(snp)
        else:
            tier3.append(snp)

    # Cap tier 2: prefer lower rsID numbers (older, better studied)
    tier2_candidates.sort(key=lambda s: int(s['rsid'][2:]) if s['rsid'][2:].isdigit() else float('inf'))
    tier2 = tier2_candidates[:MAX_TIER2]
    tier3.extend(tier2_candidates[MAX_TIER2:])

    result = {
        'total_input': len(snps),
        'tier1_count': len(tier1),
        'tier2_count': len(tier2),
        'tier3_count': len(tier3),
        'total_heterozygous': len(tier2_candidates) + len(tier2),
        'tier1': tier1,  # Always query all 7 DBs
        'tier2': tier2,  # Query Ensembl + ClinVar + GWAS + SNPedia
        'tier3': tier3,  # Cache check only
    }

    return result


def is_non_reference(snp):
    """Check if genotype is likely non-reference (heterozygous = always non-ref)."""
    genotype = snp.get('genotype', '')
    if '/' not in genotype:
        return False
    alleles = genotype.split('/')
    # Heterozygous is always non-reference
    if alleles[0] != alleles[1]:
        return True
    # Check known reference alleles
    rsid = snp['rsid'].lower()
    if rsid in REFERENCE_ALLELES:
        return genotype != REFERENCE_ALLELES[rsid]
    # Unknown homozygous — likely reference, send to tier 3
    return False


def main():
    if len(sys.argv) < 2:
        print(json.dumps({'error': 'Usage: prioritize_variants.py <parsed_json_path>'}))
        sys.exit(1)

    input_path = sys.argv[1]

    if not os.path.isfile(input_path):
        print(json.dumps({'error': f'File not found: {input_path}'}))
        sys.exit(1)

    with open(input_path, 'r') as f:
        parsed_data = json.load(f)

    result = prioritize(parsed_data)

    output_path = '/tmp/genome_prioritized.json'
    with open(output_path, 'w') as f:
        json.dump(result, f)

    # Summary to stdout
    summary = {
        'total_input': result['total_input'],
        'tier1_count': result['tier1_count'],
        'tier2_count': result['tier2_count'],
        'tier3_count': result['tier3_count'],
        'total_to_query': result['tier1_count'] + result['tier2_count'],
        'output_file': output_path,
    }
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
