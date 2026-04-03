#!/usr/bin/env python3
"""
End-to-end genomic analysis pipeline runner.

Chains all steps together so the orchestrating agent only sees
the final report path — no raw genotypes or intermediate variant
data are exposed to the LLM context.

Input: raw genetic data file (23andMe or AncestryDNA)
Output: path to self-contained HTML report (printed to stdout)
"""

import json
import os
import subprocess
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(SCRIPT_DIR)
VIDEO_DIR = os.path.join(SKILL_DIR, 'video')


def run_step(description, cmd, check_output_file=None):
    """Run a pipeline step, return True on success."""
    print(f"  [{time.strftime('%H:%M:%S')}] {description}...", file=sys.stderr)
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=600
        )
        if result.returncode != 0:
            print(f"  ERROR in {description}: {result.stderr[:500]}", file=sys.stderr)
            return False
        if check_output_file and not os.path.isfile(check_output_file):
            print(f"  ERROR: Expected output not found: {check_output_file}", file=sys.stderr)
            return False
        return True
    except subprocess.TimeoutExpired:
        print(f"  ERROR: {description} timed out after 600s", file=sys.stderr)
        return False
    except Exception as e:
        print(f"  ERROR in {description}: {e}", file=sys.stderr)
        return False


def main():
    if len(sys.argv) < 2:
        print(json.dumps({
            'error': 'Usage: run_pipeline.py <raw_data_file> [output_report_path]'
        }))
        sys.exit(1)

    input_file = os.path.abspath(sys.argv[1])
    output_path = sys.argv[2] if len(sys.argv) > 2 else '/tmp/genomic_report.html'

    if not os.path.isfile(input_file):
        print(json.dumps({'error': f'File not found: {input_file}'}))
        sys.exit(1)

    print(f"\n  Genomic Analysis Pipeline", file=sys.stderr)
    print(f"  Input: {os.path.basename(input_file)}", file=sys.stderr)
    print(f"  Output: {output_path}", file=sys.stderr)
    print(f"  {'─' * 40}", file=sys.stderr)

    python = sys.executable

    # Step 1: Parse
    if not run_step("Step 1/6: Parsing genetic data",
                    [python, os.path.join(SCRIPT_DIR, 'parse_23andme.py'), input_file],
                    '/tmp/genome_parsed.json'):
        print(json.dumps({'error': 'Parsing failed'}))
        sys.exit(1)

    # Step 2: Prioritize
    if not run_step("Step 2/6: Prioritizing variants",
                    [python, os.path.join(SCRIPT_DIR, 'prioritize_variants.py'), '/tmp/genome_parsed.json'],
                    '/tmp/genome_prioritized.json'):
        print(json.dumps({'error': 'Prioritization failed'}))
        sys.exit(1)

    # Step 3: Annotate (this is the slow step — queries 7 databases)
    if not run_step("Step 3/6: Annotating against 7 databases (this may take a few minutes)",
                    [python, os.path.join(SCRIPT_DIR, 'annotate_variants.py'), '/tmp/genome_prioritized.json'],
                    '/tmp/genome_annotated.json'):
        print(json.dumps({'error': 'Annotation failed'}))
        sys.exit(1)

    # Step 4: Interpret
    if not run_step("Step 4/6: Interpreting findings",
                    [python, os.path.join(SCRIPT_DIR, 'interpret_variants.py'), '/tmp/genome_annotated.json'],
                    '/tmp/genome_interpreted.json'):
        print(json.dumps({'error': 'Interpretation failed'}))
        sys.exit(1)

    # Step 5: Video
    video_path = '/tmp/genomic_report_video.mp4'
    video_ok = True

    # 5a: Generate slide data
    if not run_step("Step 5/6: Generating video slides",
                    [python, os.path.join(SCRIPT_DIR, 'generate_video_data.py'), '/tmp/genome_interpreted.json']):
        video_ok = False

    if video_ok:
        # 5b: Read slide count for music duration
        try:
            data_ts = os.path.join(VIDEO_DIR, 'src', 'data.ts')
            with open(data_ts) as f:
                content = f.read()
            slide_count = content.count('"type"')
            music_duration = max(slide_count * 10, 30)
        except Exception:
            music_duration = 70

        # 5c: Generate music
        music_path = '/tmp/genomic_ambient.wav'
        if not run_step("Step 5/6: Generating background music",
                        [python, os.path.join(SCRIPT_DIR, 'generate_music.py'), str(music_duration), music_path],
                        music_path):
            video_ok = False

    if video_ok:
        # 5d: Copy music to video public dir
        public_dir = os.path.join(VIDEO_DIR, 'public')
        os.makedirs(public_dir, exist_ok=True)
        try:
            import shutil
            shutil.copy2(music_path, os.path.join(public_dir, 'ambient.wav'))
        except Exception as e:
            print(f"  Warning: Could not copy music: {e}", file=sys.stderr)
            video_ok = False

    if video_ok:
        # 5e: Install deps + render
        run_step("Step 5/6: Installing video dependencies",
                 ['bun', 'install'], None)

        if not run_step("Step 5/6: Rendering video",
                        ['bunx', 'remotion', 'render', 'GenomicReport', video_path]):
            video_ok = False

    if not video_ok:
        print("  Warning: Video generation failed — report will be created without video", file=sys.stderr)
        video_path = None

    # Step 6: Generate report
    report_cmd = [python, os.path.join(SCRIPT_DIR, 'generate_report.py'),
                  '/tmp/genome_interpreted.json', output_path]
    if video_path and os.path.isfile(video_path):
        report_cmd.append(video_path)

    if not run_step("Step 6/6: Building HTML report",
                    report_cmd, output_path):
        print(json.dumps({'error': 'Report generation failed'}))
        sys.exit(1)

    # Clean up intermediate files
    for tmp in ['/tmp/genome_parsed.json', '/tmp/genome_prioritized.json',
                '/tmp/genome_annotated.json', '/tmp/genome_interpreted.json',
                '/tmp/genomic_ambient.wav']:
        try:
            os.remove(tmp)
        except OSError:
            pass

    print(f"  {'─' * 40}", file=sys.stderr)
    print(f"  Complete! Report: {output_path}", file=sys.stderr)

    # Only output the final result to stdout — this is all the LLM sees
    report_size = os.path.getsize(output_path)
    print(json.dumps({
        'status': 'success',
        'report': output_path,
        'size_mb': round(report_size / 1024 / 1024, 1),
        'video_included': video_path is not None and os.path.isfile(video_path or ''),
    }))


if __name__ == '__main__':
    # Video rendering needs to run from the video directory
    if os.path.isdir(VIDEO_DIR):
        os.chdir(VIDEO_DIR)
    main()
