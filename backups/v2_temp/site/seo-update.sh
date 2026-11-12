#!/bin/bash
# SEO update script for all category pages
# Adds: OG image, hreflang, JSON-LD structured data, improved Twitter cards

SITE_DIR="/Users/jameelkhabaze/JAKH/site"
CATALOG="$SITE_DIR/data/catalog.json"

# Process each category HTML file (not index.html)
for html_file in "$SITE_DIR"/*.html; do
  filename=$(basename "$html_file")
  
  # Skip index.html (already updated)
  if [ "$filename" = "index.html" ]; then
    continue
  fi
  
  slug="${filename%.html}"
  
  # Extract category info from catalog.json using python
  cat_info=$(python3 -c "
import json, sys
with open('$CATALOG') as f:
    data = json.load(f)
for cat in data['categories']:
    if cat['slug'] == '$slug':
        title_en = cat['title']['en']
        desc_en = cat['description']['en']
        title_ar = cat['title']['ar']
        desc_ar = cat['description']['ar']
        emoji = cat['emoji']
        count = cat['count']
        mode = cat['mode']
        cluster_en = cat['cluster']['en']
        print(f'{title_en}|||{desc_en}|||{title_ar}|||{desc_ar}|||{emoji}|||{count}|||{mode}|||{cluster_en}')
        break
" 2>/dev/null)
  
  if [ -z "$cat_info" ]; then
    echo "SKIP: $filename (not in catalog)"
    continue
  fi
  
  IFS='|||' read -r title_en _ desc_en _ title_ar _ desc_ar _ emoji _ count _ mode _ cluster_en <<< "$cat_info"
  
  # Build the new head content using Python for proper escaping
  python3 << 'PYEOF'
import json, sys, re

slug = "$slug"
filename = "$filename"

with open("$CATALOG") as f:
    data = json.load(f)

cat = None
for c in data["categories"]:
    if c["slug"] == slug:
        cat = c
        break

if not cat:
    print(f"SKIP: {filename}")
    sys.exit(0)

title_en = cat["title"]["en"]
desc_en = cat["description"]["en"]
title_ar = cat["title"]["ar"]
count = cat["count"]
mode = cat["mode"]
cluster_en = cat["cluster"]["en"]
emoji = cat["emoji"]

# Read the HTML file
with open(f"$SITE_DIR/{filename}", "r") as f:
    html = f.read()

# Build replacement head
og_image_tag = '    <meta property="og:image" content="https://jakh.net/assets/og-image.png" />\n    <meta property="og:image:width" content="1200" />\n    <meta property="og:image:height" content="630" />\n    <meta property="og:site_name" content="JAKH Riddles" />'

hreflang_tags = f'    <!-- Hreflang -->\n    <link rel="alternate" hreflang="en" href="https://jakh.net/{filename}" />\n    <link rel="alternate" hreflang="ar" href="https://jakh.net/{filename}" />\n    <link rel="alternate" hreflang="x-default" href="https://jakh.net/{filename}" />'

twitter_extra = f'    <meta name="twitter:title" content="{title_en} — JAKH Riddles" />\n    <meta name="twitter:description" content="{desc_en}" />\n    <meta name="twitter:image" content="https://jakh.net/assets/og-image.png" />'

schema_type = "Quiz" if mode == "quiz" else "CreativeWork"
json_ld = json.dumps({
    "@context": "https://schema.org",
    "@graph": [
        {
            "@type": schema_type,
            "name": f"{title_en} — JAKH Riddles",
            "description": desc_en,
            "url": f"https://jakh.net/{filename}",
            "inLanguage": ["en", "ar"],
            "isPartOf": {"@id": "https://jakh.net/#website"},
            "numberOfQuestions": count,
            "educationalLevel": "beginner to advanced",
            "about": {"@type": "Thing", "name": title_en},
            "provider": {
                "@type": "Organization",
                "name": "JAKH Riddles",
                "url": "https://jakh.net/"
            }
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://jakh.net/"},
                {"@type": "ListItem", "position": 2, "name": cluster_en, "item": "https://jakh.net/#categories"},
                {"@type": "ListItem", "position": 3, "name": title_en, "item": f"https://jakh.net/{filename}"}
            ]
        }
    ]
}, indent=6)

json_ld_block = f'    <!-- JSON-LD Structured Data -->\n    <script type="application/ld+json">\n    {json_ld}\n    </script>'

# Insert after the twitter:card meta tag
insert_after = '<meta name="twitter:card" content="summary_large_image" />'
insert_content = f'\n{twitter_extra}\n{og_image_tag}\n\n{hreflang_tags}\n\n{json_ld_block}'

html = html.replace(insert_after, insert_after + insert_content, 1)

with open(f"$SITE_DIR/{filename}", "w") as f:
    f.write(html)

print(f"DONE: {filename} — {title_en}")
PYEOF

done
