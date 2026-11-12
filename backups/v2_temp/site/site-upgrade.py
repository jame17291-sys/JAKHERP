import re

app_path = "/Users/jameelkhabaze/JAKH/site/app.js"
with open(app_path, 'r') as f:
    app_js = f.read()

# Update footerNote
app_js = re.sub(r"footerNote:\s*'JAKH Riddles uses a secure cloud backend.*?',", "footerNote: 'All rights reserved to JAKH 2026',", app_js)
app_js = re.sub(r"footerNote:\s*'تستخدم JAKH Riddles نظاماً سحابياً آمناً.*?',", "footerNote: 'جميع الحقوق محفوظة لـ JAKH 2026',", app_js)

with open(app_path, 'w') as f:
    f.write(app_js)

css_path = "/Users/jameelkhabaze/JAKH/site/styles.css"
with open(css_path, 'r') as f:
    styles_css = f.read()

responsive_css = """
/* --- Mobile Responsive Performance Guard --- */
@media (max-width: 600px) {
  html, body {
    overflow-x: hidden !important;
    width: 100% !important;
    position: relative;
  }
  .shell {
    width: 100% !important;
    padding-inline: 1rem !important;
    box-sizing: border-box !important;
  }
  #categorySearchInput, .search-field {
    width: 100% !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
  }
  .chip-row {
    flex-wrap: nowrap !important;
    overflow-x: auto !important;
    width: 100% !important;
    display: flex !important;
    padding-bottom: 0.5rem;
    -webkit-overflow-scrolling: touch;
  }
  .hero-copy, .section-block, .control-panel {
    padding: 1rem !important;
    width: 100% !important;
    box-sizing: border-box !important;
  }
}
"""

if "Mobile Responsive Performance Guard" not in styles_css:
   with open(css_path, 'a') as f:
       f.write(responsive_css)

print("Frontend upgrade script complete.")
