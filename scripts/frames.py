"""Extrait des images d'une vidéo et les assemble en une planche, pour qu'une IA lise les textes affichés.

Prérequis : Python 3 et ffmpeg (aucune bibliothèque Python à installer).

Usage :
  python3 frames.py <video.mp4> <dossier_sortie> [nombre_images]

  nombre_images : 4 par défaut (à 10 %, 35 %, 60 % et 85 % de la durée).
  Au-delà de 4 (jusqu'à 12), les images sont réparties de 5 % à 95 % de la durée.

Sortie dans <dossier_sortie> :
  image_01.jpg, image_02.jpg...  une image par moment, en 540 x 960
  planche.jpg                     toutes les images en une seule, 2 colonnes (jusqu'à 4 images)
                                  ou 4 colonnes (au-delà), numérotées dans l'ordre de lecture
"""
import json
import math
import os
import subprocess
import sys


def duree(video):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", video],
        capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def positions(n):
    if n == 4:
        return [0.10, 0.35, 0.60, 0.85]
    return [0.05 + 0.90 * i / (n - 1) for i in range(n)]


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    video, dossier = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    if not 1 <= n <= 12:
        sys.exit("Le nombre d'images doit être compris entre 1 et 12.")
    os.makedirs(dossier, exist_ok=True)
    d = duree(video)
    noms = []
    for i, p in enumerate(positions(n) if n > 1 else [0.5], start=1):
        nom = os.path.join(dossier, "image_%02d.jpg" % i)
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % (p * d), "-i", video,
             "-frames:v", "1", "-vf", "scale=540:960", "-q:v", "3", nom],
            check=True)
        noms.append((nom, round(p * d, 2)))
    cols = 2 if n <= 4 else 4
    rows = math.ceil(n / cols)
    planche = os.path.join(dossier, "planche.jpg")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-framerate", "1",
         "-i", os.path.join(dossier, "image_%02d.jpg"),
         "-vf", "tile=%dx%d:padding=8:color=white" % (cols, rows),
         "-frames:v", "1", "-q:v", "3", planche],
        check=True)
    print(json.dumps({"duree_s": round(d, 2), "images": [
        {"fichier": os.path.basename(f), "seconde": s} for f, s in noms],
        "planche": os.path.basename(planche), "colonnes": cols, "lignes": rows},
        ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
