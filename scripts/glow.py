#!/usr/bin/env python3
"""Prototype « détails qui respirent » : calques de lumière posés sur l'aquarelle
(`photos/<id>/glow-<fx>-<hash>.webp`, même taille que `illu`), animés par le site
seulement dans la carte ouverte.

  neon  : halo autour des lettres de néon (repérées par la couleur dans des zones
          données), jamais sur les lettres ; + calque `fail` : une lettre qui s'éteint
          un instant (multiply), au même rythme que le halo qui grésille.
  lamp  : halo chaud autour de lampes (centres et rayons donnés) ; respiration lente.
  spot  : focos sous un auvent qui éclairent le rótulo vers le bas ; respiration lente.

    python3 scripts/glow.py            # (re)génère tous les lieux de SPOTS
    python3 scripts/glow.py 58 206     # seulement ces lieux
"""
import hashlib, io, json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
VISITS = ROOT / "data/visits.json"

# Coordonnées en pixels de l'image illu (largeur 1400 max).
SPOTS = {
    99: [  # Gourmet Royal : néon du haut et « TRAITEUR » grésillent séparément
        ("neon", {"boxes": [(235, 280, 1105, 342)], "fail": (920, 280, 965, 342)}),
        ("neon", {"boxes": [(495, 415, 880, 472)], "fail": (748, 415, 782, 472)}),
    ],
    102: [  # Panda Fast Food : néon en arc dans la vitrine
        ("neon", {"boxes": [(915, 535, 1175, 625)], "fail": (1103, 545, 1127, 585)}),
    ],
    91: [  # Cathay House : deux suspensions du présentoir
        ("lamp", {"lamps": [(583, 517, 26), (505, 527, 22)]}),
    ],
    206: [  # Thé Vert : néon vert en écriture
        ("neon", {"boxes": [(612, 278, 918, 358)], "color": "green", "gain": 0.6, "fail": (888, 290, 912, 350)}),
    ],
    187: [  # Royal Seng : « RESTAURANT RAPIDE » et les caractères verticaux, chacun son rythme
        ("neon", {"boxes": [(768, 528, 1002, 597)], "k": 1.35, "gain": 0.7, "fail": (918, 563, 942, 597)}),
        ("neon", {"boxes": [(503, 538, 572, 762)], "k": 1.35, "gain": 0.7, "fail": (503, 650, 572, 700)}),
    ],
    188: [  # Chez Line : trois suspensions, puis la guirlande d'ampoules sous le store
        ("lamp", {"lamps": [(330, 540, 22), (442, 540, 22), (452, 566, 12)], "gain": 1.3}),
        ("lamp", {"lamps": [(x, 472, 7) for x in (196, 263, 321, 376, 437, 494, 563, 619, 681, 736)]}),
    ],
    58: [  # Laolao : quatre focos éclairent le bandeau « Cantine asiatique LAOLAO »
        ("spot", {"spots": [(377, 458), (585, 458), (768, 458), (963, 458)], "reach": 85}),
    ],
}


# Petits clips vidéo (générés avec Opper à partir d'un recadrage de l'aquarelle, première
# image = dernière pour boucler) posés sur la zone (x, y, w, h) de l'illu, bords fondus.
CLIPS = {
    91: [{"src": "photos/91/cola-9d6093d7.mp4", "box": (545, 760, 150, 120)}],  # le chat remue la queue
}


NEON = {  # teinte du halo, cœur du tube
    "red": ((255, 70, 55), (255, 150, 130)),
    "green": ((120, 255, 140), (215, 255, 215)),
}


def neon_mask(rgba, boxes, color="red", k=1.55):
    rgb = rgba[..., :3].astype(float)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    if color == "green":
        m = (g > 165) & (g > r + 22) & (g > b + 12)
    else:
        m = (r > 120) & (r > g * k) & (r > b * 1.45)
    zone = np.zeros(m.shape, bool)
    for x0, y0, x1, y1 in boxes:
        zone[y0:y1, x0:x1] = True
    return m & zone


def blur(m, r):
    return np.asarray(Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8))
                      .filter(ImageFilter.GaussianBlur(r)), float) / 255


