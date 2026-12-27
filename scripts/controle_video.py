"""Contrôle une vidéo produite par render.py avant sa publication.

Vérifie : fichier lisible, dimensions et cadence de render.py, durée entre 15 et 60 s,
piste son présente, poids sous 15 Mo. Peut aussi extraire la dernière image (carte finale),
pour vérifier à l'œil que la mention publicitaire est visible.

Prérequis : Python 3, ffprobe et ffmpeg. Les dimensions et la cadence sont lues dans render.py
(sans l'importer), pour rester alignées sur le moteur de rendu.

Usage :
  python3 controle_video.py <video.mp4> [--image-fin controle_fin.jpg] [--json]
                            [--duree-min 15] [--duree-max 60] [--poids-max-mo 15]

Sortie : « ok » suivi du résumé, ou la liste des écarts (code 1). La vidéo passe alors en « a_revoir ».
"""
import argparse
import json
import os
import re
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))


def attendus_render(chemin=os.path.join(ICI, "render.py")):
    with open(chemin, encoding="utf-8") as f:
        m = re.search(r"^W,\s*H,\s*FPS\s*=\s*(\d+),\s*(\d+),\s*(\d+)", f.read(), re.M)
    if not m:
        raise RuntimeError("dimensions introuvables dans render.py")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def sonder(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:stream=codec_type,width,height,r_frame_rate",
                        "-of", "json", video], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return json.loads(r.stdout or "{}")


def controler(video, duree_min=15.0, duree_max=60.0, poids_max_mo=15.0, render_py=None):
    w_att, h_att, fps_att = attendus_render(render_py) if render_py else attendus_render()
    ecarts, resume = [], {}
    if not os.path.exists(video):
        return ["fichier absent"], resume
    poids = os.path.getsize(video) / (1024 * 1024)
    resume["poids_mo"] = round(poids, 2)
    info = sonder(video)
    if not info:
        return ["fichier illisible par ffprobe"], resume
    duree = float(info.get("format", {}).get("duration") or 0)
    resume["duree_s"] = round(duree, 2)
    flux = info.get("streams", [])
    videos = [s for s in flux if s.get("codec_type") == "video"]
    son = any(s.get("codec_type") == "audio" for s in flux)
    resume["son"] = son
    if not videos:
        ecarts.append("aucune piste vidéo")
    else:
        v = videos[0]
        resume["dimensions"] = "%sx%s" % (v.get("width"), v.get("height"))
        num, _, den = (v.get("r_frame_rate") or "0/1").partition("/")
        fps = float(num) / float(den or 1) if float(den or 1) else 0
        resume["cadence"] = round(fps, 2)
        if (v.get("width"), v.get("height")) != (w_att, h_att):
            ecarts.append("dimensions %s au lieu de %dx%d" % (resume["dimensions"], w_att, h_att))
        if abs(fps - fps_att) > 0.01:
            ecarts.append("cadence %.2f au lieu de %d i/s" % (fps, fps_att))
    if not (duree_min <= duree <= duree_max):
        ecarts.append("durée %.1f s hors des bornes %g à %g s" % (duree, duree_min, duree_max))
    if not son:
        ecarts.append("pas de piste son")
    if poids > poids_max_mo:
        ecarts.append("poids %.1f Mo au-dessus de %g Mo" % (poids, poids_max_mo))
    return ecarts, resume


def extraire_fin(video, sortie, duree):
    t = max(0.0, duree - 0.5)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % t, "-i", video, "-frames:v", "1",
                    "-q:v", "3", sortie], check=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--image-fin", default="")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--duree-min", type=float, default=15.0)
    ap.add_argument("--duree-max", type=float, default=60.0)
    ap.add_argument("--poids-max-mo", type=float, default=15.0)
    a = ap.parse_args(argv)
    ecarts, resume = controler(a.video, a.duree_min, a.duree_max, a.poids_max_mo)
    if a.image_fin and "duree_s" in resume:
        extraire_fin(a.video, a.image_fin, resume["duree_s"])
        resume["image_fin"] = a.image_fin
    if a.json:
        print(json.dumps({"ok": not ecarts, "ecarts": ecarts, "resume": resume}, ensure_ascii=False))
    elif ecarts:
        for e in ecarts:
            print("ECART " + e)
    else:
        print("ok " + json.dumps(resume, ensure_ascii=False))
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
