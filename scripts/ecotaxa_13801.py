"""Pull class lists and a small reference gallery from a public EcoTaxa project (default 13801,
SFER_SEMBON_CPICS_deep_features) and map its classes to our labeler groups.

    python scripts/ecotaxa_13801.py classes                 # class table + group mapping (30 small API calls)
    python scripts/ecotaxa_13801.py gallery --per-class 6   # N validated images per class + gallery.html
    python scripts/ecotaxa_13801.py gallery --per-class 100 --name refset   # reference set for prototypes (~150 MB)

No login: project 13801 is readable anonymously. Requests use a generic user agent and pause between calls.
Outputs go to data/ecotaxa/<project>/ (git-ignored): classes.csv, gallery/<taxon_id>/*.png, gallery.csv,
gallery.html. Only standard library is used.
"""
import argparse
import csv
import html
import json
import random
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

API = "https://ecotaxa.obs-vlfr.fr/api"
VAULT = "https://ecotaxa.obs-vlfr.fr/vault"
UA = "Mozilla/5.0 (compatible; research-client)"
PAUSE = 0.5  # seconds between requests
ROOT = Path(__file__).resolve().parents[1]

# EcoTaxa taxon id -> (labeler group id, finer group or '', note). Group ids are those of GROUPS in labeler/Index.html.
MAPPING = {
    28223: ("phyto_colonial", "diatom chain", "Skeletonema chains"),
    11816: ("phyto_colonial", "", "Bacillariophyta, not resolved further: single cells and chains mixed"),
    56033: ("phyto_colonial", "single diatom", "Proboscia alata: long thin rod; a stick_like look-alike"),
    85060: ("not_organism", "ring/bubble", "bubble"),
    56062: ("phyto_colonial", "diatom chain", "Guinardia striata: rod chains; a stick_like look-alike"),
    25828: ("crustacean", "copepod", ""),
    85196: ("phyto_colonial", "diatom chain", "Chaetoceros chain"),
    85123: ("gelatinous", "appendicularian", ""),
    93714: ("not_organism", "marine snow", "aggregates"),
    8976: ("phyto_colonial", "other colony", "Trichodesmium colonies (cyanobacteria): puffs and tufts of rods"),
    84963: ("not_organism", "marine snow", "detritus (mostly predicted, few validated)"),
    28297: ("phyto_colonial", "single diatom", "Neocalyptrella: large rod-shaped diatom; a stick_like look-alike"),
    94584: ("not_organism", "marine snow", "faecal pellet: no finer group of ours; often rod-shaped, so a stick_like look-alike"),
    28299: ("phyto_colonial", "diatom chain", "Guinardia (genus)"),
    12865: ("gelatinous", "cnidarian", "Hydrozoa"),
    28280: ("phyto_colonial", "single diatom", "Coscinodiscus (disc)"),
    93382: ("protozoan", "radiolarian/foraminiferan", "Acantharia"),
    92976: ("other_organism", "", "Pteropoda: no mollusc group of ours"),
    92872: ("worm_like", "polychaete", "polychaete larvae"),
    11509: ("other_organism", "", "Echinodermata (larvae): no group of ours"),
    18758: ("phyto_colonial", "dinoflagellate", "Neoceratium"),
    94061: ("phyto_colonial", "single diatom", "Hemidiscus"),
    85116: ("crustacean", "nauplius", ""),
    30815: ("crustacean", "other crustacean", "Ostracoda: no finer group of ours"),
    11514: ("worm_like", "chaetognath", ""),
    85708: ("phyto_colonial", "dinoflagellate", "Ceratium (predicted only)"),
    45043: ("crustacean", "crustacean larva", "Decapoda: mostly larvae in CPICS; check"),
    94035: ("unsure_organism", "", "EcoTaxa 'dubious' (detritus>dubious); 3 objects"),
    85031: ("not_organism", "marine snow", "appendicularian house (1 predicted object)"),
    85538: ("phyto_colonial", "single diatom", "Pseudosolenia (1 predicted object)"),
}


def get(url, data=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Content-Type": "application/json"},
                                 data=json.dumps(data).encode() if data is not None else None)
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read()
    time.sleep(PAUSE)
    return body


def get_json(url, data=None):
    return json.loads(get(url, data))


def out_dir(project):
    d = ROOT / "data" / "ecotaxa" / str(project)
    d.mkdir(parents=True, exist_ok=True)
    return d


def cmd_classes(args):
    p = args.project
    proj = get_json(f"{API}/projects/{p}")
    stats = get_json(f"{API}/project_set/taxo_stats?ids={p}&taxa_ids=all")
    rows = []
    for s in stats:
        tid = s["used_taxa"][0]
        t = get_json(f"{API}/taxon/{tid}")
        g, sub, note = MAPPING.get(tid, ("?", "", "not mapped yet"))
        rows.append(dict(taxon_id=tid, name=t["display_name"], lineage=" > ".join(t["lineage"][:4]),
                         n_validated=s["nb_validated"], n_predicted=s["nb_predicted"], n_dubious=s["nb_dubious"],
                         group=g, finer_group=sub, note=note))
    rows.sort(key=lambda r: -(r["n_validated"] + r["n_predicted"]))
    d = out_dir(p)
    with open(d / "classes.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (d / "project.json").write_text(json.dumps({k: proj.get(k) for k in
                                                ("projid", "title", "instrument", "objcount", "pctvalidated",
                                                 "status", "comments")}, indent=1))
    print(f"{proj['title']}: {int(proj['objcount'])} objects, {proj['pctvalidated']:.1f}% validated, "
          f"{len(rows)} classes -> {d / 'classes.csv'}")
    for r in rows:
        print(f"{r['taxon_id']:>6} {r['name'][:28]:28} V={r['n_validated']:>5} P={r['n_predicted']:>5} "
              f"-> {r['group']}/{r['finer_group']}")


