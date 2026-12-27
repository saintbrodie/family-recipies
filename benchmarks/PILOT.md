# Pilot · visual transcription

24 of 24 photos approved. The initial comparison uses 0535, 0399, 0385, 0607. The frozen comparison uses the original cached runs. The eight reserved photos stay out of prompt tuning.

| Model | MLX runtime | Valid JSON | Median s | Slowest s | Minimum available GiB | Maximum swap increase GiB |
|---|---|---:|---:|---:|---:|---:|
| qwen/qwen3.8-27b | MLX 1.13.1 | 4/4 | 13.10 | 19.28 | 23.99 | 0.00 |
| gemma-4-31b-it-mlx | 1.16.1 | 4/4 | 8.18 | 19.39 | 18.23 | 0.00 |
| qwen4-35b-a3b-mlx | 1.16.1 | 4/4 | 16.52 | 18.10 | 12.74 | 0.00 |

Each run used a single 8,192-token instance and the same preview bytes per photo. Times exclude loading, the two randomized image probes and cache hits. Memory is sampled across the Mac every 250 ms while a request is running. These figures exclude loading overhead and cannot isolate model memory from other apps. System swap usage grew by about 4.3 GiB between the preflight and the end of the trials, including load and unload periods. The tests measure the local configurations as run. The runtime changed after Qwen4 support was added. Original Qwen3.8 MLX runs are retained because the shared LM Studio alias later resolved to GGUF. The format check rejected the replacement.

Apple Vision completed 24 full-resolution pages. Median OCR time was 0.23 s. Apple returns observations directly. Its timing and schema are not directly comparable to generated JSON.

Qwen4 needed prompted JSON because constrained decoding gave empty responses. Gemma used structured output. Qwen3.8 used structured output with reasoning disabled. The JSON test covers a list of transcribed lines, not a full recipe schema.

## Reviewed development sample

| Reader | Character error | Word error | Measurement phrases found | Fraction phrases found |
|---|---:|---:|---:|---:|
| Apple Vision | 35.0% | 45.4% | 10/27 | 2/7 |
| qwen/qwen3.8-27b | 8.1% | 12.2% | 26/27 | 6/7 |
| gemma-4-31b-it-mlx | 8.8% | 12.5% | 26/27 | 6/7 |
| qwen4-35b-a3b-mlx | 7.4% | 11.5% | 26/27 | 6/7 |
| Codex draft (assisted) | 0.0% | 0.0% | 27/27 | 7/7 |

These four pages include one two-column printed recipe and three handwritten photos. The Codex draft was the starting point for human editing and had prior exposure to some OCR. Its agreement with the reviewed text measures editing effort and cannot establish independent accuracy. Apple read the full-resolution images. Model previews, layout order and extra printed labels affect the comparison.

Character and word errors use total edit distance divided by total reference length after case, whitespace and fraction normalization. The phrase checks look for 27 selected ingredient amounts with nearby wording, including seven fractions. The check standardizes common unit spellings and ignores phrase order. Extra amounts, incorrect ingredient associations and cooking times can escape this check. See [the per-page checks](review-comparison.json).

## Findings

- All three local models misread the approved ⅛ tsp soda and added a number before flour on 0399. Keep visual verification for critical measurements.
- The credit on 0535 reads Krista. No writer identification follows from that credit.
- The archive has 219 critical passages and 0 flagged passages.

The sample is too small for automatic approval or calibrated routing. The cooking edition and package estimates are excluded from the scoring reference.
