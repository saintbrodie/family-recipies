#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
source=exports/private
output=site-dist

rm -rf -- "$output"
mkdir -p "$output/assets" "$output/recipes"
cp "$source/index.html" "$source/Fairmont.html" "$source/Authors.html" "$source/Story.html" "$output/"
if [ -f "$source/_redirects" ]; then
    cp "$source/_redirects" "$output/_redirects"
fi
for page in "$source"/recipes/*.html; do
    sed 's|<a class="local-photo" href="\.\./\.\./\.\./photos/IMG_[0-9][0-9][0-9][0-9]\.JPG" target="_blank" rel="noreferrer">Full original photo ↗</a>||g' "$page" > "$output/recipes/$(basename "$page")"
done
cp "$source"/assets/*.jpg "$source/assets/kitchen.css" "$source"/assets/kitchen-*.css "$source"/assets/recipe-*.js \
    "$source"/assets/catalog-*.js "$source"/assets/feedback-*.js "$source"/assets/featured-*.js \
    "$source"/assets/cards-*.js "$source/assets/recipe-ids.json" "$source/assets/recipe-box-hero.webp" \
    "$source/assets/catalog.js" "$source/assets/recipe.js" "$source/assets/feedback.js" "$output/assets/"

cat > "$output/_headers" <<'EOF'
/*
  X-Robots-Tag: noindex
EOF

cat > "$output/_routes.json" <<'EOF'
{"version":1,"include":["/api/family-note/*","/api/favorites","/api/featured"],"exclude":[]}
EOF

cat > "$output/404.html" <<'EOF'
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page not found · The Cards We Keep</title>
<h1>Page not found</h1>
<p><a href="/">Back to the recipes</a></p>
</html>
EOF
