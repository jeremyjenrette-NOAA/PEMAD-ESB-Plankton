"""Few-shot group prototypes from EcoTaxa reference images, compared with BioCLIP zero-shot text prompts.

    python -m cpics.ecotaxa_protos embed-ref  --model bioclip   # EcoTaxa refset -> embeddings
    python -m cpics.ecotaxa_protos embed-pool --model bioclip   # our organism pool (labeler thumbnails) -> embeddings
    python -m cpics.ecotaxa_protos embed-local --model bioclip  # our own human-triaged non-organisms -> extra classes
    python -m cpics.ecotaxa_protos eval       --model bioclip   # held-out EcoTaxa test + suggestions for our pool
    python -m cpics.ecotaxa_protos labeler    --model bioclip   # write those suggestions into labeler_data

Inputs: data/ecotaxa/13801/{classes,refset}.csv and refset/ (from scripts/ecotaxa_13801.py), and
data/cpics_ml/organisms/labeler_data (the pool as 320 px WebP thumbnails, so no full ROIs are needed).
If labels/organism_groups/*.csv exist (labeler exports: id, group columns) the pool suggestions are scored on them.
Outputs in data/ecotaxa/13801/: ref_<model>.npy, pool_<model>.npy (+ _ids.csv), proto_<model>_pool.csv and
proto_<model>_eval.json. Runs on CUDA, Apple MPS or CPU.

Prototypes: each image gets the EcoTaxa class with the largest similarity-weighted vote among its 10 nearest
reference images (nearest class centroid is also scored, for comparison), and that class's labeler group (the class -> group mapping is MAPPING in scripts/ecotaxa_13801.py, copied into classes.csv).
"""
import argparse
import base64
import io
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

from cpics.embed import MODELS, SIZE, pad_square
from cpics.organisms import GROUPS

ROOT = Path(__file__).resolve().parents[1]
ECO = ROOT / "data" / "ecotaxa" / "13801"
LABELER = ROOT / "data" / "cpics_ml" / "organisms" / "labeler_data"
PX = 320  # the labeler thumbnails' longest side; EcoTaxa images are shrunk the same way so both sides match


def device():
    import torch
    return "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"


def prep(im, spec):
    im = im.convert("RGB")
    if max(im.size) > PX:
        im.thumbnail((PX, PX))
    im = pad_square(im).resize((SIZE, SIZE), Image.BICUBIC)
    a = np.asarray(im, dtype=np.float32) / 255.0
    a = (a - np.array(spec["mean"], dtype=np.float32)) / np.array(spec["std"], dtype=np.float32)
    return a.transpose(2, 0, 1)


def load(model_name):
    import torch
    spec = MODELS[model_name]
    dev = device()
    if spec["kind"] == "timm":
        import timm
        m = timm.create_model(spec["name"], pretrained=True, num_classes=0, img_size=SIZE)
        fwd, tok = m, None
    else:
        import open_clip
        m, _, _ = open_clip.create_model_and_transforms(spec["name"])
        fwd, tok = m.encode_image, open_clip.get_tokenizer(spec["name"])
    return m.eval().to(dev), fwd, tok, spec, dev


