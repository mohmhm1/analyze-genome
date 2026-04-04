#!/usr/bin/env python3
"""
Generate Remotion video slide data from interpreted genomic results.

Produces concise, layman-friendly slides focused on health insights
and actionable lifestyle modifications.

Input: /tmp/genome_interpreted.json
Output: video/src/data.ts (TypeScript module with slide data)
"""

import json
import os
import sys


# ─── Layman-friendly rewrite rules ──────────────────────────────

LAYMAN_SUMMARIES = {
    # Health
    # F5 gene is on minus strand. Coding G>A = plus strand C>T.
    # 23andMe reports plus strand: C=normal, T=FVL mutation.
    # GRCh37 ref=T (carries FVL allele), so ref ≠ wild-type here.
    'rs6025': {
        'title': 'Blood Clotting Risk',
        'genotypes': {
            'T/T': {
                'body': 'Your DNA shows a significantly higher chance of blood clots forming in your veins. This is one of the most important findings in your report.',
                'action': 'Talk to your doctor about this, especially before surgeries, long flights, or starting any hormonal medications. Stay hydrated, move often during long trips, and watch for leg swelling or sudden shortness of breath.',
            },
            'C/T': {
                'body': 'You carry one copy of a gene variant linked to increased blood clot risk — about 3-8 times higher than average.',
                'action': 'Mention this to your doctor before surgeries or starting hormonal contraceptives. Stay active and hydrated, especially during long-haul travel.',
            },
        },
    },
    'rs7903146': {
        'title': 'Type 2 Diabetes Risk',
        'genotypes': {
            'T/T': {
                'body': 'You carry two copies of the strongest known genetic risk factor for type 2 diabetes — roughly double the average risk.',
                'action': 'The good news: diet and exercise powerfully reduce this risk. Focus on whole grains, vegetables, lean protein, and 150+ minutes of exercise per week. Regular blood sugar checks are a smart move.',
            },
            'C/T': {
                'body': 'One copy of a well-studied diabetes risk gene. Your risk is modestly higher than average.',
                'action': 'Maintain a balanced diet, stay physically active, and keep up with routine blood sugar screenings.',
            },
        },
    },
    'rs429358': {
        'title': "Alzheimer's & Brain Health",
        'genotypes': {
            'C/C': {
                'body': "You carry the APOE ε4 variant, linked to higher risk of late-onset Alzheimer's. This does NOT mean you'll get it — many carriers never do.",
                'action': "Prioritize brain health: regular exercise, quality sleep, social engagement, and a Mediterranean-style diet. These have all shown protective effects in research.",
            },
            'C/T': {
                'body': "One copy of the APOE ε4 variant. Research links this to a moderately elevated Alzheimer's risk, but most people with this genotype remain healthy.",
                'action': "Keep your brain active with exercise, learning, social connections, and heart-healthy eating. What's good for your heart is good for your brain.",
            },
        },
    },
    'rs1801133': {
        'title': 'Folate & B-Vitamin Metabolism',
        'genotypes': {
            'A/G': {
                'body': "Your body is slightly less efficient at processing folate (vitamin B9), an essential nutrient for cell repair and energy.",
                'action': "Eat more leafy greens, lentils, and fortified grains. If you're planning a pregnancy, talk to your doctor about methylfolate supplementation.",
            },
            'A/A': {
                'body': "Your folate processing is significantly reduced — about 30% of normal efficiency. This can affect energy levels and is especially important during pregnancy.",
                'action': "Prioritize folate-rich foods daily and consider a methylfolate supplement. This is particularly important if you're planning to have children.",
            },
        },
    },
    'rs1800562': {
        'title': 'Iron Overload Risk',
        'genotypes': {
            'A/A': {
                'body': "You carry two copies of the main hemochromatosis gene variant. Your body may absorb too much iron over time, which can damage organs if untreated.",
                'action': "Get your iron levels checked (ferritin + transferrin saturation). If elevated, treatment is simple — regular blood donation. Avoid iron supplements and limit red meat intake.",
            },
            'A/G': {
                'body': "You're a carrier for hereditary hemochromatosis. On its own, this rarely causes problems, but it's worth monitoring.",
                'action': "Consider periodic iron level testing. Avoid unnecessary iron supplements.",
            },
        },
    },
    'rs9939609': {
        'title': 'Weight & Metabolism',
        'genotypes': {
            'A/A': {
                'body': "Your FTO gene variant is associated with a tendency toward higher body weight — on average 3-4 kg more than non-carriers.",
                'action': "Here's the great news: research shows exercise can offset up to 75% of this effect. Aim for 150+ minutes of moderate activity per week, and focus on protein-rich meals that keep you feeling full.",
            },
            'A/T': {
                'body': "One copy of the FTO weight-related variant. The effect is modest — about 1.5 kg on average.",
                'action': "Regular exercise easily counteracts this small genetic influence. Stay active and eat balanced meals.",
            },
        },
    },
    # Pharma
    'rs4244285': {
        'title': 'Plavix (Clopidogrel) Response',
        'genotypes': {
            'A/G': {
                'body': "Your body may not fully activate Plavix (clopidogrel), a common blood thinner used after heart stents and strokes.",
                'action': "If you're ever prescribed Plavix, show this result to your doctor. Alternative blood thinners like ticagrelor or prasugrel may work better for you.",
            },
            'A/A': {
                'body': "Your body likely cannot properly activate Plavix. This is a clinically important finding if this drug is ever prescribed.",
                'action': "Keep this information with your medical records. Alternative antiplatelet medications should be considered instead of clopidogrel.",
            },
        },
    },
    'rs9923231': {
        'title': 'Warfarin (Blood Thinner) Dosing',
        'genotypes': {
            'C/T': {
                'body': "If you ever need warfarin (Coumadin), you may need a lower-than-standard dose to avoid bleeding complications.",
                'action': "Share this with any doctor who prescribes blood thinners. Pharmacogenomic-guided dosing helps reach safe levels faster.",
            },
            'T/T': {
                'body': "You're highly sensitive to warfarin. A standard dose could cause dangerous bleeding.",
                'action': "This is important medical information. If warfarin is ever prescribed, your doctor should start with a significantly lower dose. Keep this in your medical records.",
            },
        },
    },
    'rs3892097': {
        'title': 'How You Process Common Medications',
        'genotypes': {
            'C/T': {
                'body': "You process certain medications differently than most people. This affects codeine (pain relief), tamoxifen (breast cancer), and many antidepressants.",
                'action': "Let your doctor and pharmacist know. Codeine may provide less pain relief, and some antidepressant doses may need adjustment.",
            },
            'T/T': {
                'body': "Your body cannot properly break down about 25% of common prescription drugs, including codeine, tamoxifen, and many antidepressants.",
                'action': "This is highly actionable: codeine won't work for pain relief, and many medications need dose changes. Share with every prescribing doctor.",
            },
        },
    },
    'rs762551': {
        'title': 'Caffeine & Your Body',
        'genotypes': {
            'A/A': {
                'body': "You're a fast caffeine metabolizer — your body breaks down coffee quickly. Research suggests this may actually make moderate coffee drinking heart-protective.",
                'action': "3-4 cups of coffee per day is generally fine for your genotype. Enjoy your espresso!",
            },
            'A/C': {
                'body': "You metabolize caffeine at a normal rate.",
                'action': "Moderate coffee consumption (2-3 cups) should work well for you.",
            },
            'C/C': {
                'body': "You're a slow caffeine metabolizer — that afternoon coffee might still be keeping you up at midnight.",
                'action': "Limit coffee to 1-2 cups, ideally before noon. Switch to herbal tea in the afternoon for better sleep.",
            },
        },
    },
    # Traits
    'rs4680': {
        'title': 'Stress Response & Focus',
        'genotypes': {
            'A/A': {
                'body': "You have higher dopamine levels in your brain's prefrontal cortex. This means sharper focus and attention to detail in calm settings, but potentially more anxiety under pressure.",
                'action': "Build stress-management habits: meditation, exercise, adequate sleep. You likely excel at detail-oriented work in low-pressure environments.",
            },
            'G/G': {
                'body': "You have the 'warrior' brain chemistry — you perform well under pressure with natural stress resilience, though you may need more stimulation to focus in routine situations.",
                'action': "You may thrive in high-stakes environments. For routine tasks, try breaking them into shorter, more engaging chunks.",
            },
            'A/G': {
                'body': "You have a balanced stress-performance profile — adaptable to both high-pressure and calm environments.",
                'action': "You have flexibility in how you handle different situations. Use this adaptability to your advantage.",
            },
        },
    },
    'rs1815739': {
        'title': 'Your Athletic Profile',
        'genotypes': {
            'C/C': {
                'body': "Your muscles are built for power and speed. You have the same muscle fiber type found in most elite sprinters.",
                'action': "Strength training, HIIT, and explosive sports like sprinting or basketball may come naturally to you.",
            },
            'C/T': {
                'body': "You have a versatile muscle type — good for both power and endurance activities.",
                'action': "You can excel at almost any sport. Mix up your training with both strength and cardio.",
            },
            'T/T': {
                'body': "Your muscles favor endurance. This variant is more common in elite marathon runners and cyclists.",
                'action': "Long-distance running, cycling, swimming, and hiking may be especially rewarding. You're built to go the distance.",
            },
        },
    },
    # GRCh37 ref=G (intolerant), A=persistent. Some chips report complement: C/T
    'rs4988235': {
        'title': 'Dairy & Lactose',
        'genotypes': {
            # Plus strand (GRCh37)
            'G/G': {
                'body': "Your body likely stops making the enzyme needed to digest milk sugar (lactose) in adulthood. Dairy may cause bloating, gas, or stomach discomfort.",
                'action': "Try lactose-free milk, aged cheeses (naturally low in lactose), or take a lactase enzyme supplement before dairy. Yogurt is often better tolerated than milk.",
            },
            'A/G': {
                'body': "You can likely digest dairy without problems throughout adulthood.",
                'action': "Enjoy dairy normally! You inherited the lactase persistence trait.",
            },
            'A/A': {
                'body': "You have full lactose tolerance — your body continues producing lactase into adulthood.",
                'action': "Dairy is fine for you. This trait evolved in populations with a long history of dairy farming.",
            },
            # Complement strand
            'C/C': {
                'body': "Your body likely stops making the enzyme needed to digest milk sugar (lactose) in adulthood. Dairy may cause bloating, gas, or stomach discomfort.",
                'action': "Try lactose-free milk, aged cheeses (naturally low in lactose), or take a lactase enzyme supplement before dairy. Yogurt is often better tolerated than milk.",
            },
            'C/T': {
                'body': "You can likely digest dairy without problems throughout adulthood.",
                'action': "Enjoy dairy normally! You inherited the lactase persistence trait.",
            },
            'T/T': {
                'body': "You have full lactose tolerance — your body continues producing lactase into adulthood.",
                'action': "Dairy is fine for you. This trait evolved in populations with a long history of dairy farming.",
            },
        },
    },
    'rs6265': {
        'title': 'Brain Health & Neuroplasticity',
        'genotypes': {
            'C/T': {
                'body': "Your brain produces slightly less of a key growth factor (BDNF) that helps form new neural connections and memories.",
                'action': "Exercise is your best friend here — cardio has been proven to boost BDNF levels significantly. Also prioritize quality sleep, as BDNF is active during deep sleep.",
            },
            'T/T': {
                'body': "Your brain naturally produces less BDNF, a protein critical for learning and memory. This also means you may be more sensitive to stress.",
                'action': "Regular aerobic exercise (30+ min most days) is especially beneficial for you — it dramatically boosts BDNF. Combine with good sleep hygiene, social connection, and stress management.",
            },
        },
    },
    'rs12913832': {
        'title': 'Eye Color',
        'genotypes': {
            'A/A': {'body': "Your genetics strongly predict brown eyes — the most common eye color worldwide.", 'action': ''},
            'A/G': {'body': "Your genetics suggest brown or hazel eyes, with a small chance of green.", 'action': ''},
            'G/G': {'body': "Your genetics strongly predict blue eyes. This variant is the #1 genetic determinant of eye color.", 'action': ''},
        },
    },
    'rs53576': {
        'title': 'Social Connection & Empathy',
        'genotypes': {
            'G/G': {
                'body': "Your oxytocin receptor variant is associated with higher natural empathy and social sensitivity. You may find social connections particularly rewarding.",
                'action': "Lean into your natural empathy — it's a strength in relationships and teamwork. Just watch for empathy fatigue if you're in a caregiving role.",
            },
            'A/G': {
                'body': "You have a balanced social sensitivity profile.",
                'action': "You can adapt well to different social situations.",
            },
            'A/A': {
                'body': "You may be naturally more independent in your social style. This doesn't mean less caring — just a different wiring.",
                'action': "You might prefer deeper one-on-one connections over large social gatherings. That's perfectly healthy.",
            },
        },
    },
}


