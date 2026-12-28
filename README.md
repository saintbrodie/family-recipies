# Family recipes · pilot

Open **Review Recipes.command** on this Mac or visit [the local review](http://127.0.0.1:8765/). The launcher starts a private loopback server if needed. Leave its Terminal window open during review. No model needs to be running to review photos.

## Read the private family edition

Open [The Fairmont kitchen](exports/private/Fairmont.html) locally in a browser. Keep the private folder together. Each recipe has a stable page under `recipes/`. The catalog uses local thumbnails and searches the cooking text, reviewed wording, names, source numbers and commentary without a server. Old links such as `Fairmont.html#cheese-ball` redirect to the corresponding recipe. The author directory and family story have separate pages. The arrows lead from cooking lines to highlighted source regions. The private site includes the edited pilot recipes and the production cooking drafts. Related cards and duplicate copies are grouped using data/production/recipe-groups.json. Leave the workspace photos directory in place to open the full original images from recipe pages. Two soup copies share a cooking entry. The three bread entries are historical records. Photos 0600 and 0609 are provisional supporting evidence outside the 24 approved pages.

Run `.venv/bin/python src/kitchen.py` to rebuild the offline reader and structured private JSON. The kitchen file under `data` holds editorial choices keyed by the first interval of each document group. Rows contain space-separated segment IDs followed by quantity, unit and ingredient, or direction text, then an optional note key. The compiled JSON expands these into named fields, alongside the reviewed lines and coordinates. The compiler checks for missing or repeated passages in approved batches and verifies that all production photos are placed. Production drafts reflect the latest saved source readings and keep the provisional status. For new reviews reconcile the groups and editorial rows, save a new immutable reference under `benchmarks/frozen` using the first 16 characters of its canonical digest, then update the reference key. Never change a frozen snapshot in place.

Ignore struck-through writing without adding placeholders. Keep clipped and unreadable passages visible. Preserve the original words and distinguish family credits from the identity of the writer. Record uncertain modern amounts as estimates with evidence, giving priority to other family copies. Neither inferred measurements nor personal commentary belong in the transcription or benchmark reference. Public export is a separate explicit selection.

On a recipe page, use **Favorite** to shortlist it and **Leave a note** to suggest who wrote the card, who contributed the recipe, or what should change. Use **Favorites** at the top of the catalog to see the shortlist. Suggestions stay separate from the recipe, the original wording, and confirmed authorship.

For archive-backed storage, start `.venv/bin/python src/server.py --port 8799` and open [the local family reader](http://127.0.0.1:8799/family/). This reader saves to `data/family-feedback.json`, which is included in archive backups. If you open the offline HTML directly, your browser holds the edits. Use **Revision notes** at the bottom of the catalog to download notes and favorites or import those files into the archive-backed reader.

## Host the recipe reader

Cloudflare Pages builds from `main` with `sh scripts/build-site.sh` and serves `site-dist` at [the family site](https://family-recipies.logansmith.me/). The hosted edition includes the edited pilot recipes, production cooking drafts, and their recipe-card previews, and is accessible by link without sign-in. Local-only links to full original photographs are omitted from the hosted build. Keep the set of pages and images in the deployment under editorial control. The complete local archive, raw JSON, archive feedback file, original photographs, and backups stay on the Mac.

On the hosted site, relatives can open a recipe and choose **Assign an author** or **Leave a note**. An author suggestion can identify the card writer, the recipe contributor, or both. A comment and the submitter’s name are optional when suggesting an author. The archive keeper reviews suggested names before editing the catalog credits. Each browser can save and edit its own feedback for a recipe. Hosted favorites still live in the browser.

Cloudflare Pages Functions save feedback in the production D1 database `fairmont-family-feedback` using the `FAMILY_NOTES` binding and migrations under `migrations/`. The archive keeper can view submissions in D1 Studio or run `sh scripts/export-d1-notes.sh` (with Wrangler signed in) to pull a private snapshot into `data/hosted-notes-snapshot.json` before any AI-assisted revision or local archive backup. Match suggestions to recipes by recipe ID, then review the `writer` and `credit` fields against the source. The public reader offers access to the visitor's own feedback. The publishable export is a separate selection of approved recipe text.

## Add another batch

The pilot benchmark stays fixed. For future intake, copy new originals with unused four-digit `IMG_####.JPG` names to the photos directory. Keep the original names and map conflicting filenames before intake. Never overwrite another image.

1. Run `.venv/bin/python src/batches.py` to check the existing inventory and list new photos without changing anything. Use `--register` to append verified files. Missing, changed or duplicate images stop registration.
2. Processing and review are separate from registration. Prepare aligned images, source views, OCR and review drafts in the established format. The review server and private page export include additional numeric JSON drafts under `benchmarks/references`. Benchmark assignments stay limited to the original pilot. The production OCR stage for new batches still needs validation.
3. After human approval, run `.venv/bin/python src/batches.py --freeze 0710 0711` with the actual new IDs. Use its reference in a new file under `data/batches/` with a unique name ending in .json. Include `reference`, `groups` in the same format as `config/groups.json`, and `recipes` and optional `ephemera` in the format of `data/kitchen.json`. Keep document IDs stable. Use a distinct profile in `data/people.json` for each contributor or printed source. Connections record a document, role and evidence line. The separate writers map accepts one confirmed person ID per photo. Dorothy Preston is credited at collection level from family memory. The name on the 1977 sheet connects both recipes while each retains its own contributor.
4. Run `.venv/bin/python src/kitchen.py` to incorporate the batch. It rejects duplicate pages, duplicate document IDs and changed approvals. Run the archive audit and backup again. Private exports stay on this Mac. For regression checks run the Python tests and, when Playwright is installed, `node tests/catalog.cjs` from this directory.

## Review the 24 photographs

1. Choose **All photos**. Select a line or the writing on the image. On a narrow screen choose **Detail** to magnify the region. The Source view uses the original photograph with rotation and perspective correction. Restored also applies gentle lighting adjustments.
2. Edit the wording directly. Keep original measures and spelling. Mark unreadable text with brackets. Select **Redraw region** and drag on the image to correct the highlight. **Add line** inserts a passage after the current selection.
3. Use **To check** for amounts, cooking instructions and doubtful readings. Select the passage first and compare it with the source before **Verify source**. A first click on another row selects it. A second click confirms it. An edit clears that check. Leave **Unsure** on unresolved readings or record a faithful gap such as [illegible]. Notes are private.
4. Check **All lines** and approve only when the whole page matches the photograph. Approval means the transcription is faithful. It does not mean the recipe is complete or tested. Use Notes to record names, pairings or problems. You can move to another photo at any time. Wait for Saved locally before closing.

Every save creates a local revision. Stale edits from another tab are rejected. Page titles are editorial labels. Original draft readings, normalized top-left image boxes in x/y/width/height order, source transforms and split assignments live under `benchmarks/references`. Review corrections live in `data/corrections`. Each page has a SHA-256 source link and a matrix mapping the aligned coordinates back to the rotated source. Multiply normalized points by the aligned image width and height first. The initial document links in `config/groups.json` refer to original passage IDs, so insertions or removals need reconciliation after review.

## Pilot boundaries

The 323 original JPEGs are private and may contain location metadata. The pilot has 24 restored and reviewed pages, plus two limited companion readings. The visual drafts include grouped lines, editorial brackets and approximate regions. Clipped neighboring text, decorative logos and most advertising copy outside the selected recipe areas are excluded. Comparisons should use matching content regions. No writer identities have been assigned.

See [measured pilot results](benchmarks/PILOT.md). All 24 pilot photos have been reviewed. The current comparison uses four development photos. The full benchmark, routing calibration, handwriting clustering and production processing remain separate work. The routing values in `config/pilot.json` are reserved for calibration. They never authorize an automatic approval.

## Local operations

Run from the project root. Python 3.12 is sufficient for the review server. A fresh restore can use `python3 src/server.py` directly. For image processing and tests, create an environment with `uv venv --python 3.12 .venv` and `uv pip install -r requirements.txt`. Apple Vision requires a Mac with Swift. LM Studio runs on loopback port 1234.

```sh
.venv/bin/python src/server.py
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python src/archive.py audit
.venv/bin/python src/archive.py backup
.venv/bin/python src/archive.py verify backups/pilot-initial.zip
.venv/bin/python src/archive.py restore backups/pilot-initial.zip ../restored-family-recipes
.venv/bin/python src/archive.py private
.venv/bin/python src/kitchen.py
.venv/bin/python src/archive.py publishable
```

The initial ZIP and its checksum sidecar are private, unencrypted and on the same disk. For protection from drive failure, keep both on a separate trusted volume. Run backup again after review to include new edits. Backups include original photographs, aligned and restored images, drafts, correction history, configuration, source, and cached readings. They omit the Python environment, external model weights and regenerated exports. Restoration checks each file and refuses an existing destination. Run the server from the restored directory with a different port if the original is open.

Private JSON contains the current review pages and notes. Publishable JSON defaults to an empty list. Release only after an explicit editorial review by listing a page, its exact approved revision, its public_title and selected lines (segment IDs) in `config/release.json`. The export includes only those ingredient/instruction texts and the public title. It rejects unresolved, unchecked critical or stale entries. No publishing or uploads occur.

## Reproducibility

```sh
.venv/bin/python src/local.py
swiftc src/vision.swift -o cache/vision
.venv/bin/python src/apple.py
bash src/trial.sh q4 gemma
.venv/bin/python src/report.py
```

The trial helper loads only named pilot instances and releases its own instances. It checks the loaded format before sending images. The Qwen3.8 family key can resolve to GGUF. Run its trial only with the 5-bit MLX variant selected in LM Studio. Keep MLX 1.16.1 or a verified compatible engine for Qwen4. Qwen4 uses prompted JSON and local schema validation. Qwen3.8 uses reasoning disabled. The model probes require two different randomized digit images. The cache is specific to input bytes, model file metadata, prompt, settings, runtime and adapter. For one already-probed pilot instance use `.venv/bin/python src/benchmark.py q4 0399` to run one page. There is no remote API fallback.

The original crop choices are reproducible from `config/pilot.json` with `src/images.py`, `src/references.py`, then `src/source.py`. Use a restored working copy for crop changes after review begins. The server reads saved images and does not need to regenerate them.

### Production OCR

The two vision-model assignments and review-draft quality thresholds are in `config/production.json`. Run the validation on the 20 remaining pilot IDs with `RECIPE_PHOTOS` set to that space-separated list and pass both model aliases to `src/trial.sh`. Run `.venv/bin/python src/validate_pipeline.py` to compare the inference records against the approved pilot. Results include full-text and number-sequence error rates and schema validity. These thresholds authorize review drafts only.

After a passing validation, run `.venv/bin/python src/production.py` with the local LM Studio server running on port 1234. It processes a short first batch, then the rest of the registered photos outside the pilot. Resume with the same command. It verifies the original and cached image hashes, reuses cached inference, checks the loaded model fingerprint and runtime against the validation, and skips existing review drafts. Inference results and per-photo review queues live under `data/production`. The pages appear in the review interface after reloading it. Where Apple Vision cannot match a line to a single region, the draft shows the full image and flags the line. Rotation, boundaries, pairing and all critical measurements require review. Production drafts enter the private and hosted family readers as provisional cooking drafts, while the publishable export remains a separate selection of explicitly approved recipe text.