def embed(images, model_name, batch=64):
    import torch
    m, fwd, _, spec, dev = load(model_name)
    out, t0 = [], time.time()
    with torch.no_grad():
        for k in range(0, len(images), batch):
            x = torch.from_numpy(np.stack([prep(im(), spec) for im in images[k:k + batch]])).to(dev)
            out.append(torch.nn.functional.normalize(fwd(x).float(), dim=1).cpu().numpy())
            if (k // batch) % 10 == 0:
                print(f"{min(k + batch, len(images)):,}/{len(images):,} {time.time() - t0:.0f}s", flush=True)
    return np.concatenate(out).astype(np.float32)


def cmd_embed_ref(args):
    ref = pd.read_csv(ECO / "refset.csv", dtype=str)
    E = embed([lambda f=f: Image.open(ECO / f) for f in ref.file], args.model)
    np.save(ECO / f"ref_{args.model}.npy", E)
    print(f"{len(E)} reference images -> {ECO / f'ref_{args.model}.npy'}")


LOCAL = {"marine_snow": ("not_organism", "marine snow"), "ring": ("not_organism", "ring/bubble"),
         "blurry": ("not_organism", "unidentifiable"), "artifact": ("not_organism", "artifact")}


def cmd_embed_local(args):
    """EcoTaxa's validated set has no blurry, ring or glare classes, so without these the kNN files our blurry blobs and
    rings under curved diatoms (Neocalyptrella, Neoceratium). Adds up to --per-class of our own human-triaged
    non-organism ROIs (labels/labels.csv triage), one per duplicate group, spread over days, none from the pool."""
    from cpics import config
    cfg = config.load(args.config)
    lab = pd.read_csv(cfg["labels_dir"] / "labels.csv", dtype=str, keep_default_na=False)
    pool_ids = {it["id"] for _, it in pool_items()}
    lab = lab[lab.triage.isin(list(LOCAL)) & ~lab.roi_id.isin(pool_ids)].drop_duplicates("dup_group")
    rows = []
    for t, g in lab.groupby("triage"):
        g = g.sample(frac=1, random_state=0)
        g = g.assign(k=g.groupby("day").cumcount()).sort_values(["k", "day"]).head(args.per_class)  # round-robin over days
        for r in g.itertuples():
            rows.append(dict(taxon_id=f"local_{t}", name=f"our {t.replace('_', ' ')}", group=LOCAL[t][0],
                             finer_group=LOCAL[t][1], object_id=r.roi_id, date=r.day,
                             file=str(cfg["rois_dir"] / r.path)))
    ref = pd.DataFrame(rows)
    E = embed([lambda f=f: Image.open(f) for f in ref.file], args.model)
    ref.to_csv(ECO / "local_ref.csv", index=False)
    np.save(ECO / f"local_ref_{args.model}.npy", E)
    print(ref.name.value_counts().to_string())


def pool_items():
    m = json.loads((LABELER / "manifest.json").read_text())
    for c in m["clusters"]:
        for it in json.loads((LABELER / "clusters" / c["file"]).read_text())["items"]:
            yield c["id"], it


def cmd_embed_pool(args):
    ids, imgs = [], []
    for cl, it in pool_items():
        ids.append(dict(object_id=it["id"], cluster=cl, cruise=it["cruise"], zs_l1=it.get("sug", ""),
                        zs_l2=it.get("sug2", "")))
        b64 = it["img"].split(",", 1)[1]
        imgs.append(lambda b=b64: Image.open(io.BytesIO(base64.b64decode(b))))
    E = embed(imgs, args.model)
    np.save(ECO / f"pool_{args.model}.npy", E)
    pd.DataFrame(ids).to_csv(ECO / f"pool_{args.model}_ids.csv", index=False)
    print(f"{len(E)} pool objects -> {ECO / f'pool_{args.model}.npy'}")


def text_protos(model_name):
    """BioCLIP zero-shot text embeddings, the same prompts as cpics.organisms (one row per finer group)."""
    import torch
    m, _, tok, _, dev = load(model_name)
    T, l1 = [], []
    with torch.no_grad():
        for g1, subs in GROUPS.items():
            for g2, names in subs.items():
                t = m.encode_text(tok([f"a photo of {n}." for n in names]).to(dev)).float()
                t = torch.nn.functional.normalize(t, dim=1).mean(0)
                T.append(torch.nn.functional.normalize(t, dim=0).cpu().numpy())
                l1.append(g1)
    return np.stack(T), np.array(l1)


def centroids(E, cls):
    keys = sorted(set(cls))
    C = np.stack([E[cls == k].mean(0) for k in keys])
    return C / np.linalg.norm(C, axis=1, keepdims=True), np.array(keys)


def knn(Etr, ctr, X, k=10):
    """Similarity-weighted vote of the k nearest reference images: (class, vote share) per row of X.
    Less prone than nearest-centroid to one broad class (Neoceratium) swallowing blurry or odd images."""
    S = X @ Etr.T
    idx = np.argpartition(-S, k, axis=1)[:, :k]
    cls, share = [], []
    for i, row in enumerate(idx):
        v = {}
        for j in row:
            v[ctr[j]] = v.get(ctr[j], 0) + S[i, j]
        best = max(v, key=v.get)
        cls.append(best)
        share.append(v[best] / sum(v.values()))
    return np.array(cls), np.array(share)


def scores(y, p):
    groups = sorted(set(y))
    per = {g: dict(n=int((y == g).sum()), recall=round(float((p[y == g] == g).mean()), 3)) for g in groups}
    return dict(accuracy=round(float((y == p).mean()), 3),
                balanced_accuracy=round(float(np.mean([v["recall"] for v in per.values()])), 3), per_group=per)


def cmd_eval(args):
    ref = pd.read_csv(ECO / "refset.csv", dtype=str)
    E = np.load(ECO / f"ref_{args.model}.npy")
    cls = ref.taxon_id.to_numpy()
    grp = ref.group.to_numpy()
    tax_group = dict(zip(ref.taxon_id, ref.group))
    res = {}

    # 1. Held-out test on EcoTaxa itself: split by cruise month so test images come from cruises the centroids never saw
    month = ref.date.str[:6].to_numpy()
    months = np.array(sorted(set(month)))
    rng = np.random.default_rng(0)
    fold_of = dict(zip(months, rng.permutation(len(months)) % 5))
    fold = np.array([fold_of[m] for m in month])
    pred = np.empty(len(ref), dtype=object)
    pred_c = np.empty(len(ref), dtype=object)
    for f in range(5):
        tr, te = fold != f, fold == f
        C, keys = centroids(E[tr], cls[tr])
        pred_c[te] = [tax_group[k] for k in keys[(E[te] @ C.T).argmax(1)]]
        pred[te] = [tax_group[k] for k in knn(E[tr], cls[tr], E[te])[0]]
    res["ecotaxa_holdout_knn"] = scores(grp, pred)
    res["ecotaxa_holdout_centroids"] = scores(grp, pred_c)

    T = None
    if MODELS[args.model]["kind"] == "open_clip":
        T, tl1 = text_protos(args.model)
        zs = tl1[(E @ T.T).argmax(1)]
        res["ecotaxa_zeroshot_text"] = scores(grp, zs)
        # other_organism has no prompt, so also score both on the groups the prompts cover
        keep = np.isin(grp, list(GROUPS))
        res["ecotaxa_holdout_knn_prompt_groups"] = scores(grp[keep], pred[keep])
        res["ecotaxa_zeroshot_text_prompt_groups"] = scores(grp[keep], zs[keep])

    # 2. Our pool: prototype suggestion per object (all reference images), compared with the zero-shot suggestion.
    #    Our own non-organism examples (embed-local), if present, join the EcoTaxa reference set here.
    if (ECO / f"local_ref_{args.model}.npy").exists():
        loc = pd.read_csv(ECO / "local_ref.csv", dtype=str, keep_default_na=False)
        ref = pd.concat([ref, loc], ignore_index=True)
        E = np.concatenate([E, np.load(ECO / f"local_ref_{args.model}.npy")])
        cls = ref.taxon_id.to_numpy()
        tax_group = dict(zip(ref.taxon_id, ref.group))
        res["local_reference"] = loc.name.value_counts().to_dict()
    P = np.load(ECO / f"pool_{args.model}.npy")
    ids = pd.read_csv(ECO / f"pool_{args.model}_ids.csv", dtype=str, keep_default_na=False)
    names = dict(zip(ref.taxon_id, ref.name))
    best, share = knn(E, cls, P)
    ids["proto_class"] = [names[k] for k in best]
    ids["proto_l1"] = [tax_group[k] for k in best]
    ids["proto_vote"] = share.round(3)
    ids.to_csv(ECO / f"proto_{args.model}_pool.csv", index=False)
    has_zs = ids.zs_l1 != ""
    res["pool"] = dict(n=len(ids), proto_l1_counts=ids.proto_l1.value_counts().to_dict(),
                       zeroshot_l1_counts=ids.zs_l1[has_zs].value_counts().to_dict(),
                       agreement_with_zeroshot=round(float((ids.proto_l1 == ids.zs_l1)[has_zs].mean()), 3))

    # 3. Human labels from the labeler, if exported to labels/organism_groups/
    lab_dir = ROOT / "labels" / "organism_groups"
    files = sorted(lab_dir.glob("*.csv")) if lab_dir.exists() else []
    if files:
        lab = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in files])
        lab = lab[lab.group != ""].drop_duplicates("id", keep="last").set_index("id").group
        j = ids[ids.object_id.isin(lab.index)].copy()
        j["human"] = lab.loc[j.object_id].to_numpy()
        res["pool_vs_human_prototypes"] = scores(j.human.to_numpy(), j.proto_l1.to_numpy())
        res["pool_vs_human_zeroshot"] = scores(j.human.to_numpy(), j.zs_l1.to_numpy())
    else:
        res["pool_vs_human"] = "no labels in labels/organism_groups/ yet"

    (ECO / f"proto_{args.model}_eval.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


def cmd_labeler(args):
    """Replace the zero-shot suggestions in labeler_data with the EcoTaxa kNN ones (in place; the old values are kept
    as zs/zs2 on each image and zs_suggestion/zs_suggestion_share on each cluster, so this can be undone).
    A cluster gets a suggestion only when at least --min-share of its images agree on the group."""
    sug = pd.read_csv(ECO / f"proto_{args.model}_pool.csv", dtype=str, keep_default_na=False).set_index("object_id")
    finer = dict(pd.read_csv(ECO / "classes.csv", dtype=str, keep_default_na=False)[["name", "finer_group"]].values)
    finer.update({f"our {t.replace('_', ' ')}": v[1] for t, v in LOCAL.items()})
    man_file = LABELER / "manifest.json"
    man = json.loads(man_file.read_text())
    n_sug = 0
    for c in man["clusters"]:
        f = LABELER / "clusters" / c["file"]
        data = json.loads(f.read_text())
        for it in data["items"]:
            if "zs" not in it:  # keep the original zero-shot suggestion once
                it["zs"], it["zs2"] = it.get("sug", ""), it.get("sug2", "")
            r = sug.loc[it["id"]]
            it["sug"], it["sug2"] = r.proto_l1, finer.get(r.proto_class, "")
            it["sugc"], it["sugv"] = r.proto_class.split("<")[0], float(r.proto_vote)
        f.write_text(json.dumps(data))
        if "zs_suggestion" not in c:
            c["zs_suggestion"], c["zs_suggestion_share"] = c.get("suggestion", ""), c.get("suggestion_share", 0)
        share = pd.Series([it["sug"] for it in data["items"]]).value_counts(normalize=True)
        ok = share.iloc[0] >= args.min_share
        c["suggestion"] = share.index[0] if ok else ""
        c["suggestion_share"] = round(float(share.iloc[0]), 2) if ok else 0
        n_sug += ok
    man["suggestion_source"] = "EcoTaxa + our examples"
    man["suggestion_note"] = (f"Group of the closest validated EcoTaxa images (project 13801) and our own triaged "
                              f"non-organisms (embeddings: {args.model}, "
                              f"10 nearest); cluster suggestion shown when >= {args.min_share:.0%} agree")
    man_file.write_text(json.dumps(man, indent=1))
    print(f"{n_sug}/{len(man['clusters'])} clusters get a suggestion; per-image suggestions written to {LABELER}")
    print(pd.Series([c["suggestion"] or "(none)" for c in man["clusters"]]).value_counts().to_string())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=["embed-ref", "embed-pool", "embed-local", "eval", "labeler"])
    ap.add_argument("--config", help="embed-local: config with rois_dir (default configs/default.yaml)")
    ap.add_argument("--per-class", type=int, default=150, help="embed-local: images per triage class")
    ap.add_argument("--model", choices=list(MODELS), default="bioclip")
    ap.add_argument("--min-share", type=float, default=0.5, help="labeler: share of a cluster that must agree")
    args = ap.parse_args(argv)
    {"embed-ref": cmd_embed_ref, "embed-pool": cmd_embed_pool, "embed-local": cmd_embed_local, "eval": cmd_eval,
     "labeler": cmd_labeler}[args.step](args)


if __name__ == "__main__":
    main()
