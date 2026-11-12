#!/usr/bin/env python3
"""Upgrade category page keywords and titles to be more SEO-competitive."""
import json, os, re

SITE_DIR = "/Users/jameelkhabaze/JAKH/site"

# Rich, targeted keywords per category (English + Arabic search terms)
CATEGORY_SEO = {
    "art-and-painters": {
        "title": "Art & Painters Quiz — Famous Artists, Paintings & Art History Questions",
        "keywords": "art quiz, painters trivia, famous paintings, art history questions, Mona Lisa quiz, Van Gogh trivia, art riddles, فن, رسامون, لوحات مشهورة, أسئلة فنية"
    },
    "biology": {
        "title": "Biology Quiz — Cells, Genetics, Ecology & Human Body Questions",
        "keywords": "biology quiz, human body questions, genetics trivia, cell biology, ecology quiz, evolution questions, أحياء, أسئلة أحياء, وراثة, خلايا"
    },
    "books-and-quotes": {
        "title": "Books & Quotes Quiz — Famous Authors, Novels & Literary Trivia",
        "keywords": "book quiz, famous quotes trivia, literature questions, novel quiz, author trivia, literary riddles, كتب, اقتباسات, أدب, أسئلة ثقافية"
    },
    "business-and-management": {
        "title": "Business & Management Quiz — Strategy, Finance & Leadership Questions",
        "keywords": "business quiz, management trivia, strategy questions, finance quiz, leadership test, MBA questions, إدارة أعمال, استراتيجية, قيادة, مالية"
    },
    "chemistry": {
        "title": "Chemistry Quiz — Elements, Reactions & Lab Science Questions",
        "keywords": "chemistry quiz, periodic table trivia, chemical reactions questions, elements quiz, lab science, organic chemistry, كيمياء, أسئلة كيمياء, عناصر, تفاعلات"
    },
    "civil-engineering": {
        "title": "Civil Engineering Quiz — Structures, Materials & Construction Questions",
        "keywords": "civil engineering quiz, structural engineering questions, construction trivia, concrete quiz, building design, هندسة مدنية, أسئلة هندسة, بناء"
    },
    "classic-riddles": {
        "title": "Classic Riddles — Brain Teasers, Puzzles & Trick Questions with Answers",
        "keywords": "classic riddles, brain teasers with answers, trick questions, puzzle riddles, riddles for adults, what am I riddles, ألغاز, حزازير, ألغاز صعبة, فوازير"
    },
    "coding-and-design": {
        "title": "Coding & Design Quiz — Programming, UI/UX & Software Development Questions",
        "keywords": "coding quiz, programming trivia, software development questions, UI UX quiz, web design test, HTML CSS JavaScript, برمجة, أسئلة برمجة, تصميم"
    },
    "electrical-engineering": {
        "title": "Electrical Engineering Quiz — Circuits, Power & Electronics Questions",
        "keywords": "electrical engineering quiz, circuits questions, electronics trivia, power systems quiz, هندسة كهربائية, دوائر كهربائية, أسئلة هندسة"
    },
    "flag-questions": {
        "title": "Flag Quiz — World Flags, Countries & National Symbols Questions",
        "keywords": "flag quiz, world flags game, country flags trivia, flag identification, guess the flag, national symbols, أعلام الدول, أسئلة أعلام, رموز وطنية"
    },
    "football": {
        "title": "Football Quiz — Rules, Players, World Cup & Soccer Trivia",
        "keywords": "football quiz, soccer trivia, World Cup questions, football rules, player trivia, Champions League, كرة القدم, أسئلة كرة قدم, كأس العالم"
    },
    "geography": {
        "title": "Geography Quiz — Countries, Capitals, Maps & World Trivia",
        "keywords": "geography quiz, world capitals, countries trivia, map questions, continent quiz, geography riddles, جغرافيا, أسئلة جغرافيا, عواصم, دول"
    },
    "geology": {
        "title": "Geology Quiz — Rocks, Minerals, Earth Science & Volcano Questions",
        "keywords": "geology quiz, rocks and minerals, earth science trivia, volcano questions, tectonic plates, fossil quiz, جيولوجيا, صخور, معادن, علوم الأرض"
    },
    "history": {
        "title": "History Quiz — World History, Empires, Wars & Famous Events Trivia",
        "keywords": "history quiz, world history trivia, ancient civilizations, war questions, empire quiz, famous events, تاريخ, أسئلة تاريخ, حضارات, حروب"
    },
    "infrastructure-systems": {
        "title": "Infrastructure Systems Quiz — Transport, Utilities & City Planning Questions",
        "keywords": "infrastructure quiz, city planning questions, transport systems, utilities trivia, urban design, بنية تحتية, أنظمة مدن, نقل"
    },
    "kids-riddles": {
        "title": "Kids Riddles & Puzzles — Fun Brain Teasers for Children of All Ages",
        "keywords": "kids riddles, riddles for children, easy brain teasers, fun puzzles for kids, word games children, ألغاز أطفال, حزازير أطفال, ألعاب ذكاء"
    },
    "law-middle-east": {
        "title": "Law Quiz — Legal Knowledge, Contracts & Middle East Legal Trivia",
        "keywords": "law quiz, legal trivia, contract law questions, Middle East law, court procedures, قانون, أسئلة قانونية, عقود, محاكم"
    },
    "math": {
        "title": "Math Riddles & Quiz — Logic Puzzles, Geometry, Probability & Brain Teasers",
        "keywords": "math riddles, math quiz, logic puzzles, geometry questions, probability trivia, math brain teasers, algebra quiz, ألغاز رياضيات, أسئلة رياضيات, هندسة, احتمالات"
    },
    "mechanical-engineering": {
        "title": "Mechanical Engineering Quiz — Machines, Thermodynamics & Design Questions",
        "keywords": "mechanical engineering quiz, machines trivia, thermodynamics questions, هندسة ميكانيكية, آلات, أسئلة هندسة"
    },
    "medical-questions": {
        "title": "Medical Quiz — Clinical Knowledge, Anatomy & Healthcare Questions",
        "keywords": "medical quiz, clinical knowledge test, anatomy questions, healthcare trivia, doctor quiz, طب, أسئلة طبية, تشريح, صحة"
    },
    "middle-east-history": {
        "title": "Middle East History Quiz — Ancient Civilizations, Islamic Golden Age & Regional Trivia",
        "keywords": "Middle East history quiz, Islamic Golden Age, Arab civilization, ancient Middle East, تاريخ الشرق الأوسط, حضارة عربية, تاريخ إسلامي"
    },
    "pharmacy": {
        "title": "Pharmacy Quiz — Medications, Dosage & Clinical Pharmacy Questions",
        "keywords": "pharmacy quiz, medication trivia, dosage questions, clinical pharmacy, pharmacology, صيدلة, أسئلة صيدلة, أدوية"
    },
    "philosophy": {
        "title": "Philosophy Quiz — Ethics, Logic, Thinkers & Big Ideas Questions",
        "keywords": "philosophy quiz, ethics questions, logic trivia, famous philosophers, فلسفة, أسئلة فلسفة, منطق, أخلاق"
    },
    "physical-and-life-sciences": {
        "title": "Physical & Life Sciences Quiz — Biology, Chemistry & Earth Science Questions",
        "keywords": "science quiz, life sciences questions, physical sciences trivia, biology chemistry, علوم, أسئلة علوم, علوم حياة"
    },
    "psychology": {
        "title": "Psychology Quiz — Behavior, Memory, Emotions & Mental Health Questions",
        "keywords": "psychology quiz, behavior questions, mental health trivia, memory quiz, emotions test, علم نفس, أسئلة علم نفس, سلوك"
    },
    "relationship-questions": {
        "title": "Relationship Quiz — Communication, Boundaries & Love Language Questions",
        "keywords": "relationship quiz, love language test, communication questions, couple trivia, أسئلة علاقات, تواصل, حب"
    },
    "science": {
        "title": "Science Quiz — Physics, Biology, Space & General Knowledge Questions",
        "keywords": "science quiz, general science trivia, physics questions, space quiz, science riddles, علوم, أسئلة علمية, فيزياء, فضاء"
    },
    "social-sciences": {
        "title": "Social Sciences Quiz — Sociology, Culture & Human Behavior Questions",
        "keywords": "social sciences quiz, sociology questions, culture trivia, human behavior, علوم اجتماعية, أسئلة ثقافة, سلوك بشري"
    },
    "software-and-computing": {
        "title": "Software & Computing Quiz — Programming, Systems & Technology Questions",
        "keywords": "software quiz, computing trivia, programming questions, technology test, برمجة, حاسوب, أسئلة تقنية, تكنولوجيا"
    },
    "space-and-astrology": {
        "title": "Space & Astronomy Quiz — Planets, Stars, Moon & Universe Questions",
        "keywords": "space quiz, astronomy trivia, planets questions, stars quiz, moon phases, universe facts, فضاء, كواكب, نجوم, فلك, أسئلة فضاء"
    },
    "story-mysteries": {
        "title": "Story Mystery Riddles — Yes/No Detective Puzzles & Lateral Thinking Games",
        "keywords": "story mystery riddles, lateral thinking puzzles, detective riddles, yes no game, mystery puzzles, ألغاز قصصية, ألغاز تحقيق, تفكير جانبي"
    },
    "tv-shows-trivia": {
        "title": "TV Shows Trivia Quiz — Series Questions, Characters & Episode Trivia",
        "keywords": "TV shows trivia, series quiz, TV characters questions, episode trivia, مسلسلات, أسئلة مسلسلات, تلفزيون, مسابقات"
    },
    "world-habits-and-etiquette": {
        "title": "World Customs & Etiquette Quiz — Cultural Habits, Greetings & Traditions",
        "keywords": "world customs quiz, etiquette trivia, cultural habits, greetings around world, عادات, تقاليد, آداب, ثقافات العالم"
    }
}

