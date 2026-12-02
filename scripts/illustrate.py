#!/usr/bin/env python3
"""Ajoute l'illustration aquarelle d'un lieu (version dessinée de la façade).

  python3 scripts/illustrate.py ILLUSTRATION.png --id N [--dry-run]

L'image d'entrée est une aquarelle en vignette sur papier blanc (générée à partir de
photos/<id>/front.webp). Le papier extérieur devient transparent, les bords lavés
restent en fondu ; les blancs intérieurs (enseignes, châssis) restent opaques.
Écrit photos/<id>/illu.webp (1400 px max) + illuthumb.webp (420 px max)
et le champ `illu` dans data/visits.json.
"""
import argparse, json, sys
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--id", type=int, required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    vf = ROOT / "data/visits.json"
    data = json.loads(vf.read_text())
    visit = next((v for v in data["visits"] if v["id"] == a.id), None)
    if not visit:
        sys.exit(f"Aucune visite pour l'id {a.id}")

    img = cut_paper(Image.open(a.src))
    d = ROOT / "photos" / str(a.id)
    if a.dry_run:
        img.save(f"/tmp/illu_{a.id}.png")
        print(f"dry-run : /tmp/illu_{a.id}.png {img.size}")
        return
    s1 = save(img, d / "illu.webp", 1400)
    s2 = save(img, d / "illuthumb.webp", 420)
    visit["illu"] = f"photos/{a.id}/illu.webp"
    vf.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    print(f"{a.id}: illu.webp {s1}, illuthumb.webp {s2}")


if __name__ == "__main__":
    main()
