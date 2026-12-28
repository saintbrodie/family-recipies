# The Cards We Keep

A digital archive of more than 200 recipes collected by an Appalachian Italian family in Fairmont, West Virginia. The collection pairs handwritten cards and printed clippings with searchable transcriptions and cooking drafts. Family memory credits Dorothy Preston with writing many of the cards.

**[Visit the collection](https://family-recipies.logansmith.me/)** · [Browse recipes](https://family-recipies.logansmith.me/Fairmont) · [Read the family story](https://family-recipies.logansmith.me/Story)

<p align="center">
  <a href="https://family-recipies.logansmith.me/recipes/sloppy-joes"><img src="exports/private/assets/thumb-sloppy-joes.jpg" alt="A handwritten Sloppy Joes recipe headed Dorothy Preston and dated February 15, 1977" width="680"></a>
  <br>
  <em>Dorothy Preston’s recipe sheet, February 15, 1977.</em>
</p>

## Explore the collection

- **Find a recipe** by name, ingredient, contributor, or photo number. Save favorites in your browser.
- **Follow a recipe back to its card.** The arrows beside ingredients and directions highlight the matching lines in the transcription or photograph. Some entries include alternate copies and notes on uncertain readings.
- **Share a correction or memory.** Use the form on a recipe page to suggest a credit, clarify a reading, or add family context.

## Run the reader locally

From a fresh clone, build and serve the published edition with Python 3 and a shell.

```sh
sh scripts/build-site.sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory site-dist
```

Open [localhost:8000](http://127.0.0.1:8000/). The local static preview supports browsing, search, and source links. Hosted feedback and shared favorites use Cloudflare Pages Functions and D1.

## How the archive works

| Path | Role |
| --- | --- |
| [`src/`](src/) | Python and Swift tools for image processing, OCR, review, and catalog generation |
| [`review/`](review/) | Recipe templates, styles, browser scripts, and the photo review interface |
| [`exports/private/`](exports/private/) | Generated HTML, scripts, styles, and card previews for the published reader |
| [`functions/`](functions/) and [`migrations/`](migrations/) | Cloudflare Pages APIs and D1 schemas for feedback, favorites, and featured recipes |

Cloudflare Pages builds and deploys from `main`. The [maintainer guide](MAINTAINERS.md) covers source review, catalog regeneration, deployment, and archive backups.
