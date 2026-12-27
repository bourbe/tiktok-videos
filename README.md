# tiktok-videos

Dépôt commun à Muse et à Claude pour la skill video-motion-tiktok, version 1.0. Il contient le journal des vidéos traitées, ainsi que les scripts et les ressources de la skill, aux mêmes chemins que dans la skill. Les instructions (SKILL.md et ses fichiers de référence) sont dans la skill elle-même, et en un seul fichier (tout-en-un.md) dans Notion pour Muse.

Ce dépôt est public : il ne contient aucune vidéo ni aucun secret. Les identifiants Buffer de `assets/parametres.json` désignent l'organisation et la chaîne ; ils ne donnent aucun accès sans clé.

## Contenu

| Chemin | Rôle |
| --- | --- |
| `journal.csv` | Journal des vidéos traitées, une ligne par vidéo, écrit par l'IA qui l'a traitée |
| `assets/parametres.json` | Tous les réglages : dossiers Drive, chaîne Buffer, légende, étiquettes, créneaux, mode (`reel` ou `test`), carte finale |
| `assets/polices/` | Anton et Inter Display, avec leur licence (SIL Open Font License 1.1) |
| `assets/exemples/` | Deux fichiers de textes validés (vidéos 01 et 02) |
| `assets/miniatures/`, `assets/reglages.md` | Les 6 palettes, la miniature de référence et le texte des 3 réglages |
| `assets/journal-format.csv` | Modèle du journal 1.0 |
| `scripts/frames.py`, `validate_spec.py`, `render.py` | Planche d'images, contrôle du fichier de textes, rendu (versions testées, jamais modifiées) |
| `scripts/installer.sh` | Prépare la machine (environnement Python, polices) |
| `scripts/journal.py` | Lit et écrit le journal (vidéo suivante, ajout, vidéos publiées) |
| `scripts/creneau.py` | Prochain créneau de publication libre |
| `scripts/choisir_musique.py` | Piste son, ou musique d'une autre vidéo si la source est muette |
| `scripts/controle_video.py` | Contrôle de la vidéo produite |
| `scripts/tout_en_un.py`, `verifier_tests.py` | Version tout-en-un de la skill ; notation du kit de tests |

`assets/polices.zip` et `assets/exemple_000001.json` sont les fichiers de la version 0.9. `installer.sh` lit encore `polices.zip` si le dossier `assets/polices/` manque.

## Journal

Colonnes : numero, dossier, statut, motif, date, executant, buffer_post_id, tiktok_url, note, version. La colonne version est ajoutée par `journal.py` à la première écriture de la version 1.0.

- Statuts : publiee, programmee, brouillon, ecartee, a_revoir, erreur.
- La vidéo suivante est la première de BUSINESS_01, puis de BUSINESS_02, par numéro croissant, qui n'apparaît pas dans le journal.
- Une seule IA par jour : Muse chaque jour, Claude seulement en secours.
- Message de commit : `journal : NNNNNN statut (executant)`.
