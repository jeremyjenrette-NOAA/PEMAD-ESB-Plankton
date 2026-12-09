# CPICS organism-group labeler

Labels likely organisms to a group (Crustacean, Gelatinous, Worm-like, Fish-like, Protozoan / Rhizaria,
Phytoplankton/colonial, Other, Unsure, Not an organism, Stick-like), one visual cluster at a time, with batch labeling.
Expert and needs-box are flags that go with any group.
Group list: `docs/annotation_rules_v1.1.md`.

Files: `Index.html` (the page), `Code.gs` (Google Apps Script back end), this README.
Data: the `labeler_data/` folder made by `scripts/organisms_workstation.sh`
(`manifest.json` + `clusters/c0001.json` …, about 20 MB for the 8,619-object pool).

## How labeling works

- Each cluster shows ~45 similar-looking images. A white dot marks objects a person already called an organism.
- Click images to select them (Shift-click for a range), then press a group key **1–9**, or **S** for *Stick-like* (a thin, straight
  rod or stick whose group cannot be told from the image; finer groups Bacillariophyta, Skeletonema, Proboscia). Hover a group button to see what it covers; the
  button suggested for the cluster is marked "suggested" (see *Suggestions* below).
- With **nothing selected**, a group key labels **every unlabeled image** in the cluster. So: label the odd ones
  out first, then press the cluster's main group once.
- Finer group, species and note (bottom bar) are applied to whatever you label next, then cleared. After picking
  a finer group, press **Enter** to label with it (its group is implied). Press **Enter** or **Esc** in a text box
  to get back to the labeling keys. The finer-group menu is sorted by group and shows each group's key.
- **Confidence:** the slider in the bottom bar (0 to 1, default 1 = sure) goes on the next label you set, then
  returns to 1. **[** and **]** move it by 0.1 without the mouse. A label below 1 shows its confidence after the
  label text, e.g. "Crustacean · copepod (0.6)". To change the confidence of a label, set the slider and press the
  group key again on those images. Labels made before this existed count as 1.
- **Flags:** **F** = expert flag, **B** = needs box (an organism is there but small or sharing the frame, so it
  should be boxed in the detection phase). With labeled images selected, F or B switches the flag on those labels
  straight away; otherwise it is set for the next images you label. Flagged tiles show an "expert" or "box" badge.
  (*Organism needs box* used to be group **0**; older labels with it still show as "Organism needs box (old label)".)
- When a cluster is finished the **Next cluster** button turns green; press **N**.
- **Undo:** Ctrl+Z (Cmd+Z) or the Undo button reverses your last action, as many steps back as you like within
  the session.
- **Remove your label:** select the images and press Del (or "Remove my label"). Other people's labels stay.
- **Labels are per person.** Each person has their own label on an image; labeling an image someone else labeled
  adds yours next to theirs and never replaces it. Pressing a group key on an image you already labeled changes
  your label only, and F, B and Del likewise act on your own labels only. Everyone sees everyone's labels (the page
  checks for new ones every 20 s and whenever you open a cluster): a tile shows one line per person, the name
  (highlighted "you" for your own) and then the label; with more than three, hover for the rest. Hover a tile for
  everyone's full label, flags and note.
- **Disagreements:** a **≠** badge marks images whose labels from different people are in different groups. **D**
  (or "Select disagreements") selects them in the current cluster; the cluster hint and the side panel count them.
- **Done means labeled by** (side panel): *anyone* (default) splits the work, so an image counts as done once
  anyone labels it. *me* is for independent second opinions: an image counts as done only once you label it, so
  U, the no-selection group key, cluster progress and Next cluster all follow your own labels (other people's
  labels still show).
- Each tile shows its approximate length in the top-right corner (from the CPICS scale, 3.45 µm per pixel); hover
  or enlarge it for length × width. The sizes come from `python -m cpics.organisms sizes`.
- Double-click an image to enlarge it. **A** select all, **U** select unlabeled, **Esc** clear, **N** next cluster.

## Suggestions

