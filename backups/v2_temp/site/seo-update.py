#!/usr/bin/env python3
"""Batch SEO update for all JAKH category pages."""
import json
import os
import glob

SITE_DIR = "/Users/jameelkhabaze/JAKH/site"
CATALOG_PATH = os.path.join(SITE_DIR, "data", "catalog.json")

with open(CATALOG_PATH) as f:
    catalog = json.load(f)

# Build lookup by slug
categories = {cat["slug"]: cat for cat in catalog["categories"]}

# Process each category HTML file
html_files = glob.glob(os.path.join(SITE_DIR, "*.html"))
updated = 0

for html_path in sorted(html_files):
    filename = os.path.basename(html_path)
    if filename == "index.html":
        continue
    
    slug = filename.replace(".html", "")
    cat = categories.get(slug)
    if not cat:
        print(f"  SKIP: {filename} (not in catalog)")
        continue
    
    title_en = cat["title"]["en"]
    desc_en = cat["description"]["en"]
    count = cat["count"]
    mode = cat["mode"]
    cluster_en = cat["cluster"]["en"]
    
    with open(html_path, "r") as f:
        html = f.read()
    
    # Skip if already updated
    if "og:image" in html:
        print(f"  SKIP: {filename} (already has og:image)")
        continue
    
    # Build extra SEO tags
    twitter_extra = (
        f'    <meta name="twitter:title" content="{title_en} — JAKH Riddles" />\n'
        f'    <meta name="twitter:description" content="{desc_en}" />\n'
        f'    <meta name="twitter:image" content="https://jakh.net/assets/og-image.png" />'
    )
    
    og_extra = (
        f'    <meta property="og:image" content="https://jakh.net/assets/og-image.png" />\n'
        f'    <meta property="og:image:width" content="1200" />\n'
        f'    <meta property="og:image:height" content="630" />\n'
        f'    <meta property="og:site_name" content="JAKH Riddles" />'
    )
    
    hreflang = (
        f'    <!-- Hreflang for bilingual SEO -->\n'
        f'    <link rel="alternate" hreflang="en" href="https://jakh.net/{filename}" />\n'
        f'    <link rel="alternate" hreflang="ar" href="https://jakh.net/{filename}" />\n'
        f'    <link rel="alternate" hreflang="x-default" href="https://jakh.net/{filename}" />'
    )
    
    schema_type = "Quiz" if mode == "quiz" else "CreativeWork"
    json_ld_obj = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": schema_type,
                "name": f"{title_en} — JAKH Riddles",
                "description": desc_en,
                "url": f"https://jakh.net/{filename}",
                "inLanguage": ["en", "ar"],
                "isPartOf": {"@id": "https://jakh.net/#website"},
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
    }
    json_ld_str = json.dumps(json_ld_obj, indent=4, ensure_ascii=False)
    json_ld_block = (
        f'    <!-- JSON-LD Structured Data -->\n'
        f'    <script type="application/ld+json">\n'
        f'    {json_ld_str}\n'
        f'    </script>'
    )
    
    insert_content = f'\n{twitter_extra}\n{og_extra}\n\n{hreflang}\n\n{json_ld_block}'
    
    # Insert after the twitter:card meta tag
    marker = '<meta name="twitter:card" content="summary_large_image" />'
    if marker in html:
        html = html.replace(marker, marker + insert_content, 1)
    
    with open(html_path, "w") as f:
        f.write(html)
    
    updated += 1
    print(f"  ✅ {filename} — {title_en}")

print(f"\nDone! Updated {updated} category pages with SEO enhancements.")