def neon(rgba, boxes, color="red", k=1.55, gain=1.0, fail=None):
    """Halo seul, découpé autour des lettres : la lettre reste l'aquarelle."""
    m = neon_mask(rgba, boxes, color, k)
    grown = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    keep = 1 - blur(np.asarray(grown, float) / 255, 1.5)
    halo = np.clip(blur(m, 8) * 1.8, 0, 1)
    col = np.zeros(rgba.shape[:2] + (3,))
    col[:] = NEON[color][0]
    return col, np.clip(halo * keep * 0.5 * gain, 0, 1)


def fail(rgba, boxes, color="red", k=1.55, gain=1.0, fail=None):
    """Un bout de tube qui s'éteint un instant (calque en multiply) : seulement le cœur
    des lettres dans la zone `fail` (x0, y0, x1, y1), pour ne pas salir le fond."""
    rgb = rgba[..., :3].astype(float)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    if color == "green":
        m = (g > 180) & (g > r + 30) & (g > b + 20)
    else:
        m = (r > 150) & (r > g * (k + 0.3)) & (r > b * 1.6)
    zone = np.zeros(m.shape, bool)
    x0, y0, x1, y1 = fail
    zone[y0:y1, x0:x1] = True
    col = np.zeros(rgba.shape[:2] + (3,))
    col[:] = (165, 140, 135) if color == "red" else (150, 160, 150)   # tube éteint, plus terne
    return col, blur(m & zone, 0.7)


def lamp(rgba, lamps, gain=1.0):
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
    return col, np.clip(a * gain, 0, 1)


def spot(rgba, spots, reach=70):
    H, W = rgba.shape[:2]
    y, x = np.mgrid[0:H, 0:W].astype(float)
    a = np.zeros((H, W))
    for cx, cy in spots:
        dy = y - cy
        a = np.maximum(a, np.exp(-(np.hypot(x - cx, dy) / 9) ** 2) * 0.9)          # le foco
        cone = (dy > 0) & (np.abs(x - cx) < 10 + dy * 0.9)                        # faisceau
        fall = np.exp(-(dy / reach) ** 2) * np.exp(-((x - cx) / (35 + dy * 0.9)) ** 2) * 0.8
        a = np.maximum(a, np.where(cone, fall, 0))
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), float) / 255
    lum = rgba[..., :3].astype(float).mean(axis=2)
    a = a * np.clip((lum - 70) / 110, 0, 1)                                        # la lumière glisse sur les lettres noires
    col = np.zeros(rgba.shape[:2] + (3,))
    col[:] = (255, 226, 175)
    return col, a


FX = {"neon": neon, "fail": fail, "lamp": lamp, "spot": spot}


def main():
    only = {int(a) for a in sys.argv[1:]}
    data = json.loads(VISITS.read_text())
    for v in data["visits"]:
        if v["id"] not in SPOTS or not v.get("illu") or (only and v["id"] not in only):
            continue
        src = ROOT / v["illu"]
        rgba = np.asarray(Image.open(src).convert("RGBA"))
        for old in src.parent.glob("glow-*.webp"):
            old.unlink()
        out = []
        layers = []
        for g, (fx, cfg) in enumerate(SPOTS[v["id"]]):
            layers.append((g, fx, cfg))
            if fx == "neon" and cfg.get("fail"):
                layers.append((g, "fail", cfg))       # même rythme que son halo
        for k, (g, fx, cfg) in enumerate(layers):
            col, a = FX[fx](rgba, **cfg)
            a = a * (rgba[..., 3] / 255)
            im = Image.fromarray(np.dstack([col, a * 255]).astype(np.uint8), "RGBA")
            buf = io.BytesIO(); im.save(buf, "WEBP", quality=85)
            name = f"glow-{fx}{k}-{hashlib.sha1(buf.getvalue()).hexdigest()[:8]}.webp"
            (src.parent / name).write_bytes(buf.getvalue())
            out.append({"fx": fx, "src": f"photos/{v['id']}/{name}", "g": g})
        H, W = rgba.shape[:2]
        for c in CLIPS.get(v["id"], []):
            x, y, w, h = c["box"]
            out.append({"fx": "clip", "src": c["src"], "x": x / W, "y": y / H, "w": w / W, "h": h / H, "ar": W / H})
        v["glow"] = out
        print(v["id"], [o["src"] for o in out])
    VISITS.write_text(json.dumps(data, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
