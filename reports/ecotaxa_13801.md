# EcoTaxa project 13801 as a reference for CPICS organism groups

Project: [SFER_SEMBON_CPICS_deep_features](https://ecotaxa.obs-vlfr.fr/prj/13801) (CPICS on a CTD rosette, South
Florida Ecosystem Restoration / SE-MBON, Florida Keys and West Florida Shelf). Checked Dec 8, 2026.
It has 28,202 objects in 30 classes. 85.3% of the objects are validated, and the rest are predicted. Dates run from Dec 2022 to Jan 2025.

Script: `scripts/ecotaxa_13801.py` (standard library only). Outputs go to `data/ecotaxa/13801/`, which git ignores.

## 1. Access

- **No login is needed to read the project.** Anonymous calls to the EcoTaxa REST API
  (`https://ecotaxa.obs-vlfr.fr/api`) returned the project, its per-class counts, object queries with
  file names, and the image files from `/vault/`. No credentials were used.
- The endpoints the script uses:
  - `GET /projects/13801`: project metadata.
  - `GET /project_set/taxo_stats?ids=13801&taxa_ids=all`: validated, predicted and dubious counts per class.
  - `GET /taxon/{id}`: class name and lineage.
  - `POST /object_set/13801/query?fields=obj.orig_id,img.file_name,obj.depth_min`: object ids and image
    paths. The body `{"taxo": id, "statusfilter": "V"}` keeps validated objects only.
  - `GET https://ecotaxa.obs-vlfr.fr/vault/<file_name>`: the image PNG, about 60 KB each.
- I did not install `ecotaxa_py_client`. Plain HTTP is enough for reading. The client, or a logged-in
  **export job** (TSV plus images in one zip), is the better route for a bulk pull. That route probably needs an
  EcoTaxa account, but I have not checked.
- **Deep features:** the API does not give per-object CNN features for this project (`cnn_network_id` is
  empty, and the free columns are only the 13 morphometrics such as area, circularity and colour). The "deep features"
  in the title most likely describe how the project was classified, not data we can download. To get feature
  centroids, we embed the images ourselves (section 3).
- **Etiquette:** the script uses a generic user agent, waits 0.5 s between requests and sends no personal details.
  The API did not return a licence field. Before we reuse the images beyond internal reference, we should confirm
  with the project contact (NOAA AOML / SE-MBON, listed on the project page). It is a NOAA partner project.

## 2. Classes and mapping to our labeler groups

The group ids are from `GROUPS` in `labeler/Index.html`. V means validated, P means predicted. The full table is in
`data/ecotaxa/13801/classes.csv`. Re-run it with `python scripts/ecotaxa_13801.py classes`.

| EcoTaxa class (id) | V | P | Our group | Finer group | Note |
|---|---:|---:|---|---|---|
| Skeletonema (28223) | 8960 | 4 | phyto_colonial | diatom chain | |
| Bacillariophyta (11816) | 5618 | 0 | phyto_colonial | (mixed) | not resolved further: cells and chains mixed |
| Proboscia alata (56033) | 2371 | 1 | phyto_colonial | single diatom | long thin rods: **stick_like look-alike** |
| bubble (85060) | 64 | 1962 | not_organism | ring/bubble | mostly predicted |
| Guinardia striata (56062) | 111 | 1625 | phyto_colonial | diatom chain | mostly predicted |
| Copepoda (25828) | 1550 | 1 | crustacean | copepod | |
| Chaetoceros chain (85196) | 883 | 2 | phyto_colonial | diatom chain | |
| Appendicularia (85123) | 861 | 0 | gelatinous | appendicularian | |
| aggregates (93714) | 778 | 36 | not_organism | marine snow | |
| Trichodesmium (8976) | 463 | 0 | phyto_colonial | other colony | puffs, tufts and single trichomes; single trichomes look stick-like |
| detritus (84963) | 43 | 312 | not_organism | marine snow | mostly predicted |
| Neocalyptrella (28297) | 347 | 0 | phyto_colonial | single diatom | curved crescents and rods |
| faecal pellet (94584) | 321 | 1 | not_organism | marine snow | we have no pellet finer group; rod and oval shapes: **stick_like look-alike** |
| Guinardia (28299) | 315 | 5 | phyto_colonial | diatom chain | |
| Hydrozoa (12865) | 307 | 0 | gelatinous | cnidarian | |
| Coscinodiscus (28280) | 179 | 12 | phyto_colonial | single diatom | |
| Acantharia (93382) | 163 | 0 | protozoan | radiolarian/foraminiferan | |
| Pteropoda (92976) | 140 | 0 | other_organism | | we have no mollusc group |
| Polychaeta larvae (92872) | 111 | 0 | worm_like | polychaete | larvae only |
| Echinodermata (11509) | 105 | 1 | other_organism | | pluteus larvae; we have no group for them |
| Neoceratium (18758) | 106 | 0 | phyto_colonial | dinoflagellate | |
| Hemidiscus (94061) | 92 | 0 | phyto_colonial | single diatom | |
| nauplii (85116) | 64 | 0 | crustacean | nauplius | |
| Ostracoda (30815) | 48 | 4 | crustacean | other crustacean | |
| Chaetognatha (11514) | 50 | 1 | worm_like | chaetognath | |
| Ceratium (85708) | 0 | 18 | phyto_colonial | dinoflagellate | predicted only |
| Decapoda (45043) | 14 | 1 | crustacean | crustacean larva | larvae in the images |
| dubious (94035) | 3 | 0 | unsure_organism | | |
| house (85031) | 0 | 1 | not_organism | marine snow | appendicularian house |
| Pseudosolenia (85538) | 0 | 1 | phyto_colonial | single diatom | |

