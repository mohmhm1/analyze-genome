#!/usr/bin/env python3
"""
Variant interpretation — generate plain-English summaries from annotations.

Takes annotated variant data from 7 databases and produces human-readable
interpretations with proper medical guardrails.

Input: /tmp/genome_annotated.json
Output: /tmp/genome_interpreted.json

Categories: Health Risk, Pharmacogenomics, Trait, Ancestry, Carrier Status
Significance: Critical, High, Moderate, Low
"""

import json
import os
import sys

# ─── Genotype interpretation knowledge base ──────────────────────

VARIANT_KNOWLEDGE = {
    # APOE — Alzheimer's risk
    'rs429358': {
        'gene': 'APOE',
        'category': 'health',
        'context': "APOE gene, which affects cholesterol transport and Alzheimer's disease risk",
        'genotypes': {
            'C/C': {'meaning': 'Carries the ε4 allele', 'significance': 'high',
                     'interpretation': 'This genotype includes the APOE ε4 allele, which research has associated with an increased risk of late-onset Alzheimer\'s disease. The ε4 allele is also linked to higher LDL cholesterol levels. However, carrying this allele does not mean a person will develop Alzheimer\'s — many other genetic and lifestyle factors play a role.'},
            'C/T': {'meaning': 'One copy of ε4 allele', 'significance': 'moderate',
                     'interpretation': 'This genotype carries one copy of the APOE ε4 allele. Research suggests a moderately increased risk of late-onset Alzheimer\'s disease compared to non-carriers, though most people with this genotype never develop the condition.'},
            'T/T': {'meaning': 'No ε4 allele (common genotype)', 'significance': 'low',
                     'interpretation': 'This is the most common APOE genotype and is not associated with increased Alzheimer\'s risk through this variant.'},
        },
    },
    'rs7412': {
        'gene': 'APOE',
        'category': 'health',
        'context': "APOE gene — together with rs429358, determines APOE isoform (ε2/ε3/ε4)",
        'genotypes': {
            'C/T': {'meaning': 'Carries one ε2 allele', 'significance': 'moderate',
                     'interpretation': 'This genotype includes the APOE ε2 allele, which research has associated with a somewhat reduced risk of Alzheimer\'s disease. However, ε2 carriers may have a slightly higher risk of type III hyperlipoproteinemia.'},
            'T/T': {'meaning': 'Homozygous ε2', 'significance': 'moderate',
                     'interpretation': 'Homozygous for the APOE ε2 allele. Research associates this with a reduced risk of Alzheimer\'s disease but a potential increased risk for type III hyperlipoproteinemia, a lipid disorder.'},
            'C/C': {'meaning': 'No ε2 allele (common genotype)', 'significance': 'low',
                     'interpretation': 'Common genotype — no APOE ε2 allele detected at this position.'},
        },
    },
    # Factor V Leiden — clotting
    # F5 gene is on MINUS strand. FVL = coding G>A = plus strand C>T
    # On 23andMe (plus strand): C=normal, T=FVL
    # Note: GRCh37 ref=T (ref genome carries risk allele at this position)
    'rs6025': {
        'gene': 'F5',
        'category': 'health',
        'context': "Factor V gene — affects blood clotting",
        'genotypes': {
            'C/T': {'meaning': 'Heterozygous Factor V Leiden carrier', 'significance': 'high',
                     'interpretation': 'Carrier of one copy of the Factor V Leiden mutation. Research associates this with a 3-8x increased risk of venous thromboembolism (blood clots). This is particularly relevant before surgeries, during pregnancy, or when considering hormonal contraceptives. Discussing this finding with a healthcare provider is recommended.'},
            'T/T': {'meaning': 'Homozygous Factor V Leiden', 'significance': 'critical',
                     'interpretation': 'Homozygous for the Factor V Leiden mutation. Research associates this with a significantly increased risk (up to 80x) of venous thromboembolism. This is a clinically significant finding that should be discussed with a healthcare provider, especially regarding anticoagulant therapy, surgery planning, and contraceptive choices.'},
            'C/C': {'meaning': 'No Factor V Leiden mutation', 'significance': 'low',
                     'interpretation': 'No Factor V Leiden mutation detected. Normal clotting factor V function expected.'},
        },
    },
    # Sickle cell (GRCh37 ref=T, risk allele=A)
    'rs334': {
        'gene': 'HBB',
        'category': 'carrier',
        'context': "Beta-globin gene — affects hemoglobin and red blood cells",
        'genotypes': {
            'A/T': {'meaning': 'Sickle cell trait carrier', 'significance': 'high',
                     'interpretation': 'Carrier of one copy of the sickle cell variant (sickle cell trait). This generally does not cause sickle cell disease symptoms but is relevant for family planning — if both parents carry one copy, each child has a 25% chance of having sickle cell disease. This also confers some protection against malaria.'},
            'A/A': {'meaning': 'Sickle cell disease genotype', 'significance': 'critical',
                     'interpretation': 'Homozygous for the sickle cell variant. This genotype is associated with sickle cell disease. This is a significant finding that should be confirmed with clinical testing and discussed with a healthcare provider.'},
            'T/T': {'meaning': 'No sickle cell variant', 'significance': 'low',
                     'interpretation': 'No sickle cell variant detected at this position.'},
        },
    },
    # MTHFR
    'rs1801133': {
        'gene': 'MTHFR',
        'category': 'health',
        'context': "MTHFR gene — affects folate metabolism and homocysteine levels",
        'genotypes': {
            'A/G': {'meaning': 'One reduced-function copy (C677T heterozygous)', 'significance': 'moderate',
                     'interpretation': 'Carries one copy of the MTHFR C677T variant, which may result in moderately reduced enzyme activity (~65% of normal). Research suggests this may slightly affect folate metabolism. Adequate folate intake through diet or supplementation is generally recommended.'},
            'A/A': {'meaning': 'Two reduced-function copies (C677T homozygous)', 'significance': 'high',
                     'interpretation': 'Homozygous for MTHFR C677T. Research associates this with approximately 30% of normal enzyme activity and potentially elevated homocysteine levels. Adequate folate intake is particularly important. Discussing this with a healthcare provider may be worthwhile, especially during pregnancy planning.'},
            'G/G': {'meaning': 'Normal MTHFR function', 'significance': 'low',
                     'interpretation': 'Normal MTHFR enzyme activity expected at this position.'},
        },
    },
    # TCF7L2 — Type 2 diabetes
    'rs7903146': {
        'gene': 'TCF7L2',
        'category': 'health',
        'context': "TCF7L2 gene — one of the strongest genetic risk factors for type 2 diabetes",
        'genotypes': {
            'C/T': {'meaning': 'One risk allele', 'significance': 'moderate',
                     'interpretation': 'Carries one copy of the T allele at TCF7L2, one of the most well-established genetic risk factors for type 2 diabetes. Research suggests approximately 1.4x increased risk compared to non-carriers. Lifestyle factors like diet and exercise significantly modify this genetic risk.'},
            'T/T': {'meaning': 'Two risk alleles', 'significance': 'high',
                     'interpretation': 'Homozygous for the TCF7L2 risk allele, associated with approximately 2x increased risk of type 2 diabetes in research studies. This is among the strongest known common genetic risk factors for T2D. However, lifestyle modifications can substantially reduce this risk.'},
            'C/C': {'meaning': 'No risk alleles', 'significance': 'low',
                     'interpretation': 'No TCF7L2 risk allele detected. This variant does not contribute to type 2 diabetes risk.'},
        },
    },
    # CYP2C19 — Clopidogrel metabolism
    'rs4244285': {
        'gene': 'CYP2C19',
        'category': 'pharmacogenomics',
        'context': "CYP2C19 enzyme — metabolizes several important medications including clopidogrel (Plavix), some antidepressants, and proton pump inhibitors",
        'genotypes': {
            'A/G': {'meaning': 'Intermediate metabolizer', 'significance': 'high',
                     'interpretation': 'Carries one reduced-function CYP2C19 allele (*2). This may affect how the body processes medications like clopidogrel (Plavix), certain antidepressants (escitalopram, sertraline), and proton pump inhibitors. An intermediate metabolizer status means clopidogrel may be less effective. Discussing this with a prescribing physician or pharmacist is recommended.'},
            'A/A': {'meaning': 'Poor metabolizer', 'significance': 'critical',
                     'interpretation': 'Homozygous for the CYP2C19*2 loss-of-function allele. This is classified as a poor metabolizer, which significantly affects clopidogrel (Plavix) activation — alternative antiplatelet therapy may be needed. Also affects metabolism of certain antidepressants and proton pump inhibitors. This is a clinically actionable pharmacogenomic finding.'},
            'G/G': {'meaning': 'Normal metabolizer', 'significance': 'low',
                     'interpretation': 'Normal CYP2C19 function expected. Standard drug metabolism for medications processed by this enzyme.'},
        },
    },
    # VKORC1 — Warfarin dosing
    'rs9923231': {
        'gene': 'VKORC1',
        'category': 'pharmacogenomics',
        'context': "VKORC1 gene — key target of warfarin (blood thinner)",
        'genotypes': {
            'C/T': {'meaning': 'Intermediate warfarin sensitivity', 'significance': 'moderate',
                     'interpretation': 'Intermediate sensitivity to warfarin. If warfarin is ever prescribed, this genotype suggests a moderate dose may be appropriate. Pharmacogenomic-guided dosing can help achieve therapeutic levels more quickly and safely.'},
            'T/T': {'meaning': 'High warfarin sensitivity', 'significance': 'high',
                     'interpretation': 'Associated with high sensitivity to warfarin. If warfarin is ever prescribed, a lower starting dose may be needed to avoid bleeding complications. This is a well-established pharmacogenomic finding recognized by the FDA.'},
            'C/C': {'meaning': 'Normal warfarin sensitivity', 'significance': 'low',
                     'interpretation': 'Normal warfarin sensitivity expected. Standard dosing would typically apply if warfarin is prescribed.'},
        },
    },
    # SLCO1B1 — Statin myopathy
    'rs4149056': {
        'gene': 'SLCO1B1',
        'category': 'pharmacogenomics',
        'context': "SLCO1B1 gene — affects statin drug transport and muscle side effects",
        'genotypes': {
            'C/T': {'meaning': 'Increased risk of statin side effects', 'significance': 'moderate',
                     'interpretation': 'Carries one copy of the SLCO1B1*5 allele. Research associates this with an increased risk of muscle pain (myopathy) when taking simvastatin, particularly at higher doses. If statins are needed, discussing alternative statins or adjusted dosing with a healthcare provider is recommended.'},
            'C/C': {'meaning': 'High risk of statin myopathy', 'significance': 'high',
                     'interpretation': 'Homozygous for SLCO1B1*5. Research associates this with a significantly increased risk of statin-induced myopathy, especially with simvastatin. Alternative statins (rosuvastatin, pravastatin) or lower doses may be recommended. This is a clinically actionable pharmacogenomic finding.'},
            'T/T': {'meaning': 'Normal statin transport', 'significance': 'low',
                     'interpretation': 'Normal SLCO1B1 function. No increased risk of statin-related muscle side effects from this variant.'},
        },
    },
    # CYP2D6 — Many drug metabolism
    'rs3892097': {
        'gene': 'CYP2D6',
        'category': 'pharmacogenomics',
        'context': "CYP2D6 enzyme — metabolizes ~25% of all prescription drugs including codeine, tamoxifen, and many antidepressants",
        'genotypes': {
            'C/T': {'meaning': 'Intermediate metabolizer', 'significance': 'high',
                     'interpretation': 'Carries one reduced-function CYP2D6 allele (*4). This may affect metabolism of many common medications including codeine (reduced pain relief), tamoxifen (reduced effectiveness), and certain antidepressants. Discussing with a pharmacist or prescriber when starting new medications is recommended.'},
            'T/T': {'meaning': 'Poor metabolizer', 'significance': 'critical',
                     'interpretation': 'Homozygous for CYP2D6*4 (poor metabolizer). This significantly affects ~25% of prescription drug metabolism. Codeine will be ineffective for pain relief, tamoxifen may have reduced effectiveness, and many antidepressants may need dose adjustments. This is a highly actionable pharmacogenomic finding.'},
            'C/C': {'meaning': 'Normal metabolizer', 'significance': 'low',
                     'interpretation': 'Normal CYP2D6 function at this position. Standard drug metabolism expected.'},
        },
    },
    # CYP1A2 — Caffeine metabolism
    'rs762551': {
        'gene': 'CYP1A2',
        'category': 'pharmacogenomics',
        'context': "CYP1A2 enzyme — primary caffeine metabolizer",
        'genotypes': {
            'A/A': {'meaning': 'Fast caffeine metabolizer', 'significance': 'low',
                     'interpretation': 'Fast caffeine metabolizer. The body processes caffeine more quickly, which research suggests may mean coffee consumption is associated with a reduced risk of heart attack. Caffeine effects tend to wear off faster.'},
            'A/C': {'meaning': 'Moderate caffeine metabolizer', 'significance': 'low',
                     'interpretation': 'Moderate caffeine metabolizer. Caffeine is processed at a normal rate. Moderate coffee consumption is generally well-tolerated.'},
            'C/C': {'meaning': 'Slow caffeine metabolizer', 'significance': 'moderate',
                     'interpretation': 'Slow caffeine metabolizer. The body processes caffeine more slowly, meaning its effects last longer. Research suggests slow metabolizers who drink more than 2-3 cups of coffee daily may have a slightly elevated cardiovascular risk. Moderating caffeine intake may be beneficial.'},
        },
    },
    # COMT — Dopamine
    'rs4680': {
        'gene': 'COMT',
        'category': 'traits',
        'context': "COMT enzyme — breaks down dopamine, affecting cognition and stress response",
        'genotypes': {
            'A/A': {'meaning': 'Worrier type (Met/Met) — higher dopamine', 'significance': 'moderate',
                     'interpretation': 'Homozygous Met (low COMT activity). Research associates this with higher prefrontal cortex dopamine levels, which may enhance working memory and attention to detail under low-stress conditions, but potentially increased anxiety sensitivity under stress. Sometimes called the "worrier" genotype.'},
            'A/G': {'meaning': 'Mixed type (Val/Met) — balanced dopamine', 'significance': 'low',
                     'interpretation': 'Heterozygous Val/Met, associated with intermediate COMT activity and dopamine levels. This may provide a balance between stress resilience and cognitive performance.'},
            'G/G': {'meaning': 'Warrior type (Val/Val) — lower dopamine', 'significance': 'moderate',
                     'interpretation': 'Homozygous Val (high COMT activity). Research associates this with lower prefrontal dopamine levels, potentially leading to better stress resilience and performance under pressure, though possibly reduced baseline working memory. Sometimes called the "warrior" genotype.'},
        },
    },
    # ACTN3 — Muscle fiber type (GRCh37 ref=T=577X stop codon, C=577R functional)
    'rs1815739': {
        'gene': 'ACTN3',
        'category': 'traits',
        'context': "ACTN3 gene — affects muscle fiber composition and athletic performance",
        'genotypes': {
            'C/C': {'meaning': 'Sprint/power muscle fibers (R/R)', 'significance': 'low',
                     'interpretation': 'Produces functional alpha-actinin-3 protein in fast-twitch muscle fibers. Research associates this with advantages in sprint and power-based activities. This genotype is more common in elite sprinters and power athletes.'},
            'C/T': {'meaning': 'Mixed muscle fiber type (R/X)', 'significance': 'low',
                     'interpretation': 'One functional and one non-functional ACTN3 copy. This mixed genotype is associated with versatility across both power and endurance activities.'},
            'T/T': {'meaning': 'Endurance muscle fibers (X/X)', 'significance': 'low',
                     'interpretation': 'No functional alpha-actinin-3 produced (common in ~18% of the global population). Research associates this with advantages in endurance activities. This genotype is more common in elite endurance athletes.'},
        },
    },
    # LCT — Lactose tolerance (GRCh37 ref=G=ancestral/non-persistent, A=derived/persistent)
    # 23andMe may report as G/A on plus strand OR as C/T on complement strand depending on chip
    'rs4988235': {
        'gene': 'LCT/MCM6',
        'category': 'traits',
        'context': "MCM6 gene regulatory region — controls lactase persistence (ability to digest milk in adulthood)",
        'genotypes': {
            # Plus strand (GRCh37) genotypes
            'A/G': {'meaning': 'Lactose tolerant (one persistence allele)', 'significance': 'low',
                     'interpretation': 'Carries one lactase persistence allele. Likely able to digest lactose (milk sugar) into adulthood without difficulty. This trait evolved in populations with a history of dairy farming.'},
            'A/A': {'meaning': 'Lactose tolerant (two persistence alleles)', 'significance': 'low',
                     'interpretation': 'Homozygous for lactase persistence. Able to digest lactose into adulthood. This is common in populations with Northern European ancestry.'},
            'G/G': {'meaning': 'Likely lactose intolerant', 'significance': 'moderate',
                     'interpretation': 'No lactase persistence allele detected. Research suggests lactase production likely decreases in adulthood, which may lead to lactose intolerance symptoms (bloating, gas, discomfort) when consuming dairy products. Lactose-free alternatives or lactase supplements may help.'},
            # Complement strand genotypes (some chips report C/T instead of G/A)
            'C/T': {'meaning': 'Lactose tolerant (one persistence allele)', 'significance': 'low',
                     'interpretation': 'Carries one lactase persistence allele. Likely able to digest lactose (milk sugar) into adulthood without difficulty. This trait evolved in populations with a history of dairy farming.'},
            'T/T': {'meaning': 'Lactose tolerant (two persistence alleles)', 'significance': 'low',
                     'interpretation': 'Homozygous for lactase persistence. Able to digest lactose into adulthood. This is common in populations with Northern European ancestry.'},
            'C/C': {'meaning': 'Likely lactose intolerant', 'significance': 'moderate',
                     'interpretation': 'No lactase persistence allele detected. Research suggests lactase production likely decreases in adulthood, which may lead to lactose intolerance symptoms (bloating, gas, discomfort) when consuming dairy products. Lactose-free alternatives or lactase supplements may help.'},
        },
    },
    # BDNF — Brain plasticity
    'rs6265': {
        'gene': 'BDNF',
        'category': 'traits',
        'context': "BDNF gene — brain-derived neurotrophic factor, important for learning, memory, and brain plasticity",
        'genotypes': {
            'C/T': {'meaning': 'One Val66Met allele — reduced BDNF secretion', 'significance': 'moderate',
                     'interpretation': 'Carries one copy of the BDNF Val66Met variant. Research associates this with subtly altered activity-dependent BDNF secretion, which may affect memory formation and stress response. Regular exercise has been shown to boost BDNF levels regardless of genotype.'},
            'T/T': {'meaning': 'Homozygous Val66Met — reduced BDNF secretion', 'significance': 'moderate',
                     'interpretation': 'Homozygous for BDNF Val66Met. Research associates this with reduced activity-dependent BDNF secretion, potentially affecting memory and increasing susceptibility to stress-related mood disorders. Regular aerobic exercise is particularly beneficial as it increases BDNF levels.'},
            'C/C': {'meaning': 'Normal BDNF secretion', 'significance': 'low',
                     'interpretation': 'Normal BDNF Val66 genotype. Standard activity-dependent BDNF secretion expected.'},
        },
    },
    # Eye color
    'rs12913832': {
        'gene': 'HERC2/OCA2',
        'category': 'traits',
        'context': "HERC2 gene — strongest genetic determinant of eye color",
        'genotypes': {
            'A/A': {'meaning': 'Likely brown eyes', 'significance': 'low',
                     'interpretation': 'Homozygous for the allele most strongly associated with brown eye color. This is the most common genotype worldwide.'},
            'A/G': {'meaning': 'Likely brown or hazel eyes', 'significance': 'low',
                     'interpretation': 'Heterozygous — typically associated with brown or hazel eye color, though green is also possible depending on other genetic variants.'},
            'G/G': {'meaning': 'Likely blue eyes', 'significance': 'low',
                     'interpretation': 'Homozygous for the allele strongly associated with blue eye color. This variant explains the majority of blue vs. brown eye color variation in European populations.'},
        },
    },
    # Skin pigmentation
    'rs1426654': {
        'gene': 'SLC24A5',
        'category': 'ancestry',
        'context': "SLC24A5 gene — major determinant of skin pigmentation differences between populations",
        'genotypes': {
            'A/A': {'meaning': 'Light skin pigmentation allele', 'significance': 'low',
                     'interpretation': 'Homozygous for the derived allele associated with lighter skin pigmentation. This variant is nearly fixed in European populations and was a key adaptation to lower UV environments.'},
            'A/G': {'meaning': 'Mixed pigmentation alleles', 'significance': 'low',
                     'interpretation': 'Heterozygous — carries both the ancestral and derived skin pigmentation alleles, suggesting mixed ancestry at this locus.'},
            'G/G': {'meaning': 'Ancestral pigmentation allele', 'significance': 'low',
                     'interpretation': 'Homozygous for the ancestral allele, associated with darker skin pigmentation. This is the most common genotype globally.'},
        },
    },
    # EDAR — Hair thickness
    'rs3827760': {
        'gene': 'EDAR',
        'category': 'ancestry',
        'context': "EDAR gene — affects hair thickness, sweat gland density, and tooth morphology",
        'genotypes': {
            'A/A': {'meaning': 'Thicker hair variant (East Asian common)', 'significance': 'low',
                     'interpretation': 'Homozygous for the derived EDAR allele, associated with thicker hair shafts, increased sweat gland density, and shovel-shaped incisors. This variant is very common in East Asian and Native American populations.'},
            'A/G': {'meaning': 'Heterozygous — intermediate hair thickness', 'significance': 'low',
                     'interpretation': 'One copy of the derived EDAR allele. May have intermediate hair thickness compared to homozygous individuals.'},
            'G/G': {'meaning': 'Ancestral hair type', 'significance': 'low',
                     'interpretation': 'Ancestral EDAR genotype, common in European and African populations. Associated with typical (non-thickened) hair shafts.'},
        },
    },
    # Duffy antigen — malaria resistance / ancestry
    'rs2814778': {
        'gene': 'ACKR1 (Duffy)',
        'category': 'ancestry',
        'context': "Duffy blood group antigen — also the receptor for Plasmodium vivax malaria",
        'genotypes': {
            'C/C': {'meaning': 'Duffy-negative (malaria resistant)', 'significance': 'moderate',
                     'interpretation': 'Homozygous Duffy-negative. This provides near-complete resistance to Plasmodium vivax malaria. This genotype is found in approximately 95% of sub-Saharan African populations and is a strong ancestry-informative marker.'},
            'C/T': {'meaning': 'Duffy heterozygous', 'significance': 'low',
                     'interpretation': 'Heterozygous for the Duffy antigen. Partial expression of the Duffy receptor, with some reduced susceptibility to P. vivax malaria.'},
            'T/T': {'meaning': 'Duffy-positive', 'significance': 'low',
                     'interpretation': 'Duffy-positive genotype. The Duffy receptor is expressed on red blood cells. This is the most common genotype outside of sub-Saharan Africa.'},
        },
    },
    # Blood type
    'rs8176719': {
        'gene': 'ABO',
        'category': 'traits',
        'context': "ABO gene — determines ABO blood type",
        'genotypes': {
            '-/T': {'meaning': 'Blood type O carrier', 'significance': 'low',
                     'interpretation': 'Carries the O allele deletion. Blood type is likely O (if homozygous) or A/B (if heterozygous with an A or B allele at other positions). Blood type O is associated with slightly lower risk of cardiovascular disease but higher risk of certain bleeding disorders.'},
        },
    },
    # MC1R — Red hair / melanoma
    'rs1805007': {
        'gene': 'MC1R',
        'category': 'traits',
        'context': "MC1R gene — controls hair/skin pigmentation and melanoma risk",
        'genotypes': {
            'C/T': {'meaning': 'One red hair/fair skin allele', 'significance': 'moderate',
                     'interpretation': 'Carries one MC1R variant allele associated with red hair, fair skin, and freckles. Even without red hair, this variant is associated with increased sun sensitivity and a moderately elevated risk of melanoma. Sun protection is recommended.'},
            'T/T': {'meaning': 'Two red hair/fair skin alleles', 'significance': 'moderate',
                     'interpretation': 'Homozygous for an MC1R variant strongly associated with red hair, very fair skin, and freckles. This genotype is also associated with an increased risk of melanoma regardless of sun exposure. Regular skin checks and diligent sun protection are recommended.'},
            'C/C': {'meaning': 'No variant at this position', 'significance': 'low',
                     'interpretation': 'No MC1R variant detected at this position. Other MC1R positions may still affect pigmentation.'},
        },
    },
    # OPRM1 — Opioid receptor
    'rs1799971': {
        'gene': 'OPRM1',
        'category': 'pharmacogenomics',
        'context': "OPRM1 gene — encodes the mu-opioid receptor, the primary target of opioid pain medications",
        'genotypes': {
            'A/G': {'meaning': 'Altered opioid sensitivity', 'significance': 'moderate',
                     'interpretation': 'Carries one copy of the A118G variant. Research suggests this may affect sensitivity to opioid pain medications — some studies indicate reduced pain relief from standard opioid doses, and potentially different risk profiles for opioid dependence. Relevant when opioid pain management is being considered.'},
            'G/G': {'meaning': 'Reduced opioid receptor binding', 'significance': 'high',
                     'interpretation': 'Homozygous A118G. Research associates this with altered mu-opioid receptor expression, potentially requiring higher opioid doses for pain management. Also associated with different alcohol and stress responses. This is a pharmacogenomically relevant finding.'},
            'A/A': {'meaning': 'Normal opioid receptor', 'significance': 'low',
                     'interpretation': 'Normal mu-opioid receptor function expected. Standard response to opioid medications anticipated.'},
        },
    },
    # OXTR — Social behavior
    'rs53576': {
        'gene': 'OXTR',
        'category': 'traits',
        'context': "Oxytocin receptor gene — affects social bonding, empathy, and stress response",
        'genotypes': {
            'A/A': {'meaning': 'Lower empathy/social sensitivity variant', 'significance': 'low',
                     'interpretation': 'Homozygous for the A allele. Some research has associated this genotype with lower empathy scores and reduced social sensitivity, though the effect sizes are small and heavily influenced by environment and experience.'},
            'A/G': {'meaning': 'Intermediate social sensitivity', 'significance': 'low',
                     'interpretation': 'Heterozygous oxytocin receptor genotype. Intermediate social sensitivity suggested by some research, though environmental factors play a much larger role.'},
            'G/G': {'meaning': 'Higher empathy/social sensitivity variant', 'significance': 'low',
                     'interpretation': 'Research has associated this genotype with slightly higher empathy and social sensitivity, though the effect is modest and heavily modulated by life experiences and environment.'},
        },
    },
    # FTO — Obesity
    'rs9939609': {
        'gene': 'FTO',
        'category': 'health',
        'context': "FTO gene — the most well-studied obesity-associated gene",
        'genotypes': {
            'A/A': {'meaning': 'Two obesity risk alleles', 'significance': 'moderate',
                     'interpretation': 'Homozygous for the FTO risk allele, associated with an average of 3-4 kg higher body weight in research studies. However, this genetic predisposition can be substantially offset by physical activity and dietary choices. Regular exercise has been shown to attenuate the FTO effect by up to 75%.'},
            'A/T': {'meaning': 'One obesity risk allele', 'significance': 'low',
                     'interpretation': 'Carries one FTO risk allele, associated with an average of 1.5-2 kg higher body weight in population studies. This modest effect is easily modifiable through lifestyle factors.'},
            'T/T': {'meaning': 'No obesity risk alleles', 'significance': 'low',
                     'interpretation': 'No FTO risk allele detected. This variant does not contribute to obesity risk, though many other genetic and environmental factors affect body weight.'},
        },
    },
    # Hemochromatosis
    'rs1800562': {
        'gene': 'HFE',
        'category': 'health',
        'context': "HFE gene — affects iron absorption; mutations can cause hereditary hemochromatosis (iron overload)",
        'genotypes': {
            'A/G': {'meaning': 'Carrier of C282Y mutation', 'significance': 'moderate',
                     'interpretation': 'Carrier of one copy of the HFE C282Y mutation. On its own, this rarely causes clinical iron overload. However, if also carrying the H63D mutation (rs1799945), compound heterozygosity may slightly increase iron overload risk. Periodic ferritin level monitoring may be reasonable.'},
            'A/A': {'meaning': 'Homozygous C282Y', 'significance': 'critical',
                     'interpretation': 'Homozygous for HFE C282Y — the primary genetic cause of hereditary hemochromatosis. Research shows up to 28% of men and 1% of women with this genotype develop clinical iron overload. Regular ferritin and transferrin saturation monitoring is recommended. Early detection through blood tests allows simple treatment (phlebotomy). This is a clinically actionable finding.'},
            'G/G': {'meaning': 'No C282Y mutation', 'significance': 'low',
                     'interpretation': 'No HFE C282Y mutation detected. Hereditary hemochromatosis from this variant is not a concern.'},
        },
    },
    # Celiac disease
    'rs2187668': {
        'gene': 'HLA-DQA1',
        'category': 'health',
        'context': "HLA-DQA1 gene — strongest genetic risk factor for celiac disease",
        'genotypes': {
            'C/T': {'meaning': 'One celiac risk allele (HLA-DQ2.5)', 'significance': 'moderate',
                     'interpretation': 'Carries one copy of the HLA-DQ2.5 risk allele. While ~30% of the general population carries this allele, only about 3% of carriers develop celiac disease. If experiencing unexplained digestive symptoms, gluten sensitivity testing may be worthwhile.'},
            'T/T': {'meaning': 'Two celiac risk alleles', 'significance': 'high',
                     'interpretation': 'Homozygous for the HLA-DQ2.5 risk allele. This significantly increases genetic predisposition to celiac disease, though most carriers still do not develop the condition. Awareness of celiac symptoms (digestive issues, fatigue, anemia) is recommended.'},
            'C/C': {'meaning': 'No DQ2.5 risk allele', 'significance': 'low',
                     'interpretation': 'No HLA-DQ2.5 allele detected. While other HLA variants can predispose to celiac disease, this is the most important one.'},
        },
    },
    # Omega-3 metabolism
    'rs174547': {
        'gene': 'FADS1',
        'category': 'traits',
        'context': "FADS1 gene — affects omega-3 and omega-6 fatty acid metabolism",
        'genotypes': {
            'C/T': {'meaning': 'Intermediate omega-3 conversion', 'significance': 'low',
                     'interpretation': 'Intermediate ability to convert plant-based omega-3 (ALA) to the more bioactive forms (EPA/DHA). A balanced diet including both plant and marine omega-3 sources may be beneficial.'},
            'T/T': {'meaning': 'Reduced omega-3 conversion', 'significance': 'moderate',
                     'interpretation': 'Reduced efficiency in converting plant-based omega-3 fatty acids to EPA/DHA. Direct sources of EPA and DHA (fatty fish, fish oil, algae supplements) may be particularly beneficial for optimal omega-3 status.'},
            'C/C': {'meaning': 'Efficient omega-3 conversion', 'significance': 'low',
                     'interpretation': 'Efficient conversion of plant-based omega-3 fatty acids. Can effectively utilize omega-3 from plant sources like flaxseed and walnuts.'},
        },
    },
    # VDR — Vitamin D
    'rs2228570': {
        'gene': 'VDR',
        'category': 'traits',
        'context': "Vitamin D receptor gene — affects how the body responds to vitamin D",
        'genotypes': {
            'A/G': {'meaning': 'Intermediate vitamin D receptor activity', 'significance': 'low',
                     'interpretation': 'Intermediate vitamin D receptor function. Adequate vitamin D intake through sunlight, diet, or supplementation remains important.'},
            'A/A': {'meaning': 'Reduced vitamin D receptor activity', 'significance': 'moderate',
                     'interpretation': 'Variant associated with altered vitamin D receptor activity. Research suggests this may affect calcium absorption and bone mineral density. Ensuring adequate vitamin D levels through testing and supplementation if needed may be particularly beneficial.'},
            'G/G': {'meaning': 'Normal vitamin D receptor', 'significance': 'low',
                     'interpretation': 'Normal vitamin D receptor function expected.'},
        },
    },
    # NAT2 — Acetylator status
    'rs1799930': {
        'gene': 'NAT2',
        'category': 'pharmacogenomics',
        'context': "NAT2 enzyme — determines acetylator status, affecting metabolism of isoniazid (TB drug), sulfonamides, and other medications",
        'genotypes': {
            'A/G': {'meaning': 'Intermediate acetylator', 'significance': 'moderate',
                     'interpretation': 'Intermediate NAT2 acetylator. This may affect the metabolism of isoniazid (tuberculosis treatment), certain sulfonamide antibiotics, and hydralazine. Relevant if these medications are ever prescribed.'},
            'A/A': {'meaning': 'Slow acetylator', 'significance': 'high',
                     'interpretation': 'Slow NAT2 acetylator at this position. Slow acetylators may experience increased side effects from isoniazid, certain sulfonamides, and hydralazine due to slower drug clearance. Dose adjustments may be needed for these medications.'},
            'G/G': {'meaning': 'Rapid acetylator', 'significance': 'low',
                     'interpretation': 'Rapid NAT2 acetylator at this position. Standard drug metabolism expected for NAT2-processed medications.'},
        },
    },
    # IL6 — Inflammation
    'rs1800795': {
        'gene': 'IL6',
        'category': 'health',
        'context': "IL-6 gene — major inflammatory cytokine involved in immune response",
        'genotypes': {
            'C/G': {'meaning': 'Intermediate IL-6 production', 'significance': 'low',
                     'interpretation': 'Heterozygous IL-6 promoter variant. Intermediate baseline inflammatory cytokine levels expected.'},
            'G/G': {'meaning': 'Higher IL-6 production', 'significance': 'moderate',
                     'interpretation': 'Homozygous for the G allele, associated with higher baseline IL-6 levels. Research has linked elevated IL-6 to increased inflammatory response, which may be relevant for cardiovascular risk and recovery from illness. Anti-inflammatory lifestyle factors (exercise, omega-3, adequate sleep) may be particularly beneficial.'},
            'C/C': {'meaning': 'Lower IL-6 production', 'significance': 'low',
                     'interpretation': 'Associated with lower baseline IL-6 production. This may mean a less pronounced inflammatory response.'},
        },
    },
    # PTPN22 — Autoimmune
    # PTPN22 on MINUS strand. R620W = coding C>T = plus strand G>A
    # On 23andMe (plus strand): G=normal(R620), A=risk(W620)
    # Note: GRCh37 ref=A (ref genome carries risk allele at this position)
    'rs2476601': {
        'gene': 'PTPN22',
        'category': 'health',
        'context': "PTPN22 gene — key immune regulator; variants affect risk of multiple autoimmune diseases",
        'genotypes': {
            'A/G': {'meaning': 'One autoimmune risk allele', 'significance': 'moderate',
                     'interpretation': 'Carries one copy of the PTPN22 R620W variant. Research associates this with modestly increased risk of several autoimmune conditions including type 1 diabetes, rheumatoid arthritis, and autoimmune thyroid disease. Being aware of autoimmune symptoms may be helpful for early detection.'},
            'A/A': {'meaning': 'Two autoimmune risk alleles', 'significance': 'high',
                     'interpretation': 'Homozygous for PTPN22 R620W. Research associates this with a more substantially elevated risk of autoimmune diseases. Regular health screenings and awareness of autoimmune symptoms are recommended.'},
            'G/G': {'meaning': 'No autoimmune risk at this position', 'significance': 'low',
                     'interpretation': 'No PTPN22 risk variant detected. This position does not contribute to autoimmune disease risk.'},
        },
    },
    # BRCA1 common
    'rs80357906': {
        'gene': 'BRCA1',
        'category': 'health',
        'context': "BRCA1 gene — tumor suppressor critical for DNA repair; pathogenic variants significantly increase cancer risk",
        'genotypes': {
            'default_variant': {'meaning': 'BRCA1 variant detected', 'significance': 'critical',
                     'interpretation': 'A variant has been detected in the BRCA1 gene. BRCA1 is a critical tumor suppressor gene, and pathogenic variants are associated with significantly increased risks of breast and ovarian cancer. Clinical-grade genetic testing is strongly recommended to confirm this finding and determine its clinical significance. Genetic counseling is advised.'},
        },
    },
    'rs80357713': {
        'gene': 'BRCA1',
        'category': 'health',
        'context': "BRCA1 gene — tumor suppressor",
        'genotypes': {
            'default_variant': {'meaning': 'BRCA1 variant detected', 'significance': 'critical',
                     'interpretation': 'A variant has been detected in the BRCA1 gene. Clinical-grade confirmation and genetic counseling are strongly recommended due to the potential implications for breast and ovarian cancer risk.'},
        },
    },
    # BRCA2
    'rs11571833': {
        'gene': 'BRCA2',
        'category': 'health',
        'context': "BRCA2 gene — tumor suppressor involved in DNA repair",
        'genotypes': {
            'A/T': {'meaning': 'BRCA2 variant carrier', 'significance': 'high',
                     'interpretation': 'Carries one copy of a BRCA2 variant (K3326X). Research associates this with a modestly increased risk of breast, ovarian, and other cancers. Clinical-grade genetic testing is recommended to fully assess the clinical significance.'},
            'A/A': {'meaning': 'No variant detected', 'significance': 'low',
                     'interpretation': 'No variant detected at this BRCA2 position.'},
        },
    },
    # DRD2 — Dopamine receptor
    'rs1800497': {
        'gene': 'DRD2/ANKK1',
        'category': 'traits',
        'context': "DRD2/ANKK1 — dopamine D2 receptor density, affects reward sensitivity",
        'genotypes': {
            'C/T': {'meaning': 'Reduced D2 receptor density', 'significance': 'low',
                     'interpretation': 'Carries one Taq1A allele, associated with moderately reduced dopamine D2 receptor density. Research has linked this to increased novelty-seeking behavior and potentially altered reward sensitivity.'},
            'T/T': {'meaning': 'Significantly reduced D2 receptor density', 'significance': 'moderate',
                     'interpretation': 'Homozygous Taq1A. Associated with significantly reduced dopamine D2 receptor density. Research suggests altered reward processing and potentially increased vulnerability to addictive behaviors, though environmental factors play a major role.'},
            'C/C': {'meaning': 'Normal D2 receptor density', 'significance': 'low',
                     'interpretation': 'Normal dopamine D2 receptor density expected.'},
        },
    },
    # HTR2A — Serotonin
    'rs6311': {
        'gene': 'HTR2A',
        'category': 'pharmacogenomics',
        'context': "HTR2A gene — serotonin 2A receptor; affects antidepressant response",
        'genotypes': {
            'A/G': {'meaning': 'Intermediate serotonin receptor expression', 'significance': 'low',
                     'interpretation': 'Heterozygous HTR2A variant. May have intermediate response to certain antidepressants, particularly SSRIs. Individual response to antidepressants varies widely.'},
            'G/G': {'meaning': 'Altered serotonin receptor expression', 'significance': 'moderate',
                     'interpretation': 'Homozygous for the variant allele. Some research suggests altered serotonin 2A receptor expression, which may affect response to SSRI antidepressants and possibly migraine susceptibility.'},
            'A/A': {'meaning': 'Common serotonin receptor genotype', 'significance': 'low',
                     'interpretation': 'Common HTR2A genotype. Normal serotonin 2A receptor expression expected.'},
        },
    },
    # CYP2C9 — Warfarin
    'rs1057910': {
        'gene': 'CYP2C9',
        'category': 'pharmacogenomics',
        'context': "CYP2C9 enzyme — metabolizes warfarin, NSAIDs, and some diabetes medications",
        'genotypes': {
            'A/C': {'meaning': 'Intermediate CYP2C9 metabolizer (*3 carrier)', 'significance': 'high',
                     'interpretation': 'Carries one CYP2C9*3 allele. This significantly affects warfarin metabolism — lower warfarin doses are typically needed. Also affects metabolism of some NSAIDs and sulfonylurea diabetes medications. This is a well-established pharmacogenomic finding.'},
            'C/C': {'meaning': 'Poor CYP2C9 metabolizer (*3/*3)', 'significance': 'critical',
                     'interpretation': 'Homozygous CYP2C9*3 — poor metabolizer. Significantly reduced warfarin clearance requires substantially lower doses. Also affects NSAID and sulfonylurea metabolism. This is a highly actionable pharmacogenomic finding.'},
            'A/A': {'meaning': 'Normal CYP2C9 metabolizer', 'significance': 'low',
                     'interpretation': 'Normal CYP2C9 activity. Standard drug metabolism for warfarin, NSAIDs, and related medications.'},
        },
    },
}


