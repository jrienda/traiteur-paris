# Les traiteurs chinois — carte-hommage

Site statique (Vercel) : une carte de Paris au trait d'encre sur papier, où chaque traiteur chinois
photographié par Javier apparaît comme une petite photo instantanée accrochée à son point.
Titre : « Les traiteurs chinois » / sous-titre « nourrissant N histoires » (N = nombre de visites).
Langue du site : français. Javier écrit en espagnol : réponds-lui en espagnol.

## Structure
- `index.html` — tout le site (HTML + CSS + JS, aucun build). Charge les données ci-dessous.
- `data/places.json` — 309 traiteurs : `id, label, name, address, arr, lat, lng, gmaps, r` (r = inclinaison de la carte en °)
  + `map` (projection : x=(lng-lng0)*mx*PX+ox, y=(lat0-lat)*my*PX+oy) + `demo` (ids pour `?demo`).
- `data/visits.json` — visites : `{id, date, front, back?}`. C'est la seule source de « ce qui est photographié ».
- `photos/<id>/front.webp` (+ `back.webp` = photo secrète) — 2400 px max, qualité 90, sans EXIF ; `thumb.webp` (420 px) = version affichée sur la carte, générée par add_photo.py.
- `streets.json` (rues dans le périphérique, delta-encodées, en décimètres) et `water.png` (Seine + canaux, « Plan de voirie – Voies d'eau ») et `green.png` (parcs, « Plan de voirie – Emprises espaces verts » + « Espaces verts et assimilés » : parcs, squares, jardins, cimetières, sans jardinières ni talus ; vert sauge doux, sous l'eau). Scripts de génération : hors dépôt.
- `scripts/add_photo.py` — ajoute une visite.

## Ajouter une photo (tâche la plus fréquente)
Javier envoie 1 ou 2 photos et dit « añade esto ».
1. Sauve les pièces jointes dans `/tmp`, puis : `python3 scripts/add_photo.py /tmp/A.jpg [/tmp/B.jpg]`
   - 1ʳᵉ photo = principale, 2ᵉ (optionnelle) = photo secrète → la carte aura le coin plié.
   - Si Javier dit laquelle est la secrète, respecte-le (l'ordre des arguments décide).
2. Le script lit le GPS EXIF et choisit le traiteur le plus proche.
   - Regarde toujours la photo : l'enseigne doit correspondre au nom trouvé.
   - Code de sortie 2 (ambigu / pas de GPS) ou enseigne différente → choisis avec l'enseigne et la liste des candidats,
     relance avec `--id N`. Si tu doutes encore, demande à Javier avant d'écrire.
   - Traiteur absent de `places.json` → **le chercher sur Google Maps** (nom de l'enseigne + rue/numéro visibles), montrer à Javier
     le résultat (nom, adresse, carte/lien) et lui demander de confirmer avec **deux boutons « Sí » / « No »** (AskUserQuestion)
     AVANT d'écrire quoi que ce soit. Si « Sí » : l'ajouter (id = max+1, label du type `40b`, r aléatoire entre -2.6 et 2.6),
     puis relancer add_photo.py. Si « No » : demander l'adresse.
   - Après chaque ajout, marquer aussi le lieu comme visité dans l'app de tramos (artifact a7a27ec2-…, doc data/users/<id>/progreso, champ done ; champ gone = lieux que Javier a marqués « No existe » dans l'app : ils sortent de la route et des totaux).
3. Vérifie `data/visits.json`, commit (`Ajoute <nom>`), push sur `main` → Vercel publie seul (~1 min).
4. Génère l'illustration aquarelle (voir « Illustration aquarelle » ci-dessous) ; si c'est impossible, le lieu reste
   « en attente » et s'affiche avec sa photo — ne bloque pas l'ajout pour ça.
5. Réponds en une ligne : nom, adresse, date, avec ou sans photo secrète, aquarelle faite ou en attente.
Pas de GPS (photo partagée depuis iPhone sans localisation) : utilise l'enseigne, et rappelle-lui « Options → Inclure la localisation ».
HEIC : nécessite `pip install -r scripts/requirements.txt` (pillow-heif).

## Illustration aquarelle (après chaque ajout)
Chaque lieu s'affiche en aquarelle (`photos/<id>/illu*.webp` + `…thumb.webp`, chemin dans le champ `illu` de visits.json ;
nom versionné `illu-<hash>` car /photos est en cache un an : ne jamais réécrire un fichier existant sous le même nom),
à la place du cut. Style fixé par `scripts/style/ref1.jpg` et `ref2.jpg` (nos propres aquarelles) ; prompt unique dans
`scripts/illustrate.py`. Ne pas changer le style ni le prompt sans demande de Javier.
1. La photo doit déjà être sur `main` (étape 3 ci-dessus) : le générateur la lit sur raw.githubusercontent.com.
2. `python3 scripts/illustrate.py --prompt <id>` → passer ces paramètres tels quels à l'outil Opper `generate_image`
   (connecteur « Opper Media » ; ~0,06 $ par image).
