"""Fabrique tout-en-un.md : SKILL.md et les fichiers de référence mis bout à bout, dans l'ordre
des étapes, pour une IA qui n'installe pas de skill (Muse) et pour la page Notion.

À relancer après chaque changement de SKILL.md ou d'un fichier de référence.

Usage :
  python3 scripts/tout_en_un.py              écrit tout-en-un.md à la racine de la skill
  python3 scripts/tout_en_un.py --verifier   code 1 si tout-en-un.md n'est plus à jour
"""
import argparse
import glob
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(ICI)

ENTETE = """# video-motion-tiktok — version tout-en-un

Fichier généré par `scripts/tout_en_un.py` à partir de SKILL.md et des fichiers de référence : ne le modifie pas à la main.

Mode d'emploi pour une IA sans installation de skill : suis les étapes de la première partie. Quand une étape te dit « Lis maintenant `references/…` », lis la section de ce fichier qui porte ce nom, et seulement elle. Les scripts et les ressources (`scripts/`, `assets/`) sont dans le dépôt GitHub indiqué par ta tâche, aux mêmes chemins.
"""


def ordre_references(skill):
    refs = sorted(glob.glob(os.path.join(skill, "references", "**", "*.md"), recursive=True))
    rel = [os.path.relpath(r, skill).replace(os.sep, "/") for r in refs]
    etapes = sorted((r for r in rel if re.match(r"references/\d{2}", r)), key=lambda r: r)
    autres = [r for r in rel if r not in etapes]
    return etapes + sorted(autres)


def fabriquer(skill=SKILL):
    morceaux = [ENTETE.rstrip("\n")]
    with open(os.path.join(skill, "SKILL.md"), encoding="utf-8") as f:
        morceaux.append("\n---\n\n## Fichier : SKILL.md\n\n" + f.read().strip("\n"))
    for rel in ordre_references(skill):
        with open(os.path.join(skill, rel), encoding="utf-8") as f:
            morceaux.append("\n---\n\n## Fichier : %s\n\n%s" % (rel, f.read().strip("\n")))
    return "\n".join(morceaux) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill", default=SKILL)
    ap.add_argument("--verifier", action="store_true")
    a = ap.parse_args(argv)
    texte = fabriquer(a.skill)
    cible = os.path.join(a.skill, "tout-en-un.md")
    if a.verifier:
        actuel = open(cible, encoding="utf-8").read() if os.path.exists(cible) else ""
        if actuel != texte:
            print("tout-en-un.md n'est plus à jour : relance python3 scripts/tout_en_un.py")
            return 1
        print("ok : tout-en-un.md à jour")
        return 0
    with open(cible, "w", encoding="utf-8") as f:
        f.write(texte)
    print("tout-en-un.md écrit (%d caractères)" % len(texte))
    return 0


if __name__ == "__main__":
    sys.exit(main())
