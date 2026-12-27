"""Calcule le prochain créneau de publication libre, avec le décalage horaire exact.

Bibliothèque standard de Python seulement.

Usage :
  python3 creneau.py --parametres assets/parametres.json [--occupe ISO ...] [--maintenant ISO] [--marge 15]

  --occupe     dates déjà programmées dans Buffer sur la chaîne (format ISO 8601, avec Z ou décalage),
               une par option ; elles sont comparées à la minute près.
  --maintenant pour les tests ; sinon l'heure actuelle.
  --marge      minutes minimales entre maintenant et le créneau (15 par défaut).

Sortie : la date du créneau au format attendu par Buffer, par exemple 2027-01-05T12:00:00+01:00.
Code 7 si aucun créneau n'est libre dans les 14 jours.
"""
import argparse
import datetime as dt
import json
import sys

UTC = dt.timezone.utc


def _dernier_dimanche(annee, mois):
    d = dt.date(annee, mois + 1, 1) - dt.timedelta(days=1) if mois < 12 else dt.date(annee, 12, 31)
    while d.weekday() != 6:
        d -= dt.timedelta(days=1)
    return d


def _paris_secours(naif):
    """Heure de Paris sans base de fuseaux : UTC+1, UTC+2 du dernier dimanche de mars au dernier
    dimanche d'octobre (changement à 01:00 UTC). Sert seulement si zoneinfo est indisponible."""
    a = naif.year
    debut = dt.datetime.combine(_dernier_dimanche(a, 3), dt.time(1, 0), UTC)
    fin = dt.datetime.combine(_dernier_dimanche(a, 10), dt.time(1, 0), UTC)
    for decalage in (2, 1):
        tz = dt.timezone(dt.timedelta(hours=decalage))
        local = naif.replace(tzinfo=tz)
        ete = debut <= local.astimezone(UTC) < fin
        if (decalage == 2) == ete:
            return local
    return naif.replace(tzinfo=dt.timezone(dt.timedelta(hours=1)))


def localiser(naif, fuseau):
    try:
        from zoneinfo import ZoneInfo
        return naif.replace(tzinfo=ZoneInfo(fuseau))
    except Exception:
        if fuseau != "Europe/Paris":
            raise
        return _paris_secours(naif)


def lire_iso(texte):
    texte = texte.strip().replace("Z", "+00:00")
    d = dt.datetime.fromisoformat(texte)
    if d.tzinfo is None:
        raise ValueError("date sans fuseau : %s" % texte)
    return d


def prochain_creneau(creneaux, fuseau, occupes, maintenant, marge_min=15, jours=14):
    occupes_min = {o.astimezone(UTC).replace(second=0, microsecond=0) for o in occupes}
    limite = maintenant + dt.timedelta(minutes=marge_min)
    # On part de la veille (en UTC) pour couvrir tous les décalages, puis on écarte ce qui est passé.
    jour0 = maintenant.astimezone(UTC).date() - dt.timedelta(days=1)
    for k in range(jours + 2):
        jour = jour0 + dt.timedelta(days=k)
        for c in sorted(creneaux):
            h, m = (int(x) for x in c.split(":"))
            cand = localiser(dt.datetime.combine(jour, dt.time(h, m)), fuseau)
            if cand < limite:
                continue
            if cand.astimezone(UTC).replace(second=0, microsecond=0) in occupes_min:
                continue
            return cand
    return None


def format_buffer(d):
    return d.isoformat(timespec="seconds")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--parametres", required=True)
    ap.add_argument("--occupe", action="append", default=[])
    ap.add_argument("--maintenant", default="")
    ap.add_argument("--marge", type=int, default=15)
    a = ap.parse_args(argv)
    with open(a.parametres, encoding="utf-8") as f:
        pub = json.load(f)["publication"]
    maintenant = lire_iso(a.maintenant) if a.maintenant else dt.datetime.now(UTC)
    occupes = [lire_iso(o) for o in a.occupe]
    c = prochain_creneau(pub["creneaux"], pub["fuseau"], occupes, maintenant, a.marge)
    if c is None:
        print("aucun créneau libre dans les 14 jours")
        return 7
    print(format_buffer(c))
    return 0


if __name__ == "__main__":
    sys.exit(main())