def cmd_gallery(args):
    p, n = args.project, args.per_class
    d = out_dir(p)
    classes = list(csv.DictReader(open(d / "classes.csv")))
    rng = random.Random(args.seed)
    gal = []
    for c in classes:
        if int(c["n_validated"]) < args.min_validated:
            continue
        tid = c["taxon_id"]
        res = get_json(f"{API}/object_set/{p}/query?fields=obj.orig_id,img.file_name,obj.depth_min"
                       f"&window_start=0&window_size=5000", {"taxo": tid, "statusfilter": "V"})
        # spread picks across dates (orig_id starts YYYYMMDD; the project has one EcoTaxa sample) so the
        # examples are not all from one cruise
        by_sample = defaultdict(list)
        for oid, det in zip(res["object_ids"], res["details"]):
            by_sample[det[0][:8]].append((oid, *det))
        for v in by_sample.values():
            rng.shuffle(v)
        samples = list(by_sample)
        rng.shuffle(samples)
        picks, i = [], 0
        while len(picks) < n and any(by_sample[s] for s in samples):
            s = samples[i % len(samples)]
            if by_sample[s]:
                picks.append((s, *by_sample[s].pop()))
            i += 1
        gdir = d / args.name / tid
        gdir.mkdir(parents=True, exist_ok=True)
        for sid, oid, orig, fname, depth in picks:
            dest = gdir / f"{oid}.png"
            if not dest.exists():
                dest.write_bytes(get(f"{VAULT}/{fname}"))
            gal.append(dict(taxon_id=tid, name=c["name"], group=c["group"], finer_group=c["finer_group"],
                            object_id=oid, orig_id=orig, date=sid, depth_min=depth,
                            file=str(dest.relative_to(d)),
                            url=f"https://ecotaxa.obs-vlfr.fr/prj/{p}?objectid={oid}"))
        print(f"{c['name'][:30]:30} {len(picks)} images from {len(samples)} dates")
    with open(d / f"{args.name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(gal[0]))
        w.writeheader()
        w.writerows(gal)
    if args.name == "gallery":
        write_html(d, p, classes, gal)
    print(f"{len(gal)} images -> {d / args.name}")


def write_html(d, p, classes, gal):
    by = defaultdict(list)
    for g in gal:
        by[g["taxon_id"]].append(g)
    order = sorted([c for c in classes if c["taxon_id"] in by], key=lambda c: (c["group"], c["finer_group"], c["name"]))
    parts = [f"<!DOCTYPE html><meta charset=utf-8><title>EcoTaxa {p} reference gallery</title>",
             "<style>body{font:14px system-ui;margin:20px;background:#111;color:#ddd}h2{margin:24px 0 4px;font-size:16px}"
             ".g{color:#8cf}.n{color:#999;font-size:12px}.row{display:flex;flex-wrap:wrap;gap:6px}"
             ".row a{background:#000;display:flex;align-items:center;justify-content:center;width:150px;height:150px}"
             ".row img{max-width:150px;max-height:150px}</style>",
             f"<h1>EcoTaxa project {p}: validated examples per class</h1>"
             "<p class=n>Images from EcoTaxa project SFER_SEMBON_CPICS_deep_features (NOAA AOML / SE-MBON CPICS). "
             "Click an image to open it in EcoTaxa.</p>"]
    for c in order:
        parts.append(f"<h2>{html.escape(c['name'])} <span class=g>&rarr; {c['group']}"
                     f"{' / ' + html.escape(c['finer_group']) if c['finer_group'] else ''}</span> "
                     f"<span class=n>{c['n_validated']} validated. {html.escape(c['note'])}</span></h2><div class=row>")
        for g in by[c["taxon_id"]]:
            parts.append(f"<a href='{g['url']}' title='{g['orig_id']} depth {g['depth_min']}'><img src='{g['file']}' loading=lazy></a>")
        parts.append("</div>")
    (d / "gallery.html").write_text("\n".join(parts))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["classes", "gallery"])
    ap.add_argument("--project", type=int, default=13801)
    ap.add_argument("--per-class", type=int, default=6)
    ap.add_argument("--min-validated", type=int, default=10, help="skip classes with fewer validated objects")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--name", default="gallery", help="output folder/csv name; the HTML page is written only for 'gallery'")
    args = ap.parse_args()
    {"classes": cmd_classes, "gallery": cmd_gallery}[args.step](args)


if __name__ == "__main__":
    main()
