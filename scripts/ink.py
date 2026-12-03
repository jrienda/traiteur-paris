#!/usr/bin/env python3
"""Prototype « pintado » : dérive de l'aquarelle (`illu`) une version au trait d'encre
sur papier (`ink-<hash>.webp`), même taille et même silhouette, pour l'animation
où la couleur se répand sur le dessin à l'ouverture d'une carte.

    python3 scripts/ink.py 91 99 100
"""
import hashlib, io, json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
VISITS = ROOT / "data/visits.json"
PAPER = np.array([251, 250, 246], float)   # = fond des cartes
INK = np.array([52, 42, 34], float)        # brun-noir chaud du site


def ink_version(im: Image.Image) -> Image.Image:
    rgba = np.asarray(im.convert("RGBA"), float) / 255
    a = rgba[..., 3]
    L = rgba[..., :3] @ [0.299, 0.587, 0.114]
    g = Image.fromarray((L * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.9))  # efface le grain du papier
    Ls = np.asarray(g, float) / 255
    blur = np.asarray(g.filter(ImageFilter.GaussianBlur(4)), float) / 255
    lines = np.clip((blur - Ls - 0.035) * 8, 0, 1) ** 0.8    # traits de plume
    wash = np.clip((0.86 - Ls) * 0.18, 0, 0.12)              # ombre très légère au crayon
    d = np.clip(lines + wash, 0, 1)[..., None]
    rgb = PAPER * (1 - d) + INK * d
    out = np.dstack([rgb, a[..., None] * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def main(ids):
    data = json.loads(VISITS.read_text())
    for v in data["visits"]:
        if v["id"] not in ids or not v.get("illu"):
            continue
        src = ROOT / v["illu"]
        ink = ink_version(Image.open(src))
        buf = io.BytesIO(); ink.save(buf, "WEBP", quality=88)
        h = hashlib.sha1(buf.getvalue()).hexdigest()[:8]
        name = f"ink-{h}.webp"
        for old in src.parent.glob("ink*.webp"):
            old.unlink()
        (src.parent / name).write_bytes(buf.getvalue())
        v["ink"] = f"photos/{v['id']}/{name}"
        print(v["id"], name, ink.size)
    VISITS.write_text(json.dumps(data, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main({int(x) for x in sys.argv[1:]})
