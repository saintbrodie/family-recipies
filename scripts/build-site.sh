#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
source=exports/private
output=site-dist

rm -rf -- "$output"
mkdir -p "$output/assets" "$output/recipes"
cp "$source/Fairmont.html" "$source/Authors.html" "$source/Story.html" "$output/"
cp "$source/Fairmont.html" "$output/index.html"
cp "$source"/recipes/*.html "$output/recipes/"
cp "$source"/assets/*.jpg "$source/assets/kitchen.css" \
    "$source/assets/catalog.js" "$source/assets/recipe.js" "$source/assets/feedback.js" "$output/assets/"

cat > "$output/_headers" <<'EOF'
/*
  X-Robots-Tag: noindex
EOF

cat > "$output/_routes.json" <<'EOF'
{"version":1,"include":["/api/family-note/*"],"exclude":[]}
EOF

cat > "$output/404.html" <<'EOF'
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page not found · The Fairmont kitchen</title>
<h1>Page not found</h1>
<p><a href="/">Back to the recipes</a></p>
</html>
EOF