Suggestions are hints, not labels. Since Dec 8, 2026, each image gets the group of its 10 closest **reference
examples** (BioCLIP image embeddings). The examples are about 2,300 validated images from EcoTaxa project 13801 (a
NOAA AOML / SE-MBON CPICS project in Florida) plus about 500 of our own human-triaged blurry, marine-snow, ring and
artifact images. Hovering an image shows its suggestion, the closest example class (e.g. "Proboscia alata") and the
share of the vote. A cluster gets a suggested group only when at least half its images agree; otherwise the header
says "no suggestion". On held-out EcoTaxa cruises this is right ~73% of the time at group level, against ~17%
for the earlier BioCLIP text prompts. They have not been checked against our own labels yet.

The page no longer shows the first-pass screening score ("model p(organism)"). That model only chose which
images entered the pool, so showing it beside a "Not an organism ?" suggestion was confusing. It is still in the
data as `p`.

Known weak spots: rings and glare can still be suggested as phytoplankton (curved diatoms), and EcoTaxa has no
fish-like, ctenophore, salp/doliolid, cladoceran or ciliate examples, so those are never suggested. Details:
`reports/ecotaxa_13801.md`. To regenerate (old BioCLIP suggestions are kept as `zs`/`zs2` in the data):

    python -m cpics.ecotaxa_protos eval    --model bioclip
    python -m cpics.ecotaxa_protos labeler --model bioclip   # rewrites data/cpics_ml/organisms/labeler_data

Then upload the new `labeler_data` to the Drive folder, replacing `manifest.json` and `clusters/`.

## Option A: Google Apps Script (shared, live; recommended for 3+ labelers)

One-time setup by Jeremy (~15 minutes):

1. Upload the `labeler_data` folder to Google Drive (keep the folder structure). Open it and copy the folder ID
   from the address bar (the part after `/folders/`).
2. Go to <https://script.google.com> → **New project**. Name it "CPICS organism groups".
3. Replace the contents of `Code.gs` with this repo's `labeler/Code.gs`, and paste the folder ID into
   `DATA_FOLDER_ID`.
4. **+ (Add a file) → HTML**, name it `Index` (no extension), and paste in `labeler/Index.html`.
5. **Deploy → New deployment → Web app.** *Execute as:* **Me**. *Who has access:* **Anyone within
   [your organisation]**, or **Anyone with a Google account** if a labeler is outside it. Authorise when asked
   (Drive read, Sheets).
6. Send the web-app URL to the labelers. Each person types their name once (top bar); it is stored in their
   browser and on every label row.

Labels go to a Google Sheet, "CPICS organism group labels", created in your Drive on first save. The `labels`
tab is a log: one row per change (`action` = label, flag, remove or undo; `labeled_by` = whose label it is;
`changed_by` = who made the change). The newest row per object **and labeler** is that person's current label; a
blank `group` means they removed it. (Rows written before labels became per person may have a blank
`labeled_by` on a removal; that removal cleared every label on the object, as it did then.) The CSV export has one
row per person per image, with `confidence` (0-1), plus `n_labels` (how many people labeled it) and `groups_agree`. After updating `Code.gs`, an existing sheet gets the new `confidence` column on first use (older rows stay blank and count as 1). Because the app runs as you, labelers do not need access to
the Drive folder or the sheet. If the sheet cannot be reached, labels wait in the labeler's browser and are sent
when it is back.

To update the page later: paste the new `Code.gs` (put your folder ID back into `DATA_FOLDER_ID`) and `Index` into the Apps Script project, then **Deploy →
Manage deployments → Edit (pencil) → Version: New version → Deploy**. The web-app URL stays the same.

**Start labeling over:** in the Apps Script editor choose `resetLabels` in the function menu and press **Run**.
The current `labels` tab is renamed `archive_<date>` (kept, not deleted), a new empty one is made, and every open
labeler page clears itself within ~20 seconds. Updating from the first version of the labeler does this
automatically (its sheet has different columns).

## Option B: offline (no accounts; fine for 1–2 labelers)

1. Copy `Index.html` into the `labeler_data` folder as `index.html`.
2. In that folder run `python3 -m http.server 8000` and open <http://localhost:8000> (opening the file directly
   does not work: browsers block it from reading the cluster files).
3. Labels are saved in that browser. When done, press **Export labels (CSV)** and send the CSV to Jeremy.

## After labeling

Put the exported CSVs (or a CSV download of the sheet) in `labels/organism_groups/` and run the import /
agreement scripts (to be added: merge, agreement between labelers, and the first group classifier).
