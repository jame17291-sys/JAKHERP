# Training video audit — started 1 December 2026

**Why:** the owner reports that many of the Arabic training videos Codex published on 30 November
(ERP → Help → Training Library) are wrong: the picture often jumps back to the start of a step, and much
of the narration makes no sense. The owner's iPhone also shows "Error" instead of playing, for example on
*Project Template to Verified Task Dependencies* (`project-template-dependencies-lessons-01-05`).

**Status:** diagnosis only. Nothing live was changed. The live record of the library is on branch
`work/training-library-live-2026-11-30` (`handover/training-library-live-2026-11-30/`).

## What is known

- The videos, Arabic/English captions, narration text and Codex's recording/assembly tools are **not in Git**.
  They are on the owner's laptop (`Documents/Codex/2026-11-24/in/work/jakh-training/`, the Downloads
  library, `~/.codex/skills/jakh-erp-training-videos/`) and on the VM media disk `jakh-arabic-training-media`
  (`/srv/jakh-training-media/jakh-training/<lesson>/{video.mp4,ar.vtt,en.vtt,poster.jpg}`).
- Codex's "verified" status does not cover picture/speech agreement. Its Chrome audit
  (`evidence/installed-chrome-verification.json` on the live-record branch) checks only that each video
  loads at 2560×1440, can seek to the end, has caption tracks, and shows captions at up to three chapter
  points. Its handover says a complete watch-through was not done.
- Playback was only tested in desktop Chrome, never on an iPhone.
- Lesson `12.15` has chapter names that are single Arabic letters (`ن`, `ا`, `ا`); Codex's own catalogue
  check flagged it as suspect and it was published anyway.

## The checker

`scripts/training_video_audit.py` (Python 3.9+, ffmpeg/ffprobe; read-only). Run it on a copy or on the
originals; it never writes beside the videos.

```bash
# every video: format problems an iPhone refuses, plus picture jumps back to earlier footage
python3 scripts/training_video_audit.py <media-root> --out video-audit.json
# one course only
python3 scripts/training_video_audit.py <media-root> --only project-template-dependencies --out one.json
# narration as text, Arabic next to English, per lesson
python3 scripts/training_video_audit.py <media-root> --captions --out captions.md
# frames at given times, for a human look
python3 scripts/training_video_audit.py --sheet <video.mp4> --times 10,12.5,40 --out sheet.jpg
```

- `replays`: the picture cuts back and repeats a moving stretch already shown (both times given).
- `returns`: the picture cuts back to a still frame shown earlier; weaker, can be a deliberate return.
- `iphone_risks`: e.g. H.264 in 4:4:4 (`yuv444p`), which desktop Chrome plays and iPhones refuse.

Tested here only on synthetic video with a deliberate repeat and a 4:4:4 file. Not yet run on the real media.

## Next

1. Run the checker on the course in the owner's screenshot, read its captions and look at the flagged frames.
2. Run it on the whole library; list affected lessons.
3. Owner decides whether to hide the library on the demo until fixed.
4. Rebuild affected lessons (picture and narration) starting with one course for owner approval.