# ─── Auto-interpretation from database annotations ───────────────

def auto_interpret(variant):
    """Generate interpretation from database annotations when no curated entry exists."""
    dbs = variant.get('databases', {})
    rsid = variant['rsid']
    genotype = variant.get('genotype', '')
    parts = []
    category = 'general'
    significance = 'low'
    gene = None
    actionable = []

    # Get gene name from any source
    for db_name in ['clinvar', 'snpedia', 'pharmgkb', 'dbsnp', 'ensembl']:
        db = dbs.get(db_name, {})
        if db.get('found'):
            g = (db.get('gene') or (db.get('genes', [None]) or [None])[0]) if db_name == 'clinvar' else db.get('gene')
            if g:
                gene = g if isinstance(g, str) else (g.get('locus') or g.get('name') if isinstance(g, dict) else None)
                if gene:
                    break

    # SNPedia — best source of plain-English summaries
    snp = dbs.get('snpedia', {})
    if snp.get('found') and snp.get('summary'):
        summary = snp['summary']
        if len(summary) > 10:  # Skip trivial summaries
            parts.append(summary)
        mag = snp.get('magnitude', 0) or 0
        if mag >= 4:
            significance = 'critical'
        elif mag >= 2.5:
            significance = 'high'
        elif mag >= 1.5:
            significance = 'moderate'

    # ClinVar — clinical significance
    cv = dbs.get('clinvar', {})
    if cv.get('found'):
        if cv.get('clinical_significance'):
            cs = cv['clinical_significance']
            if 'pathogenic' in cs.lower():
                significance = 'critical'
                category = 'health'
                actionable.append('Discussing this finding with a healthcare provider is recommended')
            elif 'likely pathogenic' in cs.lower():
                significance = 'high'
                category = 'health'
                actionable.append('Consider discussing with a healthcare provider')
            parts.append(f"ClinVar classifies this variant as: {cs}")
        if cv.get('conditions'):
            conds = [c for c in cv['conditions'] if c and len(c) > 2]
            if conds:
                category = 'health'
                parts.append(f"Associated conditions: {', '.join(conds[:3])}")

    # GWAS — trait associations
    gwas = dbs.get('gwas', {})
    if gwas.get('found') and gwas.get('traits'):
        traits = gwas['traits'][:3]
        trait_names = list(dict.fromkeys(t.get('trait', '') for t in traits if t.get('trait')))
        if trait_names:
            parts.append(f"GWAS studies have linked this variant to: {', '.join(trait_names)}")
            if significance == 'low':
                significance = 'moderate'
            # Categorize by trait name
            for tn in trait_names:
                tl = tn.lower()
                if any(w in tl for w in ['cancer', 'disease', 'disorder', 'diabetes', 'heart', 'stroke', 'risk']):
                    category = 'health'
                elif any(w in tl for w in ['height', 'bmi', 'hair', 'eye', 'skin', 'taste', 'sleep']):
                    category = 'traits'

    # PharmGKB — drug interactions
    pgkb = dbs.get('pharmgkb', {})
    if pgkb.get('found'):
        category = 'pharmacogenomics'
        anns = pgkb.get('annotations', [])
        if anns:
            drug_names = [a.get('name', '') for a in anns[:3] if a.get('name')]
            if drug_names:
                parts.append(f"May affect response to: {', '.join(drug_names)}")
                actionable.append('Relevant for prescribing decisions — consider sharing with your pharmacist')

    # Ensembl — consequence
    ens = dbs.get('ensembl', {})
    if ens.get('found'):
        consequence = ens.get('consequence', '')
        if consequence and consequence not in ('intergenic_variant', 'intron_variant', 'upstream_gene_variant', 'downstream_gene_variant'):
            parts.append(f"Molecular consequence: {consequence.replace('_', ' ')}")
        if ens.get('clinical_significance'):
            cs = ', '.join(ens['clinical_significance'])
            if 'drug_response' in cs.lower():
                category = 'pharmacogenomics'

    # gnomAD — frequency context
    gn = dbs.get('gnomad', {})
    if gn.get('found') and gn.get('global_af') is not None:
        af = gn['global_af']
        if af < 0.01:
            parts.append(f"This is a rare variant (global frequency: {af:.2%})")
        elif af < 0.05:
            parts.append(f"This is an uncommon variant (global frequency: {af:.1%})")

    # Build final interpretation
    if not parts:
        interpretation = f"Variant {rsid} with genotype {genotype}."
        if gene:
            interpretation += f" Located in the {gene} gene."
        interpretation += " Limited annotation data available from queried databases."
    else:
        interpretation = ' '.join(parts)

    if actionable:
        interpretation += '\n\n' + ' '.join(actionable) + '.'

    if category == 'general':
        # Try to infer from gene name
        if gene:
            gene_lower = (gene if isinstance(gene, str) else '').lower()
            if any(g in gene_lower for g in ['cyp', 'nat', 'slco', 'abcb', 'vkorc', 'dpyd']):
                category = 'pharmacogenomics'
            elif any(g in gene_lower for g in ['hla', 'il', 'tnf', 'stat']):
                category = 'health'

    return {
        'interpretation': interpretation,
        'category': category,
        'significance': significance,
        'gene': gene,
        'actionable': actionable,
    }