updated = 0
for slug, seo in CATEGORY_SEO.items():
    filepath = os.path.join(SITE_DIR, f"{slug}.html")
    if not os.path.exists(filepath):
        print(f"  SKIP: {slug}.html not found")
        continue
    
    with open(filepath, "r") as f:
        html = f.read()
    
    # Update title
    html = re.sub(
        r'<title>[^<]*</title>',
        f'<title>{seo["title"]} | JAKH Riddles</title>',
        html, count=1
    )
    
    # Update keywords
    html = re.sub(
        r'<meta name="keywords" content="[^"]*"',
        f'<meta name="keywords" content="{seo["keywords"]}"',
        html, count=1
    )
    
    # Also update og:title to match
    html = re.sub(
        r'<meta property="og:title" content="[^"]*"',
        f'<meta property="og:title" content="{seo["title"]}"',
        html, count=1
    )
    
    # Update twitter:title
    html = re.sub(
        r'<meta name="twitter:title" content="[^"]*"',
        f'<meta name="twitter:title" content="{seo["title"]}"',
        html, count=1
    )
    
    with open(filepath, "w") as f:
        f.write(html)
    
    updated += 1
    print(f"  ✅ {slug}.html")

print(f"\nDone! Upgraded keywords and titles on {updated} pages.")
