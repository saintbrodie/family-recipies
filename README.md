# The Cards We Keep

A family recipe archive from the Appalachian and Italian branches of our family in the Fairmont, West Virginia area. Each recipe can bring together a standardized cooking draft, the original wording, front and back card photos, and alternate family copies. Dorothy Preston, our great-grandmother, is credited as the main card writer based on family memory. Individual credits follow the evidence on the cards and in family feedback.

## Current collection

| Edition | Contents | Access |
| --- | --- | --- |
| [Private reader](http://127.0.0.1:8799/family/) | 216 recipes, 8 archive records, and 388 original photos across the collection | Local to this Mac |
| [Hosted family site](https://family-recipies.logansmith.me/) | 216 recipes and 8 archive records with card previews and transcriptions | Anyone with the link can browse and leave feedback |
| Publishable JSON | A separate selection of explicitly approved recipe text, currently empty | Generated locally from [config/release.json](config/release.json) |

Counts checked December 27, 2026. The latest 65-photo batch added 27 recipes to the private reader and supplied alternate versions or clearer photos for 16 existing entries. The 24 pilot photos have human-approved transcriptions. Most of the collection is presented as cooking drafts.

## Read and leave feedback

Start the private reader from the project root using Python 3.12.

```sh
.venv/bin/python src/server.py --port 8799
```

Open the [private reader](http://127.0.0.1:8799/family/). For offline browsing, open [index.html](exports/private/index.html) and keep its folder together. Choose **Recipes** to search for recipe names, ingredients, people, and photo numbers. On a recipe, use the arrow beside a line to find its source region, or open **Original wording & photographs** to see the cards and the transcription together.

- **Favorite** shortlists a recipe. Use **Favorites** in the catalog to review the shortlist. Hosted and offline favorites are specific to the browser. The local server saves favorites in the archive.
- **Assign an author** accepts an existing name or a new one. A family member can identify who wrote the card, who shared the recipe, or both. Their own name and a comment are optional. Author suggestions are private until the archive keeper reviews them and updates the recipe credit.
- **Leave a note** saves corrections and memories directly. Relatives can edit their submission from the same browser. The private reader stores feedback in `data/family-feedback.json`. Use **Revision notes** in the private catalog to import or export local feedback and favorites.

## Improve an existing recipe

1. Start from a relative’s note or an entry flagged by the [recipe audit](src/audit_recipes.py).
2. Read the relevant photo first. Compare the reverse and alternate copies before researching a missing detail. Read critical amounts, fractions, units, temperatures, and timings independently from the image. Model agreement helps prioritize review.
3. Keep the transcription faithful. Retain original spelling and measures, omit struck-through writing, and mark unreadable or clipped text in brackets. Put modern units, substitutions such as margarine for oleo, and estimates in the cooking version or a separate note. Attribute estimates and historical context to their evidence.
4. Record the correction at the appropriate layer. Use the photo review app for transcription or source-region edits. Use the editorial files for grouping, standardized ingredients, directions, and credits. Keep recipe IDs and existing links stable.
5. Rebuild the private reader, open the affected recipes, and test the ingredient and direction links back to the photos.

### Review a photo

Open [Review Recipes.command](Review%20Recipes.command) or visit [the photo review app](http://127.0.0.1:8765/) with the local server running on its default port. The reader server on port 8799 also serves the review app at its root. Use **Source** and **Restored** to compare views, and **Redraw region** to correct a highlighted source box. Select a line under **To check**, compare it with the photo, then select **Verify source**. Leave difficult readings marked **Unsure**. Approve the page after checking its transcription against the photo. Transcription approval records fidelity to the source.

### Where changes belong

| Material | Location |
| --- | --- |
| Original image bytes and inventory | `photos/` and `archive/inventory.json` |
| OCR drafts, source regions, and edit history | `benchmarks/references/` and `data/corrections/` |
| Front/back pairs, duplicate photos, variants, and source-only records | `data/production/recipe-groups.json` |
| Standardized ingredients and directions with source line IDs | [config/production-card-edits.json](config/production-card-edits.json) and `data/production/card-edits.json` |
| Earlier direction and completion decisions | `data/production/direction-edits.json` and `data/production/completion-edits.json` |
| Pilot recipe edits and approved follow-up batches | `data/kitchen.json` and `data/batches/` |
| Confirmed card writers, credited contributors, and printed sources | `data/people.json` |
| Generated private HTML and structured recipes | `exports/private/` |

Source regions use normalized top-left coordinates in x, y, width, height order. A whole-photo highlight means the exact line region needs review. If a transcription edit adds or removes line IDs, reconcile any group ranges and cooking rows that reference them. Store one confirmed writer per photo and use the separate credit roles to record who supplied a recipe or published a clipping. Preserve the frozen pilot reference under `benchmarks/frozen/`.

## Build, verify, and back up

For a fresh environment, create a Python 3.12 virtual environment and install the project's dependencies. Use Playwright with Chromium for the browser checks.

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python src/kitchen.py
.venv/bin/python -m unittest discover -s tests -v
node tests/catalog.cjs
.venv/bin/python src/archive.py audit
```

The catalog build checks source links and accounts for all processed photos. The archive audit checks original and derivative integrity. Create a new verified snapshot after substantial edits. The latest batch snapshot is `backups/batch-0709-0777.zip`.

```sh
.venv/bin/python src/archive.py backup
.venv/bin/python src/archive.py verify backups/batch-0709-0777.zip
.venv/bin/python src/archive.py restore backups/batch-0709-0777.zip ../restored-family-recipes
```

To refine missing source highlights after intake, run the following from the archive Mac. The alignment uses local Apple Vision and saves the coordinates separately in `data/production/source-highlights.json`. Pass photo IDs after `--close-gaps` to limit the run. Then rebuild the reader. When a line cannot be located reliably, the reader highlights its transcription alone.

```sh
swiftc -module-cache-path cache/swift-module-cache src/vision.swift -o cache/vision-regions
.venv/bin/python src/source_highlights.py --close-gaps
.venv/bin/python src/kitchen.py
```

Keep the ZIP and its SHA-256 sidecar together on a trusted volume. Snapshots contain private photos, drafts, corrections, configuration, and cached readings. They are unencrypted. Restore into a new directory and regenerate the reader with `src/kitchen.py`.

## Maintain the hosted edition

Cloudflare Pages builds `main` using [scripts/build-site.sh](scripts/build-site.sh) and serves `site-dist`. Use `.venv/bin/python src/kitchen.py --hosted /path/to/staging` to generate the HTML and previews, then copy them into `exports/private` in the release checkout. The [hosted preview policy](config/hosted-preview-policy.json) replaces selected photos with a notice and omits address lines from the hosted transcription and search. The private reader keeps the originals. Check the recipe count, estimate labels, existing URLs, source images, and feedback form before and after deployment.

Hosted feedback lives in Cloudflare D1, in `fairmont-family-feedback` under the `FAMILY_NOTES` binding. The archive keeper can read submissions in D1 Studio or export a private snapshot with Wrangler signed in.

The hosted **Favorite** button saves a recipe for that browser and counts it once toward the archive keeper’s suggestions. Earlier saves and votes are still available under **Favorites**. The API stores shared counts in the [favorites table](migrations/0003_family_favorites.sql).

To choose the homepage highlights, run [Manage Featured Recipes.command](Manage%20Featured%20Recipes.command) on the archive Mac. It opens the editor using the private key in `data/featured-editor.key`. After opening it once, use **Manage featured** on the hosted homepage in the same browser. Favorites help order the suggestions. The saved selection appears in **Featured Recipes**. Back up the private editor key with the archive.

```sh
sh scripts/export-d1-notes.sh
```

The script writes `data/hosted-notes-snapshot.json` and replaces the previous snapshot after a successful, valid export. Match submissions by recipe ID. Review `writer` as the proposed card writer, `credit` as the proposed recipe contributor, and `context` as the family’s note. Back up the snapshot with the archive when it is needed for a revision. Hosted feedback and browser favorites are stored separately from the recipe HTML.

The publishable JSON export is a different workflow. Add the exact approved photo revision, public title, and selected ingredient and instruction lines to [config/release.json](config/release.json), then run `.venv/bin/python src/archive.py publishable`. The output is `exports/publishable/recipes.json`.

## Local OCR and future intake

The existing archive can be reviewed and rebuilt from saved files. For a future batch, use unused `IMG_####.JPG` names, then run `src/batches.py` to check the inventory and `src/batches.py --register` to record new originals. Intake supports JPEGs and two-frame MPO files with a JPG extension. It preserves the original bytes and uses the first frame for OCR.

```sh
mkdir -p cache
swiftc src/vision.swift -o cache/vision
.venv/bin/python src/batches.py
.venv/bin/python src/batches.py --register
.venv/bin/python src/production.py
```

On the Mac Studio, Apple Vision prepares rotation and source regions. The current [production assignments](config/production.json) use Gemma 4 31B MLX as primary OCR and Qwen4 35B A3B MLX as the independent local model. LM Studio serves on port 1234. The pipeline checks the validated model fingerprints and runtime, reuses cached inference, and resumes from the drafts already saved. Use [the pilot benchmark](benchmarks/PILOT.md) and `src/validate_pipeline.py` when changing model assignments. Treat confidence as a routing signal and verify critical measurements against the photos before approving.

For new editorial batches, pair cards and identify duplicate copies and variants before rebuilding. A batch of human-approved pages can be frozen with `src/batches.py --freeze` followed by the approved photo IDs and registered in `data/batches/` with its groups and editorial rows.
