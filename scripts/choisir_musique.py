"""Choisit la piste son à donner à render.py.

Règle : la vidéo source si elle a une piste son (render.py la répète si elle est plus courte).
Sinon, une autre vidéo du stock, avec une piste son et plus longue que la nouvelle vidéo, tirée
au hasard ; le tirage dépend du numéro de la vidéo, pour pouvoir la refaire à l'identique.

Prérequis : Python 3 et ffprobe. Avec --spec, le script lit aussi la durée prévue dans render.py
(il faut alors numpy et cairocffi, comme pour le rendu).

Usage :
  python3 choisir_musique.py --numero N --source <video.mp4> (--spec <N_complet.json> | --duree-cible S)
                             [--candidat <video.mp4> ...] [--json]

Sortie : le chemin de la piste à utiliser. Code 4 si la source n'a pas de son et qu'aucune
candidate ne convient : la vidéo est alors écartée avec le motif « sans_son ».
"""
import argparse
import contextlib
import io
import json
import os
import random
import re
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))


def sonder(video):
    """Renvoie (durée en secondes, a une piste son)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                        "-of", "json", video], capture_output=True, text=True)
    if r.returncode != 0:
        return 0.0, False
    d = json.loads(r.stdout or "{}")
    duree = float(d.get("format", {}).get("duration") or 0)
    son = any(s.get("codec_type") == "audio" for s in d.get("streams", []))
    return duree, son


def duree_prevue(spec):
    """Durée de la vidéo que render.py va produire, calculée par render.py lui-même."""
    sys.path.insert(0, ICI)
    import render  # noqa: E402  (render.py fourni, jamais modifié)
    with contextlib.redirect_stdout(io.StringIO()):
        render.load_spec(spec)
    return sum(d for _, d in render.SCENES) + 6 / render.FPS


def numero_de(chemin):
    m = re.search(r"(\d{6})", os.path.basename(chemin))
    return m.group(1) if m else os.path.basename(chemin)


def choisir(numero, source, duree_cible, candidats):
    duree_src, son_src = sonder(source)
    if son_src:
        return {"piste": source, "raison": "source avec son", "duree_source": duree_src}
    eligibles = []
    for c in sorted(set(candidats)):
        if os.path.abspath(c) == os.path.abspath(source):
            continue
        d, son = sonder(c)
        if son and d >= duree_cible:
            eligibles.append(c)
    eligibles.sort(key=numero_de)
    if not eligibles:
        return {"piste": None, "raison": "source sans son et aucune candidate avec son assez longue",
                "duree_cible": duree_cible}
    graine = int(re.sub(r"\D", "", str(numero)) or 0)
    piste = random.Random(graine).choice(eligibles)
    return {"piste": piste, "raison": "source sans son ; musique reprise d'une autre vidéo",
            "duree_cible": duree_cible, "candidates": len(eligibles)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--numero", required=True)
    ap.add_argument("--source", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--spec")
    g.add_argument("--duree-cible", type=float)
    ap.add_argument("--candidat", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    cible = a.duree_cible if a.duree_cible is not None else duree_prevue(a.spec)
    r = choisir(a.numero, a.source, cible, a.candidat)
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    elif r["piste"]:
        print(r["piste"])
    else:
        print("AUCUNE : " + r["raison"])
    return 0 if r["piste"] else 4


if __name__ == "__main__":
    sys.exit(main())