# ─── Main interpretation pipeline ────────────────────────────────

def interpret_variant(variant):
    """Generate interpretation for a single variant."""
    rsid = variant['rsid'].lower()
    genotype = variant.get('genotype', '')

    result = {
        'rsid': variant['rsid'],
        'genotype': genotype,
        'raw_genotype': variant.get('raw_genotype', ''),
        'chromosome': variant.get('chromosome', ''),
        'position': variant.get('position', ''),
        'tier': variant.get('tier', 0),
        'databases': variant.get('databases', {}),
    }

    # Check curated knowledge base first
    if rsid in VARIANT_KNOWLEDGE:
        known = VARIANT_KNOWLEDGE[rsid]
        result['gene'] = known['gene']
        result['category'] = known['category']

        # Look up genotype-specific interpretation
        gt_info = known['genotypes'].get(genotype)
        if not gt_info:
            # Try complement strand (A↔T, C↔G) for chips reporting opposite strand
            comp = {'A': 'T', 'T': 'A', 'C': 'G', 'G': 'C'}
            comp_gt = '/'.join(sorted(comp.get(a, a) for a in genotype.split('/')))
            gt_info = known['genotypes'].get(comp_gt)
        if not gt_info:
            # Try default_variant for any non-reference genotype
            gt_info = known['genotypes'].get('default_variant')

        if gt_info:
            result['interpretation'] = gt_info['interpretation']
            result['significance'] = gt_info['significance']
            result['genotype_meaning'] = gt_info['meaning']
        else:
            # Genotype not in our curated list — use auto-interpret
            auto = auto_interpret(variant)
            result['interpretation'] = auto['interpretation']
            result['significance'] = auto['significance']
            result['genotype_meaning'] = ''

        result['context'] = known['context']
    else:
        # Not in curated KB — auto-interpret from database annotations
        auto = auto_interpret(variant)
        result['interpretation'] = auto['interpretation']
        result['category'] = auto['category']
        result['significance'] = auto['significance']
        result['gene'] = auto['gene']
        result['genotype_meaning'] = ''
        result['context'] = ''
        result['actionable'] = auto['actionable']

    return result


