import re

filepath = "/Users/jameelkhabaze/JAKH/site/styles.css"
with open(filepath, 'r') as f:
    css = f.read()

# Fix search field and cluster overflow
css = css.replace(".search-field input { width: 100%; }", ".search-field input { width: 100%; max-width: 100%; box-sizing: border-box; }")

# Add mobile specific overrides at the end
mobile_overrides = """
@media (max-width: 768px) {
  .control-panel, .section-block, .hero-copy, .hero-panel {
    max-width: 100vw !important;
    overflow-x: hidden !important;
    box-sizing: border-box !important;
  }
  .chip-row {
    flex-wrap: nowrap !important;
    overflow-x: auto !important;
    width: 100% !important;
    -webkit-overflow-scrolling: touch;
    padding-bottom: 0.5rem;
  }
  #categorySearchInput, .search-field {
    width: 100% !important;
    max-width: 100% !important;
  }
}
"""
if "@media (max-width: 768px)" not in css:
    css += mobile_overrides
else:
    # Append to existing media query or just add another block
    css += mobile_overrides

with open(filepath, 'w') as f:
    f.write(css)

print("CSS mobile fixes applied.")
