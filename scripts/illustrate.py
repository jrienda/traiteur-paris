#!/usr/bin/env python3
"""Illustrations aquarelle des façades (affichées à la place du cut).

  python3 scripts/illustrate.py --pending          # lieux sans illustration
  python3 scripts/illustrate.py --prompt N         # paramètres de génération (JSON)
  python3 scripts/illustrate.py ILLUSTRATION.png --id N [--dry-run]

--prompt donne exactement ce qu'il faut passer à generate_image (Opper) :
modèle, image (front.webp sur GitHub, donc déjà poussée sur main), images de
référence de style (scripts/style/), taille et prompt.

L'image générée est une aquarelle en vignette sur papier blanc. Le papier extérieur
devient transparent, les bords lavés restent en fondu ; les blancs intérieurs
(enseignes, châssis) restent opaques. Écrit photos/<id>/illu-<hash>.webp (1400 px max)
+ illu-<hash>thumb.webp (420 px max) — nom versionné à cause du cache d'un an sur /photos — et le champ `illu` dans data/visits.json.
"""
import argparse, hashlib, json, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
PAPER = 0.10   # en dessous de cette « densité d'encre », c'est du papier
LIGHT = 0.22   # zone claire reliée au bord = extérieur de la vignette


def cut_paper(im: Image.Image) -> Image.Image:
    rgb = np.asarray(im.convert("RGB")).astype(np.float32) / 255.0
    # densité = combien le pixel s'éloigne du blanc (comme une encre sur papier)
    dens = 1.0 - rgb.min(axis=2)
    # extérieur : pixels clairs reliés au bord de l'image
    light = Image.fromarray(((dens < LIGHT) * 255).astype(np.uint8))
    pad = Image.new("L", (light.width + 2, light.height + 2), 255)
    pad.paste(light, (1, 1))
    ImageDraw.floodfill(pad, (0, 0), 128)
    outside = np.asarray(pad)[1:-1, 1:-1] == 128
    inside = Image.fromarray(((~outside) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))
    inside = np.asarray(inside).astype(np.float32) / 255.0
    # extérieur : « dé-multiplier » le blanc pour garder les lavis en fondu
    a_out = np.clip((dens - PAPER) / (1 - PAPER), 0, 1)
    alpha = np.maximum(inside, a_out)
    safe = np.maximum(dens, 1e-3)[..., None]
    unmult = np.clip(1 - (1 - rgb) / safe, 0, 1)
    col = rgb * inside[..., None] + unmult * (1 - inside[..., None])
    out = np.dstack([col, alpha])
    img = Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA")
    box = img.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    return img.crop(box) if box else img


def save(img: Image.Image, path: Path, side: int):
    im = img.copy()
    im.thumbnail((side, side), Image.LANCZOS)
    im.save(path, "WEBP", quality=90, method=6)
    return im.size


RAW = "https://raw.githubusercontent.com/jrienda/traiteur-paris/main/"
MODEL = "openai/gpt-image-2.6-flare"
STYLE = [RAW + "scripts/style/ref1.jpg", RAW + "scripts/style/ref2.jpg"]
PROMPT = (
    'Repaint the shopfront from the first image (the photo) in exactly the illustration style '
    'of the reference images (our own watercolour shopfronts): fine grey pen outlines, delicate '
    'transparent watercolour washes, muted slightly desaturated palette, soft shading, crisp '
    'detailed shopfront that fades at the edges into a loose irregular vignette on white textured '
    'watercolour paper, with a hint of the facade above and a small patch of paving below. Do not '
    'copy anything else from the references (no other shop, sign or text).\n\n'
    'Subject: the Paris caterer in the photo (listed as "{name}"), redrawn as a straight frontal '
    'elevation (correct the perspective so verticals are vertical). Remove people, cars, bikes, '
    'scooters, trees, bins, outdoor tables and chairs, and anything standing in front of the shop. '
    'Keep every detail of the shopfront faithful to the photo: signs, awnings, colours, window and '
    'door layout, window displays, lights. Reproduce all lettering and Chinese characters exactly as '
    'in the photo, letter for letter; where text is too small to read, keep it small and indistinct '
    'rather than inventing words.'
)


def gen_params(visit, places):
    src = ROOT / (visit.get("cut") or visit["front"])
    w, h = Image.open(src).size
    if not visit.get("cut"):
        w, h = 3, 2  # sans cut : la façade est presque toujours plus large que haute
    r = w / h
    size = "1536x1024" if r > 1.15 else ("1024x1536" if r < 0.87 else "1024x1024")
    return {
        "model": MODEL,
        "image": RAW + visit["front"],
        "reference_images": STYLE,
        "size": size,
        "quality": "high",
        "prompt": PROMPT.format(name=places[visit["id"]]["name"]),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", nargs="?")
    ap.add_argument("--id", type=int)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pending", action="store_true")
    ap.add_argument("--prompt", type=int, metavar="N")
    a = ap.parse_args()

    vf = ROOT / "data/visits.json"
    data = json.loads(vf.read_text())
    places = {p["id"]: p for p in json.loads((ROOT / "data/places.json").read_text())["places"]}

    if a.pending:
        todo = [v for v in data["visits"] if not v.get("illu")]
        for v in todo:
            print(v["id"], places[v["id"]]["name"], sep="\t")
        print(f"{len(todo)} en attente", file=sys.stderr)
        return
    if a.prompt is not None:
        visit = next((v for v in data["visits"] if v["id"] == a.prompt), None)
        if not visit:
            sys.exit(f"Aucune visite pour l'id {a.prompt}")
        print(json.dumps(gen_params(visit, places), ensure_ascii=False, indent=1))
        return
    if not (a.src and a.id is not None):
        ap.error("ILLUSTRATION.png et --id N sont requis")
    visit = next((v for v in data["visits"] if v["id"] == a.id), None)
    if not visit:
        sys.exit(f"Aucune visite pour l'id {a.id}")

    img = cut_paper(Image.open(a.src))
    d = ROOT / "photos" / str(a.id)
    if a.dry_run:
        img.save(f"/tmp/illu_{a.id}.png")
        print(f"dry-run : /tmp/illu_{a.id}.png {img.size}")
        return
    # nom versionné : /photos est servi avec un cache d'un an (vercel.json), une
    # aquarelle regénérée doit donc changer de nom, sinon les visiteurs gardent l'ancienne
    name = "illu-" + hashlib.sha1(img.tobytes()).hexdigest()[:8]
    for old in d.glob("illu*.webp"):
        old.unlink()
    s1 = save(img, d / f"{name}.webp", 1400)
    s2 = save(img, d / f"{name}thumb.webp", 420)
    visit["illu"] = f"photos/{a.id}/{name}.webp"
    vf.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    print(f"{a.id}: {name}.webp {s1}, {name}thumb.webp {s2}")
    import share_pages  # aperçu de partage (photos/<id>/og-*.jpg, s/<id>.html) suit l'aquarelle
    share_pages.main()


if __name__ == "__main__":
    main()