**Coverage by group.** Strong (hundreds or more validated): phyto_colonial, crustacean/copepod,
gelatinous/appendicularian, gelatinous/cnidarian, not_organism/marine snow. Usable (50–350): protozoan
(Acantharia only), worm_like (chaetognath, polychaete larvae), nauplius, dinoflagellate. Thin (<50 validated):
ostracod, decapod, bubble.

**Our groups with no EcoTaxa class here:** fish_like (fish egg, fish larva), cladoceran, ctenophore,
salp/doliolid, ciliate, foraminiferan (only Acantharia), adult polychaetes, not_organism/artifact,
needs_box, and stick_like (no class of its own, but see the look-alikes below).

**EcoTaxa classes we have no group for:** pteropods, echinoderm larvae, ostracods, faecal pellets and
Trichodesmium are all folded into wider groups above. Diatom genera are finer than our groups. If these show up
often in our cruises, consider adding finer groups for faecal pellet (under not_organism) and Trichodesmium (under
phyto_colonial).

**stick_like:** EcoTaxa classes most of our thin straight rods as real taxa: Proboscia alata (2,371 validated),
Neocalyptrella, Guinardia, single Trichodesmium trichomes and rod-shaped faecal pellets. The gallery for these
five classes is a direct guide for deciding when a "stick" can be given a group.

## 3. Getting good class representations: options

| Option | Cost | What it gives | Status |
|---|---|---|---|
| A. Reference gallery: 6 validated images per class, spread across cruise dates, each linked to EcoTaxa | ~150 images, ~10 MB, 2 min | Visual examples for labelers and for settling rules (stick_like, marine snow vs organism) | **Prototyped** |
| B. Few-shot prototypes: embed up to 100 validated images per class with our BioCLIP / DINOv2 (`cpics.embed`), average them per labeler group | ~2,500 images, ~150 MB; GPU minutes on the workstation | Per-group centroids in *our* feature space. Use nearest-centroid or kNN suggestions in place of, or alongside, the BioCLIP text prompts | **Prototyped** (section 4) |
| C. Bulk export and fine-tuning: all ~24k validated images as extra training data | ~1.5 GB; export probably needs a login | A trained classifier head | Only if B helps |
| D. EcoTaxa server-side deep features | none | not exposed for this project | Not available |

**Recommendation: A and B (both done).** The CPICS images come from a similar instrument and region,
so image prototypes should beat text prompts such as "a photo of Copepoda", especially for diatoms, Trichodesmium and
faecal pellets. Test B on clusters we have already labelled before it pre-fills anything.

### Prototype (A)

```bash
python scripts/ecotaxa_13801.py classes
python scripts/ecotaxa_13801.py gallery --per-class 6     # classes with >=10 validated objects
open data/ecotaxa/13801/gallery.html
```

The gallery covers 26 classes and 156 images. Each image comes from a different cruise date where the class
allows it. It is sorted by our group and finer group, and every image links back to its EcoTaxa object.
`gallery.csv` lists the object id, original id, date, depth and file. A spot check of faecal pellet, Proboscia,
Decapoda, Echinodermata, Trichodesmium and Neocalyptrella matched their classes.

## 4. Results for B: BioCLIP image prototypes vs. text prompts (Dec 8, 2026)

Reference set: 2,275 validated images (up to 100 per class, 26 classes, ~100 MB, Dec 2022 to Jan 2025), from
`python scripts/ecotaxa_13801.py gallery --per-class 100 --name refset`. Our pool is the 8,619 labeler
thumbnails (320 px) in `data/cpics_ml/organisms/labeler_data`, so no full ROIs or VM were needed. Embedding ran
with BioCLIP on an Apple-silicon Mac (MPS): about 2.5 min for the pool and under 1 min for the reference set.

```bash
python -m cpics.ecotaxa_protos embed-ref  --model bioclip
python -m cpics.ecotaxa_protos embed-pool --model bioclip
python -m cpics.ecotaxa_protos eval       --model bioclip   # -> data/ecotaxa/13801/proto_bioclip_{eval.json,pool.csv}
```

