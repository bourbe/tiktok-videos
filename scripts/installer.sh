#!/usr/bin/env bash
# Prépare la machine pour la skill video-motion-tiktok. À lancer une fois par session.
#
#   bash scripts/installer.sh
#
# 1. Vérifie python3, ffmpeg et ffprobe (obligatoires) et git (facultatif : le journal peut
#    aussi être écrit par l'API GitHub).
# 2. Garde le python du système s'il a déjà numpy et cairocffi ; sinon crée un environnement
#    virtuel (le pip du système est souvent verrouillé) et les y installe.
# 3. Copie les polices du dossier assets/polices/ (ou de assets/polices.zip, ancien format du
#    dépôt) dans ~/.fonts, lance fc-cache et vérifie qu'Anton et Inter Display sont reconnues.
#
# Dernière ligne affichée : PYTHON=<chemin du python à utiliser pour frames.py, render.py, etc.>
# Codes de sortie : 0 prêt ; 2 outil obligatoire absent ; 3 installation Python impossible ;
# 4 polices non reconnues.
set -u

ICI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL="$(dirname "$ICI")"
VENV="${VMT_VENV:-$HOME/.venv-video-motion-tiktok}"
if [ -n "${VMT_POLICES:-}" ]; then
  POLICES="$VMT_POLICES"
elif [ -d "$SKILL/assets/polices" ]; then
  POLICES="$SKILL/assets/polices"
else
  POLICES="$SKILL/assets/polices.zip"
fi
DOSSIER_POLICES="${VMT_DOSSIER_POLICES:-$HOME/.fonts}"

manque=0
for outil in python3 ffmpeg ffprobe; do
  if ! command -v "$outil" >/dev/null 2>&1; then
    echo "MANQUE : $outil (obligatoire)"
    manque=1
  fi
done
[ "$manque" -eq 0 ] || exit 2
command -v git >/dev/null 2>&1 || echo "AVERTISSEMENT : git absent ; le journal sera écrit par l'API GitHub."
echo "python3 : $(python3 --version 2>&1) ; ffmpeg : $(ffmpeg -version 2>/dev/null | head -n1 | cut -d' ' -f3)"

modules_ok() { "$1" -c "import numpy, cairocffi" >/dev/null 2>&1; }

PY="$(command -v python3)"
if modules_ok "$PY"; then
  echo "numpy et cairocffi déjà présents dans le python du système."
else
  if [ ! -x "$VENV/bin/python" ]; then
    python3 -m venv --system-site-packages "$VENV" >/dev/null 2>&1 || python3 -m venv "$VENV" >/dev/null 2>&1 || {
      echo "ERREUR : impossible de créer l'environnement virtuel $VENV"; exit 3; }
  fi
  PY="$VENV/bin/python"
  if ! modules_ok "$PY"; then
    "$PY" -m pip install --quiet numpy cairocffi || { echo "ERREUR : installation de numpy et cairocffi impossible"; exit 3; }
  fi
  modules_ok "$PY" || { echo "ERREUR : numpy ou cairocffi toujours introuvable"; exit 3; }
  echo "Environnement virtuel prêt : $VENV"
fi

if [ -e "$POLICES" ]; then
  mkdir -p "$DOSSIER_POLICES"
  "$PY" - "$POLICES" "$DOSSIER_POLICES" <<'PYEOF'
import sys, zipfile, os, shutil
source, dest = sys.argv[1], sys.argv[2]
if os.path.isdir(source):
    for n in os.listdir(source):
        if n.lower().endswith((".ttf", ".otf")):
            shutil.copyfile(os.path.join(source, n), os.path.join(dest, n))
else:
    with zipfile.ZipFile(source) as z:
        for n in z.namelist():
            if n.lower().endswith((".ttf", ".otf")):
                with z.open(n) as src, open(os.path.join(dest, os.path.basename(n)), "wb") as out:
                    out.write(src.read())
PYEOF
  command -v fc-cache >/dev/null 2>&1 && fc-cache -f "$DOSSIER_POLICES" >/dev/null 2>&1
else
  echo "AVERTISSEMENT : $POLICES introuvable ; les polices doivent déjà être installées."
fi

if command -v fc-list >/dev/null 2>&1; then
  fc-list | grep -qi "Anton" || { echo "ERREUR : police Anton non reconnue"; exit 4; }
  fc-list | grep -qi "Inter Display" || { echo "ERREUR : police Inter Display non reconnue"; exit 4; }
  echo "Polices Anton et Inter Display reconnues."
else
  echo "AVERTISSEMENT : fc-list absent ; impossible de vérifier les polices."
fi

echo "PYTHON=$PY"
exit 0