def interpret_all(annotated_data):
    """Interpret all annotated variants."""
    variants = annotated_data.get('variants', [])
    interpreted = []

    for v in variants:
        interpreted.append(interpret_variant(v))

    # Sort: critical first, then high, moderate, low
    sig_order = {'critical': 0, 'high': 1, 'moderate': 2, 'low': 3}
    interpreted.sort(key=lambda x: sig_order.get(x.get('significance', 'low'), 3))

    # Build summary stats
    categories = {}
    significances = {}
    for v in interpreted:
        cat = v.get('category', 'general')
        sig = v.get('significance', 'low')
        categories[cat] = categories.get(cat, 0) + 1
        significances[sig] = significances.get(sig, 0) + 1

    return {
        'total_interpreted': len(interpreted),
        'categories': categories,
        'significances': significances,
        'variants': interpreted,
        'metadata': annotated_data.get('metadata', {}),
        'database_stats': annotated_data.get('database_stats', {}),
    }


def main():
    if len(sys.argv) < 2:
        print(json.dumps({'error': 'Usage: interpret_variants.py <annotated_json_path>'}))
        sys.exit(1)

    input_path = sys.argv[1]

    if not os.path.isfile(input_path):
        print(json.dumps({'error': f'File not found: {input_path}'}))
        sys.exit(1)

    with open(input_path) as f:
        annotated_data = json.load(f)

    result = interpret_all(annotated_data)

    output_path = '/tmp/genome_interpreted.json'
    with open(output_path, 'w') as f:
        json.dump(result, f)

    # Summary to stdout
    summary = {
        'total_interpreted': result['total_interpreted'],
        'categories': result['categories'],
        'significances': result['significances'],
        'output_file': output_path,
    }
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