3. Regarde le résultat à côté de la photo : enseigne identique lettre par lettre (même ses défauts réels : lettre tombée,
   mot coupé), pas de façade inventée. Sinon relance une fois (`variant: 2`) ; si c'est encore faux, laisse en attente
   et dis-le à Javier.
4. `curl -sSfL -o /tmp/illu_<id>.png <url>` puis `python3 scripts/illustrate.py /tmp/illu_<id>.png --id <id>`
   (papier → transparent, écrit les deux webp et `illu`). Commit (`Aquarelle <nom>`), push sur `main`.
- Pas de connecteur Opper, ou téléchargement bloqué (api.opper.ai refusé : l'environnement cloud « traiteur-paris »
  l'autorise, « Default » non) → ne pas insister : le lieu reste en attente, le dire à Javier en une phrase.
- « genera las pendientes » → `python3 scripts/illustrate.py --pending` et refaire 2–4 pour chacun.
- Javier renvoie une photo d'un lieu déjà illustré → add_photo.py remplace la visite (le champ `illu` disparaît) :
  regénérer l'aquarelle.
- **Switch dans le site** (en haut à droite, « Illustration | Photos ») : chaque visiteur bascule lui-même ; son choix est
  gardé dans son navigateur (localStorage `facades`).
- **Mode par défaut** : `"style"` dans `data/visits.json` = `"aquarelle"` ou `"photos"` (ce que voit un nouveau visiteur).
  « vuelve a las fotos » → `"photos"` ; « vuelve a las acuarelas » → `"aquarelle"` ; commit + push sur `main`, c'est tout
  (rien n'est supprimé, les deux versions restent dans le dépôt). Continuer à générer les aquarelles des nouveaux lieux
  même en mode photos.
- `?photos` ou `?aquarelle` dans l'URL forcent un mode (priorité sur le choix enregistré).
- **Détails qui respirent** (carte ouverte seulement, mode Illustration) : champ `glow` de visits.json, généré par
  `scripts/glow.py` (zones à la main dans `SPOTS`/`CLIPS`). `neon` = halo de néon autour des lettres (jamais dessus) qui grésille en continu (99 Gourmet Royal, 102 Panda Fast Food, 187 Royal Seng ; vert : 206 Thé Vert),
  `lamp` = lampes qui respirent (91, 188 Chez Line), `spot` = focos qui éclairent le bandeau (58 Laolao), `clip` = petit vidéo Opper en boucle posé sur une zone (91 : le chat remue la queue ; toldos 26, 60 ;
  plantes 49, 57 ; lanternes 62, 211, 67 (quatre), 97 (nœuds chinois) ; arbre 94 Kim Long (feuilles qui frémissent : seulement le début de la vidéo, avant que des feuilles tombent, en aller-retour) ; toldos 101, 252, 180, 56, 210, 98, 219, 29 ; passant 315 Le Dragon d'Or — `<nom>-<hash>.mp4` + `.webm`). Passant (sujet qui traverse) : sans last_image, fond vide = médiane des images, la fin fond vers ce fond vide puis réapparition (pas de fondu croisé direct) ; caisse large → `"mask": "rect"` dans CLIPS (masque rectangulaire à bords doux au lieu de l'ellipse). Masque sur mesure (toldos 26, 60) : `"maskimg"` = PNG alpha = union(alpha de l'illu, tout ce que la vidéo peint pendant le clip) × bords doux 8 px ; la `box` couvre toute la zone qui bouge (+ marge). Fiche retournée : détails vivants effacés pendant la rotation (classe `turn`, Safari perd les masques vidéo en 3D), vidéos en pause, retour au recto. Recette : recadrage de l'aquarelle sur papier → wan3.0,
  image = last_image, 4 s 720p (0,40 $), puis découpe sur la zone `box` de CLIPS (ffmpeg, ×2, lutrgb +3/+2/+3), en retirant les images du « saut » final et en fondant la fin dans le début (0,8 s) pour une boucle sans couture. Désactivé si prefers-reduced-motion. Relancer glow.py si l'illu d'un de ces lieux change.
- Version exacte d'avant les aquarelles : branche git `version-fotos` (= main juste avant les aquarelles) (seulement si Javier demande de revenir à ce code-là).

## Partage
Carte ouverte → bouton « Partager » (feuille de partage du téléphone, sinon copie du lien). Le lien est `/s/<id>` :
page `s/<id>.html` avec l'aperçu Open Graph (nom, adresse, image `photos/<id>/og-<hash>.jpg` 1200×630 tirée de l'aquarelle),
qui renvoie vers `/?t=<id>` = site ouvert sur cette fiche. Généré par `scripts/share_pages.py`, lancé automatiquement par
add_photo.py et illustrate.py ; le relancer à la main si `places.json` change (nom, adresse). Committer `s/` et les `og-*.jpg`.

## Inbox (originaux avec GPS)
Javier peut déposer les originaux dans `inbox/` (Safari → github.com → Add file → Upload files → Parcourir/Fichiers).
L'action GitHub `.github/workflows/inbox.yml` lance `scripts/process_inbox.py` : match GPS sûr → visite ajoutée et fichier supprimé ;
sinon le fichier reste et est listé dans `inbox/A_VERIFIER.txt`. Si Javier demande « revisa la bandeja », traite ces cas
à la main (`add_photo.py inbox/X --id N`, en lisant l'enseigne), puis supprime les fichiers traités.
Les pièces jointes du chat Claude arrivent sans EXIF (pas de GPS ni date) : identifier par l'enseigne.

## Règles de design (validées par Javier — ne pas changer sans demande)
- Fond uni couleur papier, sans texture (ni fibres ni taches) : seulement un grain fin monochrome (taille constante, suit le déplacement), au-dessus du trait. La feuille ne montre jamais de bord (zoom/pan bornés).
- Encre brun-noir chaud, trait avec grain ; l'eau en bleu-gris aquarelle, avec grain aussi.
- Seuls les lieux photographiés ont une carte ; les autres = points d'encre très discrets, non cliquables.
- Façades en aquarelle (`illu`, voir plus haut) affichées à la place des cuts ; les cuts restent la base et le repli.
- Façades détourées (`photos/<id>/cut.webp` + `cutthumb.webp`, champ `cut` dans visits.json) : contour précis tracé à la main, ombre intégrée à l'image ; pas de coin plié. Tous les lieux ont un `cut` ; `provisional: true` = recadrage provisoire (obstacle devant), à refaire quand Javier renvoie une photo (régénérer front + cut, retirer provisional).
- Carte : papier blanc chaud, ombres en couches. Photos affichées telles quelles (aucun filtre, vignette ni grain). Ne pas écrire « polaroid » dans l'interface.
- Fiche ouverte : toucher la façade → rotation 3D, le dos = carte papier avec arrondissement, nom, adresse et icône (pin) vers Google Maps.
  La photo secrète (`back`) n'est plus affichée (gardée dans les données). Plus de coin plié.
- Fiche ouverte : pincer/molette = zoom sur la fiche (glisser pour se déplacer) ; dézoomer en dessous de ~0,8 ou toucher à côté → retour à la carte.
- Clic sur une carte → zoom vers le centre, fond éclairci vers le blanc + flou gaussien de la carte (backdrop-filter), transitions douces ; clic sur la carte → retour exact à sa place.
- Cartes : petit éventail (≤5°) uniquement au zoom, retour rapide sans oscillation ; rien au déplacement ; désactivé si prefers-reduced-motion.
- Pas de noms sous les façades (légendes masquées).
- Écartement des façades : une seule disposition globale (calculée au chargement), appliquée progressivement selon le zoom (smoothstep fitS×1,7 → ×3,4), sans transition CSS ni recalcul → aucun saut ; traits d'encre en DOM (.tie) vers le point.
- Pas de boutons de contrôle visibles, sauf : le switch Illustration | Photos (en haut à droite) ; la pilule « Support the project » (fr Soutenir le projet, es Apoya el proyecto)
  (en bas à droite ; sur téléphone sous le titre, lien https://buymeacoffee.com/plusquecafe) ; le slider de zoom à droite (bureau seulement :
  hover + pointeur fin + ≥760 px) ; le bouton partager = icône ronde (en bas au centre, seulement fiche ouverte). Tout sauf partager est masqué fiche ouverte.
- Llovizna : s'il pleut à Paris (Open-Meteo, côté navigateur, cache 15 min), fine pluie à l'aquarelle (traits gris-bleu de l'eau + petites taches qui s'étalent ; sous ~75 % des taches l'encre du plan se dilue et coule un peu (flou sur le canvas #cv même, image d'origine gardée), puis sèche en 7–12 s et revient exactement ; annulé si le plan est redessiné) entre le plan et les façades, papier légèrement humide ; masquée fiche ouverte ; sans animation si prefers-reduced-motion. `?lluvia` (ou `?lluvia=1.5`) force, `?seco` coupe.
- Bureau : cartes plus grandes (MINS .8 au lieu de .5) ; molette = zoom, trackpad à deux doigts = déplacement, ctrl/pincement = zoom ; clavier + − 0 et flèches.
- Langue : selon le téléphone (fr, es, sinon en ; `?lang=xx` pour forcer). Dictionnaire `TX` dans index.html. Le titre « Les traiteurs chinois » reste en français partout.
- Petites notes (bulle + flèche dessinée, microanimations, ~3 s) : après 30 s dans un même mode → vers l'autre mode (une seule fois par appareil, localStorage `nudgeMode`) ;
  après 3 min → vers le café (une fois par visite). `?nudgetest` = délais courts pour tester. Pas d'indication « Pincez pour explorer » (retirée à la demande de Javier). Polices : Cormorant Garamond (tout), Syne (sous-titre, majuscules espacées).

## Développement
Servir en local : `python3 -m http.server` (le fetch ne marche pas en file://). `?demo` affiche des cartes d'exemple si `visits.json` est vide.

