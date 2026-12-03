#!/usr/bin/env python3
"""Prototype « détails qui respirent » : calques de lumière posés sur l'aquarelle
(`photos/<id>/glow-<fx>-<hash>.webp`, même taille que `illu`), animés par le site
seulement dans la carte ouverte.

  neon  : lettres de néon rouges (repérées par la couleur dans des zones données)
          + halo ; le site les fait grésiller de temps en temps.
  lamp  : halo chaud autour de lampes (centres et rayons donnés) ; respiration lente.

    python3 scripts/glow.py            # (re)génère tous les lieux de SPOTS
"""
import hashlib, io, json
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
VISITS = ROOT / "data/visits.json"

# Coordonnées en pixels de l'image illu (largeur 1400 max).
SPOTS = {
    99: [  # Gourmet Royal : néon du haut et « TRAITEUR » grésillent séparément
        ("neon", {"boxes": [(235, 280, 1105, 342)]}),
        ("neon", {"boxes": [(495, 415, 880, 472)]}),
    ],
    102: [  # Panda Fast Food : néon en arc dans la vitrine
        ("neon", {"boxes": [(915, 535, 1175, 625)]}),
    ],
    91: [  # Cathay House : deux suspensions du présentoir
        ("lamp", {"lamps": [(583, 517, 26), (505, 527, 22)]}),
    ],
}


# Petits clips vidéo (générés avec Opper à partir d'un recadrage de l'aquarelle, première
# image = dernière pour boucler) posés sur la zone (x, y, w, h) de l'illu, bords fondus.
CLIPS = {
    91: [{"src": "photos/91/cola-9d6093d7.mp4", "box": (545, 760, 150, 120)}],  # le chat remue la queue
}


def neon(rgba, boxes):
    rgb = rgba[..., :3].astype(float)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    red = (r > 120) & (r > g * 1.55) & (r > b * 1.45)
    zone = np.zeros(red.shape, bool)
    for x0, y0, x1, y1 in boxes:
        zone[y0:y1, x0:x1] = True
    m = Image.fromarray(((red & zone) * 255).astype(np.uint8))
    core = np.asarray(m.filter(ImageFilter.GaussianBlur(0.6)), float) / 255
    halo = np.asarray(m.filter(ImageFilter.GaussianBlur(7)), float) / 255
    halo = np.clip(halo * 1.6, 0, 1)
    col = np.zeros(rgb.shape)
    col[:] = (255, 70, 55)
    hot = np.array([255, 150, 130.0])                # cœur du tube, plus clair
    col = col * (1 - core[..., None]) + hot * core[..., None]
    a = np.clip(core * 0.55 + halo * 0.32, 0, 1)
    return col, a


def lamp(rgba, lamps):
    H, W = rgba.shape[:2]
    y, x = np.mgrid[0:H, 0:W].astype(float)
    a = np.zeros((H, W))
    for cx, cy, rad in lamps:
        d = np.hypot((x - cx) / 1.0, (y - cy - rad * 0.15) / 0.85) / rad
        a = np.maximum(a, np.exp(-(d / 2.6) ** 2) * 0.62)            # halo
        a = np.maximum(a, np.exp(-(d / 1.1) ** 2) * 0.85)            # abat-jour allumé
        cone = (y > cy) & (np.abs(x - cx) < (y - cy) * 0.7 + rad)    # lumière qui tombe
        fall = np.exp(-((y - cy) / (rad * 5)) ** 2) * 0.4
        a = np.maximum(a, np.where(cone, fall, 0))
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4)), float) / 255
    col = np.zeros(rgba.shape[:2] + (3,))
    col[:] = (255, 214, 150)
    return col, a


def main():
    data = json.loads(VISITS.read_text())
    for v in data["visits"]:
        if v["id"] not in SPOTS or not v.get("illu"):
            continue
        src = ROOT / v["illu"]
        rgba = np.asarray(Image.open(src).convert("RGBA"))
        for old in src.parent.glob("glow-*.webp"):
            old.unlink()
        out = []
        for k, (fx, cfg) in enumerate(SPOTS[v["id"]]):
            col, a = neon(rgba, **cfg) if fx == "neon" else lamp(rgba, **cfg)
            a = a * (rgba[..., 3] / 255)
            im = Image.fromarray(np.dstack([col, a * 255]).astype(np.uint8), "RGBA")
            buf = io.BytesIO(); im.save(buf, "WEBP", quality=85)
            name = f"glow-{fx}{k}-{hashlib.sha1(buf.getvalue()).hexdigest()[:8]}.webp"
            (src.parent / name).write_bytes(buf.getvalue())
            out.append({"fx": fx, "src": f"photos/{v['id']}/{name}"})
        H, W = rgba.shape[:2]
        for c in CLIPS.get(v["id"], []):
            x, y, w, h = c["box"]
            out.append({"fx": "clip", "src": c["src"], "x": x / W, "y": y / H, "w": w / W, "h": h / H, "ar": W / H})
        v["glow"] = out
        print(v["id"], [o["src"] for o in out])
    VISITS.write_text(json.dumps(data, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
