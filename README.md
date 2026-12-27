# tiktok-videos

Dépôt commun à Muse et à Claude pour la skill « vidéo motion TikTok ».

- `journal.csv` : le journal des vidéos traitées. Une ligne par vidéo, ajoutée par l'IA qui l'a traitée (Muse ou Claude). La prochaine vidéo à traiter est la première de BUSINESS_01, puis de BUSINESS_02, par numéro croissant, qui n'apparaît pas dans le journal.
- `scripts/` : les scripts de la skill (frames.py, validate_spec.py, render.py). Ils ne demandent que Python 3, numpy, cairocffi et ffmpeg.
- `assets/polices.zip` : les polices Anton et Inter Display (licence SIL Open Font License 1.1, fichier LICENCES.txt inclus).

Les instructions de la skill (déroulé, règles, consigne) sont dans Notion, page « Skill — vidéo motion TikTok ». Ce dépôt ne contient aucune vidéo ni aucun secret.

## Colonnes du journal

| Colonne | Contenu |
| --- | --- |
| numero | Numéro de la vidéo source, sur 6 chiffres |
| dossier | BUSINESS_01 ou BUSINESS_02 |
| statut | publiee, programmee, brouillon, ecartee ou erreur |
| motif | Motif d'écart (vide sinon) |
| date | Date du traitement (AAAA-MM-JJ) |
| executant | muse ou claude |
| buffer_post_id | Identifiant de la publication dans Buffer |
| tiktok_url | Lien de la vidéo publiée |
| note | Remarque libre |

Une seule IA traite les vidéos à la fois : ne pas lancer Muse et Claude la même nuit.
