# Les 3 réglages de render.py

Texte à garder mot pour mot (fourni par Clark le 27/12/2026).

J'ai ajouté les trois réglages au script et régénéré la vidéo 01 : « why_few_people_succeed_v2.mp4 ». Le script mis à jour est dans « render.py ».
1. Une couleur différente d'une vidéo à l'autre

* Il y a 6 palettes : vert, orange, cyan, rose, jaune et menthe. Tu les vois côte à côte dans « themes.jpg ».
* La palette est choisie d'après le numéro de la vidéo : la 01 est orange, la 02 cyan, et ainsi de suite en boucle.
* Tu peux aussi imposer une palette pour une vidéo dans son fichier de textes, par exemple `"theme": "gold"`.

2. Une miniature

* Elle est enregistrée à part : « why_few_people_succeed_v2_miniature.png ». On y voit l'accroche complète, le badge « 4 HABITS » et xyz75.com.
* Tout est placé dans la partie que TikTok garde visible dans la grille du profil.
* Elle sert aussi de toute première image de la vidéo, pendant 0,2 seconde. La raison : avec l'offre gratuite de Buffer, la couverture de vidéo personnalisée n'est pas incluse ; elle ne l'est qu'à partir de l'offre Essentials. TikTok prend alors souvent la première image comme miniature (hypothèse à vérifier sur ta première publication). [buffer](https://buffer.com/r/082c8)

3. Un rythme plus lent

* Tout est 25 % plus lent : les textes apparaissent plus doucement et restent plus longtemps à l'écran.
* La vidéo passe de 22,8 à 28,7 secondes.
* Le réglage `"pace"` permet de l'ajuster : 1.0 pour le rythme d'origine, 1.25 par défaut, 1.4 pour encore plus lent.
