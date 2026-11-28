# Training Library

ERP users open the library from **Help & Product Information**. OPS links to the same page on the hosted demo. The public website can continue to show product previews.

## Deploying the catalog

Use the target ERP's current release and backup process. Upgrade the `jakh_branding` addon to load the Help link and catalog page. The OPS staff link is a change to the CRM frontend. Publish it after the ERP route and media have passed verification.

Training media belongs in the ERP application's private data directory under `jakh-training/`. Use the application user's existing data-directory permissions. Keep the finished videos and subtitles in the private release artifact or approved media store.

```text
jakh-training/
  tender-course-part-one/
  tender-course-intake/
  tender-course-estimate/
  tender-course-approval/
  tender-course-handover/
  tender-course-award/
  tender-course-budget/
  tender-course-task/
  tender-course-locations/
  tender-course-contract/
  tender-course-site-store/
  tender-course-demand/
  tender-course-requisition/
  tender-course-pricing/
  tender-course-confirm/
  tender-course-receipt/
  cost-recovery-cvr/
  cost-recovery-threshold/
  project-task/
    video.mp4
    poster.jpg
    ar.vtt
    en.vtt
  contract-rfi/
  material-request/
  maintenance-create/
  maintenance-close/
  site-diary/
```

The continuous Tender to Handover Part 1 video combines the first ten new exercises with ten Arabic chapter markers. It covers tender intake through site-store setup. The individual lessons remain selectable by task.

Each lesson needs the same four files. The catalog displays complete lessons. Internal ERP sign-in is required for playback, captions, and posters. During a rehearsal, verify the Help link in both languages, play each video and seek within it, switch both caption tracks, and test that a signed-out request cannot fetch the video.

Future lessons add a translated catalog entry in `jakh_branding/controllers/training.py` and use the same four-file layout. On a demo with a nightly database restore, include the addon upgrade in the reset baseline and keep the private media directory outside the database and filestore that the reset replaces. Verify the Help route and video playback after a reset.