def complement_genotype(gt):
    """Return complement genotype (A↔T, C↔G) for strand-flipped lookups."""
    comp = {'A': 'T', 'T': 'A', 'C': 'G', 'G': 'C'}
    parts = gt.split('/')
    return '/'.join(sorted(comp.get(a, a) for a in parts))


def get_layman_slide(rsid, genotype, variant):
    """Get a layman-friendly slide for a known variant, or build one from interpretation."""
    rsid_lower = rsid.lower()

    if rsid_lower in LAYMAN_SUMMARIES:
        entry = LAYMAN_SUMMARIES[rsid_lower]
        gt_info = entry.get('genotypes', {}).get(genotype, {})
        # Try complement if direct match fails (strand flip)
        if not gt_info:
            gt_info = entry.get('genotypes', {}).get(complement_genotype(genotype), {})
        if gt_info:
            return {
                'title': entry['title'],
                'body': gt_info['body'],
                'action': gt_info.get('action', ''),
            }

    # Fallback: build from interpretation
    interp = variant.get('interpretation', '') or ''
    gene = variant.get('gene', '') or ''
    meaning = variant.get('genotype_meaning', '') or ''

    if not interp or len(interp) < 20:
        return None

    # Make a readable title
    title = meaning if meaning else (gene if gene else rsid)

    return {
        'title': title,
        'body': interp,
        'action': '',
    }


