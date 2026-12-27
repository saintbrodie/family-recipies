"""Inspection report. Do not treat an unreviewed model transcript as ground truth."""
from references import *
import statistics
from score_pilot import score
from collections import Counter
def collect():
    rows=[];results={}
    for alias in cfg['tasks']['transcribe']:
        records=[]
        for i in cfg['trial']:
            f=Path(f'benchmarks/runs/{alias}-{i}.json')
            if not f.exists():continue
            r=read(f)
            if r['args']['image']!=sha(f'archive/previews/{i}.jpg'):raise ValueError('Stale inference: '+str(f))
            records.append(r)
        if not records:continue
        results[alias]=records
        times=[r['seconds'] for r in records];count=len(times)
        low=min(r['stats']['min_available'] for r in records)/2**30
        swap=max(r['stats']['peak_swap']-r['stats']['start_swap'] for r in records)/2**30
        valid=sum(r['schema_valid'] for r in records)
        engines={r['args'].get('engine','MLX 1.13.1').split('@')[-1] for r in records}
        rows.append(f"| {cfg['models'][alias]} | {', '.join(sorted(engines))} | {valid}/{count} | {statistics.median(times):.2f} | {max(times):.2f} | {low:.2f} | {swap:.2f} |")
    return rows,results
def report():
    rows,results=collect()
    pages=[latest(i) for i in ids]
    ocr=[read(f'cache/ocr/{i}.json') for i in ids]
    criticals=[s for p in pages for s in p['segments'] if critical(s)]
    approve=sum(p['approved'] for p in pages)
    text=f"""# Pilot · visual transcription

{approve} of {len(pages)} photos approved. The initial comparison uses {', '.join(cfg['trial'])}. The frozen comparison uses the original cached runs. The eight reserved photos stay out of prompt tuning.

| Model | MLX runtime | Valid JSON | Median s | Slowest s | Minimum available GiB | Maximum swap increase GiB |
|---|---|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

Each run used a single 8,192-token instance and the same preview bytes per photo. Times exclude loading, the two randomized image probes and cache hits. Memory is sampled across the Mac every 250 ms while a request is running. These figures exclude loading overhead and cannot isolate model memory from other apps. System swap usage grew by about 4.3 GiB between the preflight and the end of the trials, including load and unload periods. The tests measure the local configurations as run. The runtime changed after Qwen4 support was added. Original Qwen3.8 MLX runs are retained because the shared LM Studio alias later resolved to GGUF. The format check rejected the replacement.

Apple Vision completed {len(ocr)} full-resolution pages. Median OCR time was {statistics.median(r['seconds'] for r in ocr):.2f} s. Apple returns observations directly. Its timing and schema are not directly comparable to generated JSON.

Qwen4 needed prompted JSON because constrained decoding gave empty responses. Gemma used structured output. Qwen3.8 used structured output with reasoning disabled. The JSON test covers a list of transcribed lines, not a full recipe schema.

## Reviewed development sample

| Reader | Character error | Word error | Measurement phrases found | Fraction phrases found |
|---|---:|---:|---:|---:|
{score()}

These four pages include one two-column printed recipe and three handwritten photos. The Codex draft was the starting point for human editing and had prior exposure to some OCR. Its agreement with the reviewed text measures editing effort and cannot establish independent accuracy. Apple read the full-resolution images. Model previews, layout order and extra printed labels affect the comparison.

Character and word errors use total edit distance divided by total reference length after case, whitespace and fraction normalization. The phrase checks look for 27 selected ingredient amounts with nearby wording, including seven fractions. The check standardizes common unit spellings and ignores phrase order. Extra amounts, incorrect ingredient associations and cooking times can escape this check. See [the per-page checks](review-comparison.json).

## Findings

- All three local models misread the approved ⅛ tsp soda and added a number before flour on 0399. Keep visual verification for critical measurements.
- The credit on 0535 reads Krista. No writer identification follows from that credit.
- The archive has {len(criticals)} critical passages and {sum(s['flagged'] for p in pages for s in p['segments'])} flagged passages.

The sample is too small for automatic approval or calibrated routing. The cooking edition and package estimates are excluded from the scoring reference.
"""
    Path('benchmarks/PILOT.md').write_text(text)
    print(*rows,sep='\n')
if __name__=='__main__':report()
