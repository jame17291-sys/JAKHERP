import re

filepath = "/Users/jameelkhabaze/JAKH/site/app.js"
with open(filepath, 'r') as f:
    code = f.read()

# 1. Update footerNote to "All rights reserved to JAKH 2026"
# In both English and Arabic objects
code = code.replace("footerNote: 'JAKH Riddles uses a secure cloud backend. Your progress, teams, and favorites are automatically synchronized across all of your devices.',", "footerNote: 'All rights reserved to JAKH 2026',")
code = code.replace("footerNote: 'JAKH Riddles uses a secure cloud backend. Your progress, teams, and favorites are automatically synchronized across all of your devices.',", "footerNote: 'جميع الحقوق محفوظة لـ JAKH 2026',", 1) # This might be tricky if I don't know the exact Arabic string I put in.

# Let's use a more robust regex for the footerNote replacement
# English:
code = re.sub(r"footerNote:\s*'JAKH Riddles uses a secure cloud backend.*?',", "footerNote: 'All rights reserved to JAKH 2026',", code)
# Arabic:
code = re.sub(r"footerNote:\s*'تستخدم JAKH Riddles.*?',", "footerNote: 'جميع الحقوق محفوظة لـ JAKH 2026',", code)

with open(filepath, 'w') as f:
    f.write(code)

print("Footer updated in app.js")