def generate_slides(interpreted_data):
    """Generate video slides from interpreted genomic data."""
    variants = interpreted_data.get('variants', [])
    categories = interpreted_data.get('categories', {})
    significances = interpreted_data.get('significances', {})
    total = interpreted_data.get('total_interpreted', 0)

    slides = []

    # Title slide
    critical_count = significances.get('critical', 0)
    high_count = significances.get('high', 0)
    slides.append({
        'type': 'title',
        'title': 'Your DNA,\nDecoded',
        'subtitle': f'{total} genetic variants analyzed\n{critical_count + high_count} findings that matter for your health',
    })

    # Critical and high findings — layman versions
    critical_high = [v for v in variants if v.get('significance') in ('critical', 'high')]
    for v in critical_high[:4]:
        slide_data = get_layman_slide(v.get('rsid', ''), v.get('genotype', ''), v)
        if slide_data:
            slides.append({
                'type': 'finding',
                'title': slide_data['title'],
                'subtitle': slide_data.get('action', ''),
                'body': slide_data['body'],
                'significance': v.get('significance', 'moderate'),
                'gene': v.get('gene', ''),
            })

    # Top health findings with lifestyle angle
    health = [v for v in variants if v.get('category') == 'health'
              and v.get('significance') == 'moderate'
              and v.get('rsid', '').lower() in LAYMAN_SUMMARIES]
    for v in health[:3]:
        slide_data = get_layman_slide(v.get('rsid', ''), v.get('genotype', ''), v)
        if slide_data:
            slides.append({
                'type': 'finding',
                'title': slide_data['title'],
                'subtitle': slide_data.get('action', ''),
                'body': slide_data['body'],
                'significance': 'moderate',
                'gene': v.get('gene', ''),
            })

    # Medication insights — one summary slide with layman descriptions
    pharma = [v for v in variants if v.get('category') == 'pharmacogenomics'
              and v.get('significance') in ('critical', 'high', 'moderate')
              and v.get('rsid', '').lower() in LAYMAN_SUMMARIES]
    if pharma:
        pharma_items = []
        for v in pharma[:5]:
            slide_data = get_layman_slide(v.get('rsid', ''), v.get('genotype', ''), v)
            if slide_data:
                pharma_items.append(f"{slide_data['title']}: {slide_data['body']}")
        if pharma_items:
            slides.append({
                'type': 'lifestyle',
                'title': 'Medications &\nYour DNA',
                'items': pharma_items[:5],
            })

    # Lifestyle recommendations — derived from findings
    lifestyle_items = []
    for v in variants:
        rsid = v.get('rsid', '').lower()
        genotype = v.get('genotype', '')
        if rsid in LAYMAN_SUMMARIES:
            entry = LAYMAN_SUMMARIES[rsid]
            gt_info = entry.get('genotypes', {}).get(genotype, {})
            action = gt_info.get('action', '')
            if action and len(action) > 10:
                lifestyle_items.append(f"{entry['title']}: {action}")

    # Deduplicate and pick best
    seen = set()
    unique_lifestyle = []
    for item in lifestyle_items:
        key = item.split(':')[0]
        if key not in seen:
            seen.add(key)
            unique_lifestyle.append(item)

    if unique_lifestyle:
        slides.append({
            'type': 'lifestyle',
            'title': 'What You Can Do\nAbout It',
            'items': unique_lifestyle[:6],
        })

    # Fun traits
    trait_variants = [v for v in variants if v.get('category') == 'traits'
                      and v.get('rsid', '').lower() in LAYMAN_SUMMARIES]
    if trait_variants:
        trait_items = []
        for v in trait_variants[:5]:
            slide_data = get_layman_slide(v.get('rsid', ''), v.get('genotype', ''), v)
            if slide_data and slide_data['body']:
                trait_items.append(f"{slide_data['title']}: {slide_data['body']}")
        if trait_items:
            slides.append({
                'type': 'lifestyle',
                'title': 'Fun Facts From\nYour DNA',
                'items': trait_items[:5],
            })

    # Outro
    slides.append({
        'type': 'outro',
        'title': 'Knowledge\nis Power',
        'body': "Your genes are just one piece of the puzzle. Diet, exercise, sleep, and the choices you make every day have a huge impact on your health — often more than genetics alone. Use these insights as a starting point for conversations with your doctor, not as a diagnosis.",
    })

    return slides


def main():
    if len(sys.argv) < 2:
        print(json.dumps({'error': 'Usage: generate_video_data.py <interpreted_json_path>'}))
        sys.exit(1)

    input_path = sys.argv[1]
    if not os.path.isfile(input_path):
        print(json.dumps({'error': f'File not found: {input_path}'}))
        sys.exit(1)

    with open(input_path) as f:
        data = json.load(f)

    slides = generate_slides(data)

    # Write as TypeScript module
    script_dir = os.path.dirname(os.path.abspath(__file__))
    video_dir = os.path.join(os.path.dirname(script_dir), 'video', 'src')
    os.makedirs(video_dir, exist_ok=True)

    output_path = os.path.join(video_dir, 'data.ts')
    ts_content = f'export const reportData = {json.dumps({"slides": slides}, indent=2)};\n'
    with open(output_path, 'w') as f:
        f.write(ts_content)

    print(json.dumps({
        'slides': len(slides),
        'output_file': output_path,
        'duration_seconds': len(slides) * 5,
    }, indent=2))


if __name__ == '__main__':
    main()