**Held-out test on EcoTaxa:** 5 folds, split by cruise month, so the test images come from cruises the reference
set did not include. The score is at our group level.

| Method | Accuracy | Balanced acc. | Crust. | Gelat. | Not org. | Other org. | Phyto | Protozoan | Worm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **kNN on image embeddings (k=10)** | **0.73** | **0.66** | 0.77 | 0.62 | 0.42 | 0.50 | 0.88 | 0.81 | 0.63 |
| Nearest class centroid | 0.71 | 0.62 | 0.72 | 0.54 | 0.47 | 0.47 | 0.86 | 0.63 | 0.69 |
| BioCLIP text prompts (what the labeler uses now) | 0.17 | 0.23 | 0.23 | 0.31 | 0.00 | 0.00 | 0.15 | 0.82 | 0.11 |

The text prompts send most CPICS images to *protozoan*, and the same bias appears in our pool: 4,545 of 8,619
objects get a protozoan zero-shot suggestion. Image prototypes are far better on CPICS images.

**On our pool:** there are no human group labels yet, so this is not scored.
- kNN suggestions by group: phyto_colonial 5,168, not_organism 1,030, crustacean 961, other_organism 564,
  worm_like 416, gelatinous 321, protozoan 159. They agree with the zero-shot suggestion for only 15% of objects.
- The vote share is low (median 0.30). Only 9% of objects get a vote share of 0.6 or more, which points to a
  domain gap: many of our images are blurrier or more amorphous than EcoTaxa's validated set.
- With nearest-centroid, "Neoceratium" took 33% of the pool, mostly blurry blobs and marine snow. kNN cuts that
  to 9%, so kNN is now the default.
- A visual check of 48 random pool objects found good calls for copepods, chaetognaths, rings/bubbles, decapod
  larvae and rod-shaped diatoms. Blurry blobs and marine snow were often called phytoplankton.

So the prototypes look like a clear upgrade over the text prompts. How far they can be trusted on our images has to
be measured on human labels before they pre-fill anything.

### Labeler suggestions (Dec 8, 2026)

The first kNN run on our pool sent blurry blobs, marine snow and rings to curved diatoms (Neocalyptrella,
Neoceratium): 132 of 192 clusters were suggested phyto_colonial, and a check of 10 of them found only ~3 right.
EcoTaxa's validated set has no blurry or ring classes. So `embed-local` adds our own human-triaged non-organism ROIs
(`labels/labels.csv` triage, none from the pool, one per duplicate group): 150 blurry, 150 marine snow, 150 ring and
48 artifact. With these in the reference set, pool suggestions are not_organism 3,978, phyto_colonial 3,137,
crustacean 614, worm_like 292, other_organism 286, gelatinous 206, protozoan 106.

`python -m cpics.ecotaxa_protos labeler` writes these into `labeler_data`, keeping the old zero-shot values. A
cluster is suggested only when at least half its images agree: 137 of 192 clusters (not_organism 74, phyto_colonial 55,
crustacean 3, protozoan 2, other 3), and 55 get none. A visual check of 16 clusters found blobs, snow, glare and
rings now correctly not_organism and diatoms correctly phyto. Rings and glare in clusters #154 and #180 are still called phyto.
`labeler/Index.html` now names the source ("EcoTaxa + our examples") and shows the closest example class and
vote share on hover.

## 5. Next steps

1. ~~Confirm the mapping~~: confirmed Dec 8, 2026, including the uncertain rows (Bacillariophyta mixed, faecal
   pellet → marine snow, Decapoda → crustacean larva, Echinodermata/Pteropoda → other_organism).
2. Decide whether the gallery (or a 2–3 image subset per group) goes into the labeler as a "show examples" panel,
   or into the Quick Guide. Check reuse terms with the project contact first.
3. Export the labeler's group labels (the Google Sheet "CPICS organism group labels" as CSV) to
   `labels/organism_groups/`. Then rerun `python -m cpics.ecotaxa_protos eval`, which scores kNN and zero-shot
   against them and suggests a vote-share threshold.
4. ~~Write the kNN suggestions into the labeler~~: done (above). Once human group labels exist, check them and
   tune `--min-share`. Our own labelled
   images can join the reference set to close the domain gap. Adding a blurry or marine-snow reference class would
   also stop blobs being called phytoplankton. Run DINOv2 (`--model dinov2`) as a comparison.
5. Look for other public CPICS projects on EcoTaxa that could fill fish_like, ctenophore, salp/doliolid and
   cladoceran. Project 13801's classifier lists base project 9989 (`SFER_SEMBON_CPICS_manual`), which can also be
   read anonymously: 11,464 objects, only 19% validated. Running `--project 9989 classes` is the cheapest next look.
