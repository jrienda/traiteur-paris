#!/usr/bin/env python3
"""Pages de partage : `s/<id>.html` (servie en /s/<id>) pour chaque visite.

Chaque page porte les balises Open Graph (titre, adresse, image de la façade) pour
l'aperçu dans WhatsApp, Messages, etc., puis renvoie aussitôt vers `/?t=<id>`,
qui ouvre le site avec la fiche ouverte.

    python3 scripts/share_pages.py        # (re)génère toutes les pages
L'image d'aperçu `photos/<id>/og-<hash>.jpg` (1200×630, façade sur papier) suit
l'aquarelle si elle existe, sinon le cut ; elle est refaite quand celle-ci change.
"""
import hashlib, html, io, json, sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://traiteur-paris.vercel.app"
PAPER = (246, 243, 237)


def og_image(v):
    src = ROOT / (v.get("illu") or v.get("cut") or v["front"])
    im = Image.open(src).convert("RGBA")
    W, H = 1200, 630
    im.thumbnail((W - 120, H - 60), Image.LANCZOS)
    bg = Image.new("RGBA", (W, H), PAPER + (255,))
    bg.alpha_composite(im, ((W - im.width) // 2, (H - im.height) // 2))
    buf = io.BytesIO(); bg.convert("RGB").save(buf, "JPEG", quality=78, optimize=True)
    data = buf.getvalue()
    name = f"og-{hashlib.sha1(data).hexdigest()[:8]}.jpg"
    folder = src.parent
    if not (folder / name).exists():
        for old in folder.glob("og-*.jpg"):
            old.unlink()
        (folder / name).write_bytes(data)
    return f"photos/{v['id']}/{name}"


PAGE = """<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<title>{title} — Les traiteurs chinois</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Les traiteurs chinois">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{img}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="og:url" content="{url}">
<meta name="twitter:card" content="summary_large_image">
<meta http-equiv="refresh" content="0;url=/?t={id}">
<link rel="canonical" href="{target}">
<script>location.replace('/?t={id}'+(location.search?'&'+location.search.slice(1):''))</script>
</head><body style="background:#f6f3ed"><a href="/?t={id}">{title}</a></body></html>
"""


def main():
    visits = json.loads((ROOT / "data/visits.json").read_text())["visits"]
    places = {p["id"]: p for p in json.loads((ROOT / "data/places.json").read_text())["places"]}
    out = ROOT / "s"; out.mkdir(exist_ok=True)
    keep = set()
    for v in visits:
        p = places.get(v["id"])
        if not p:
            continue
        img = og_image(v)
        e = lambda s: html.escape(s, quote=True)
        page = PAGE.format(title=e(p["name"]), desc=e(p["address"]), img=f"{SITE}/{img}",
                           url=f"{SITE}/s/{v['id']}", target=f"{SITE}/?t={v['id']}", id=v["id"])
        f = out / f"{v['id']}.html"
        keep.add(f.name)
        if not f.exists() or f.read_text() != page:
            f.write_text(page)
    for f in out.glob("*.html"):
        if f.name not in keep:
            f.unlink()
    print(len(keep), "pages de partage", file=sys.stderr)


if __name__ == "__main__":
    main()
