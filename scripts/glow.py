#!/usr/bin/env python3
"""Prototype « détails qui respirent » : calques de lumière posés sur l'aquarelle
(`photos/<id>/glow-<fx>-<hash>.webp`, même taille que `illu`), animés par le site
seulement dans la carte ouverte.

  neon  : halo autour des lettres de néon (repérées par la couleur dans des zones
          données), jamais sur les lettres ; le site le fait grésiller en continu.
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
        ("neon", {"boxes": [(235, 280, 1105, 342)]}),
        ("neon", {"boxes": [(495, 415, 880, 472)]}),
    ],
    102: [  # Panda Fast Food : néon en arc dans la vitrine
        ("neon", {"boxes": [(915, 535, 1175, 625)]}),
    ],
    91: [  # Cathay House : deux suspensions du présentoir
        ("lamp", {"lamps": [(583, 517, 26), (505, 527, 22)]}),
    ],
    206: [  # Thé Vert : néon vert en écriture
        ("neon", {"boxes": [(612, 278, 918, 358)], "color": "green", "gain": 0.6}),
    ],
    187: [  # Royal Seng : « RESTAURANT RAPIDE » et les caractères verticaux, chacun son rythme
        ("neon", {"boxes": [(768, 528, 1002, 597)], "k": 1.35, "gain": 0.7}),
        ("neon", {"boxes": [(503, 538, 572, 762)], "k": 1.35, "gain": 0.7}),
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
    91: [{"src": "photos/91/cola-58108e78.mp4", "box": (545, 760, 150, 120)}],  # le chat remue la queue
    26: [{"src": "photos/26/toldo-7660ae36.mp4", "box": (500, 370, 450, 124), "maskimg": "photos/26/toldo-mask-4c1a8ef3.png"}],  # Traiteur de la Gare : le toldo ondule
    60: [{"src": "photos/60/toldo-d0b8443c.mp4", "box": (40, 310, 916, 262), "maskimg": "photos/60/toldo-mask-33474654.png"}],  # Traiteur Chinois : le toldo et son rabat
    101: [{"src": "photos/101/toldo-19f36f71.mp4", "box": (202, 334, 1049, 98), "maskimg": "photos/101/toldo-mask-509cacb1.png"}],  # New Festin Impérial : le toldo ondule
    252: [{"src": "photos/252/toldo-5b2b6c89.mp4", "box": (246, 325, 907, 209), "maskimg": "photos/252/toldo-mask-d8c37813.png"}],  # Le Délice de Vaugirard : le toldo ondule
    180: [{"src": "photos/180/toldo-17213a6a.mp4", "box": (130, 337, 792, 209), "maskimg": "photos/180/toldo-mask-17462b89.png"}],  # Zen Délices : le toldo ondule
    56: [{"src": "photos/56/toldo-2fc8471a.mp4", "box": (254, 246, 918, 188), "maskimg": "photos/56/toldo-mask-f93aaf99.png"}],  # Cabane Délicieuse : le toldo ondule
    210: [{"src": "photos/210/toldo-b6226177.mp4", "box": (290, 333, 808, 83), "maskimg": "photos/210/toldo-mask-4cfcd508.png"}],  # Thai Chine : le toldo ondule
    98: [{"src": "photos/98/toldo-10e85c76.mp4", "box": (159, 281, 1081, 197), "maskimg": "photos/98/toldo-mask-df006c51.png"}],  # Aux Saveurs Secrétan : le toldo ondule
    219: [{"src": "photos/219/toldo-6b7ae4f1.mp4", "box": (264, 237, 918, 164), "maskimg": "photos/219/toldo-mask-7538a382.png"}],  # Lys d'Asia : le toldo ondule
    29: [{"src": "photos/29/toldo-6c863a17.mp4", "box": (137, 310, 712, 98), "maskimg": "photos/29/toldo-mask-cf88c3da.png"}],  # Maison LY's : le toldo ondule
    94: [{"src": "photos/94/arbre-3e56bd7c.mp4", "box": (935, 0, 303, 394), "maskimg": "photos/94/arbre-mask-09bfbd2a.png"}],  # Kim Long : les feuilles de l'arbre frémissent (aller-retour)
    57: [{"src": "photos/57/plantes-7d9e3437.mp4", "box": (820, 560, 310, 190)}],  # Aux Délices de Gambetta : les plantes de la vitrine
    49: [{"src": "photos/49/plantes-44d96143.mp4", "box": (785, 585, 165, 125)}],  # Kangdu : les plantes de la vitrine
    62: [{"src": "photos/62/lanterne0-9c55d9f6.mp4", "box": (634, 465, 90, 130)}, {"src": "photos/62/lanterne1-db6e69c9.mp4", "box": (826, 467, 90, 130)}],  # Palais de Pelleport : les deux lanternes se balancent
    211: [{"src": "photos/211/lanterne0-eb25e9e5.mp4", "box": (626, 432, 120, 130)}, {"src": "photos/211/lanterne1-85e9229d.mp4", "box": (850, 432, 120, 130)}],  # Délices d'Asie : les deux lanternes se balancent
    315: [{"src": "photos/315/passant-ba50ba12.mp4", "box": (225, 470, 950, 380), "mask": "rect"}],  # Le Dragon d'Or : le passant traverse la vitrine
    67: [{"src": "photos/67/lanterne0-50130ee4.mp4", "box": (332, 440, 90, 110)}, {"src": "photos/67/lanterne1-f2fa55d3.mp4", "box": (442, 440, 90, 110)}, {"src": "photos/67/lanterne2-bcd85f96.mp4", "box": (953, 440, 90, 110)}, {"src": "photos/67/lanterne3-e67d9056.mp4", "box": (1075, 440, 90, 110)}],  # L'Etoile de Mer : les quatre lanternes se balancent
    97: [{"src": "photos/97/lanterne0-69540eea.mp4", "box": (400, 505, 106, 208), "mask": "rect"}, {"src": "photos/97/lanterne1-a00a65c2.mp4", "box": (738, 498, 114, 214), "mask": "rect"}],  # Asie Ye : les deux noeuds chinois se balancent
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


def neon(rgba, boxes, color="red", k=1.55, gain=1.0):
    """Halo seul, découpé autour des lettres : la lettre reste l'aquarelle."""
    m = neon_mask(rgba, boxes, color, k)
    grown = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    keep = 1 - blur(np.asarray(grown, float) / 255, 1.5)
    halo = np.clip(blur(m, 8) * 1.8, 0, 1)
    col = np.zeros(rgba.shape[:2] + (3,))
    col[:] = NEON[color][0]
    return col, np.clip(halo * keep * 1.3 * gain, 0, 1)   # fort : le site le pose à ~45 % et le fait grésiller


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


FX = {"neon": neon, "lamp": lamp, "spot": spot}


def main():
    only = {int(a) for a in sys.argv[1:]}
    data = json.loads(VISITS.read_text())
    for v in data["visits"]:
        if (v["id"] not in SPOTS and v["id"] not in CLIPS) or not v.get("illu") or (only and v["id"] not in only):
            continue
        src = ROOT / v["illu"]
        rgba = np.asarray(Image.open(src).convert("RGBA"))
        for old in src.parent.glob("glow-*.webp"):
            old.unlink()
        out = []
        layers = []
        for g, (fx, cfg) in enumerate(SPOTS.get(v["id"], [])):
            layers.append((g, fx, cfg))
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
            out.append({"fx": "clip", "src": c["src"], "x": x / W, "y": y / H, "w": w / W, "h": h / H, "ar": W / H, **({"mask": c["mask"]} if c.get("mask") else {}), **({"mi": c["maskimg"]} if c.get("maskimg") else {})})
        v["glow"] = out
        print(v["id"], [o["src"] for o in out])
    VISITS.write_text(json.dumps(data, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
