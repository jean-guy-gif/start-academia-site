"""Dates de modification significative, calculées contre un arbre Git explicite."""
import argparse
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

from contenu_significatif import Document, descendants, empreinte

SITE = 'https://www.start-academia.fr'
NS = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
PARIS = ZoneInfo('Europe/Paris')
CHEMIN = re.compile(r'/(?:[a-zA-Z0-9_-]+/)*')

# Rattrapage unique après la correction historique. Les instants sont ceux
# des statuts Vercel de production réussis, et non les dates d'auteur Git.
DEBUT_RATTRAPAGE = 'bbdb590cd142807a1d90fb07afd0ca7b15f95272'
PUBLICATIONS_RATTRAPAGE = (
    ('5936b6956319d43989899c590de28bf5c59e0983', '2026-12-08T08:12:04Z'),
    ('e1d2329f20788ef91eaec4f7f985ab88389e7474', '2026-12-08T08:14:19Z'),
    ('d190dbd5e843c2383f8cfb26d1e981cae19d5308', '2026-12-08T10:01:11Z'),
    ('2466ad7e09ed8a17bb15d431eb1336760e543ddb', '2026-12-08T14:16:17Z'),
)


def jour_paris():
    return datetime.now(PARIS).date()


def date_valide(valeur, aujourd_hui):
    resultat = date.fromisoformat(valeur)
    if resultat.isoformat() != valeur or resultat > aujourd_hui:
        raise ValueError(f'lastmod invalide ou futur : {valeur}')
    return resultat


def lire_sitemap(octets, aujourd_hui):
    if b'<!DOCTYPE' in octets or b'<!ENTITY' in octets:
        raise ValueError('Déclaration XML interdite dans le sitemap')
    doc = ET.fromstring(octets)
    if doc.tag != NS+'urlset' or doc.attrib or not len(doc):
        raise ValueError('Un sitemap de pages non vide est requis')
    entrees = {}
    for noeud in doc:
        balises = [x.tag for x in noeud]
        if (noeud.tag != NS+'url' or balises not in ([NS+'loc'],[NS+'loc',NS+'lastmod'])
                or noeud.attrib or any(x.attrib or len(x) for x in noeud)):
            raise ValueError('Entrée sitemap invalide')
        url = noeud.findtext(NS+'loc')
        chemin = url.removeprefix(SITE)
        if not url.startswith(SITE+'/') or not CHEMIN.fullmatch(chemin) or chemin in entrees:
            raise ValueError(f'URL sitemap invalide ou dupliquée : {url}')
        valeur = noeud.findtext(NS+'lastmod')
        entrees[chemin] = None if valeur is None else date_valide(valeur,aujourd_hui)
    return entrees


def chemin_html(chemin):
    return chemin.lstrip('/')+'index.html'


def est_canonique(source, chemin):
    noeuds = list(descendants(Document(source).racine))
    canoniques = [n.attributs.get('href') for n in noeuds if n.balise=='link'
                  and 'canonical' in (n.attributs.get('rel') or '').lower().split()]
    robots = [n.attributs.get('content') or '' for n in noeuds if n.balise=='meta'
              and (n.attributs.get('name') or '').lower() in {'robots','googlebot','bingbot'}]
    return canoniques==[SITE+chemin] and not any(re.search(r'\b(?:noindex|none)\b',x,re.I) for x in robots)


def git(*args, racine=None):
    resultat = subprocess.run(['git', *args],cwd=racine,capture_output=True,check=False)
    if resultat.returncode:
        raise ValueError(f'Référence Git ou fichier inaccessible : {args[-1]}')
    return resultat.stdout


def arbre_git(revision, *, racine=None):
    sha = git('rev-parse','--verify','--end-of-options',revision+'^{commit}',racine=racine).decode().strip()

    @lru_cache(maxsize=None)
    def lire(fichier):
        return git('show',f'{sha}:{fichier}',racine=racine)
    return sha,lire


def arbre_candidat(*, racine=None):
    racine = Path(git('rev-parse','--show-toplevel',racine=racine).decode().strip()).resolve()

    def lire(fichier):
        chemin = (racine/fichier).resolve()
        if not chemin.is_relative_to(racine):
            raise ValueError('Ressource hors du candidat')
        return chemin.read_bytes()
    return racine,lru_cache(maxsize=None)(lire)


def changements(ancienne, nouvelle, lire_avant, lire_apres, *, verifier_retraits=True):
    resultat = []
    for chemin in sorted(ancienne.keys()-nouvelle.keys()):
        if verifier_retraits:
            try:
                source = lire_apres(chemin_html(chemin)).decode()
            except FileNotFoundError:
                continue
            if est_canonique(source,chemin):
                raise ValueError(f'Retrait du sitemap alors que la page reste canonique : {chemin}')
    for chemin in nouvelle:
        fichier = chemin_html(chemin)
        source = lire_apres(fichier).decode()
        if not est_canonique(source,chemin):
            raise ValueError(f'Page du sitemap non canonique ou non indexable : {chemin}')
        apres = empreinte(source,chemin,lire_apres)
        if chemin not in ancienne or apres != empreinte(lire_avant(fichier).decode(),chemin,lire_avant):
            resultat.append(chemin)
    return resultat


def dates_attendues(ancienne,nouvelle,modifies,preparation,aujourd_hui,publication=False):
    if modifies and preparation is None:
        raise ValueError('Indiquer une date explicite de préparation pour les pages modifiées')
    if modifies and publication and preparation != aujourd_hui:
        raise ValueError('Date de préparation périmée pour publication en Europe/Paris. Repréparer et valider le candidat.')
    if preparation is not None and preparation > aujourd_hui:
        raise ValueError('Date de préparation future')
    modifies = set(modifies)
    attendues = {}
    for chemin in nouvelle:
        historique = ancienne.get(chemin)
        if chemin in modifies and historique and preparation < historique:
            raise ValueError(f'Date antérieure au lastmod validé : {chemin}')
        attendues[chemin] = preparation if chemin in modifies else historique
    return attendues


def comparer_sitemaps(lire_avant, lire_apres, aujourd_hui):
    ancienne = lire_sitemap(lire_avant('sitemap.xml'), aujourd_hui)
    nouvelle = lire_sitemap(lire_apres('sitemap.xml'), aujourd_hui)
    return ancienne, nouvelle, changements(ancienne, nouvelle, lire_avant, lire_apres)


def verifier_dates(nouvelle, attendues):
    if nouvelle != attendues:
        ecarts = [chemin for chemin in nouvelle if nouvelle[chemin] != attendues[chemin]]
        raise ValueError('Dates non concordantes : '+', '.join(ecarts))


def dates_rattrapage(sha, ancienne, nouvelle, modifies, aujourd_hui, *, racine=None):
    if sha != PUBLICATIONS_RATTRAPAGE[-1][0] or modifies or list(ancienne) != list(nouvelle):
        raise ValueError('Rattrapage du 8 décembre inapplicable à cette base ou à ce contenu')
    return rejouer_rattrapage(aujourd_hui, racine=racine)[0]


def rejouer_rattrapage(aujourd_hui, *, racine=None):
    """Retourne les dates corrigées et les changements par publication attestée."""
    parent = DEBUT_RATTRAPAGE
    _, avant = arbre_git(parent, racine=racine)
    historique = lire_sitemap(avant('sitemap.xml'), aujourd_hui)
    memoire = historique.copy()
    journal = []
    for sha, publication in PUBLICATIONS_RATTRAPAGE:
        if git('rev-parse', sha+'^', racine=racine).decode().strip() != parent:
            raise ValueError('Historique du rattrapage interrompu')
        _, apres = arbre_git(sha, racine=racine)
        if lire_sitemap(apres('sitemap.xml'), aujourd_hui) != historique:
            raise ValueError('Le sitemap historique a évolué pendant le rattrapage')
        modifies = changements(historique, historique, avant, apres)
        jour = date_valide(datetime.fromisoformat(publication).astimezone(PARIS).date().isoformat(),
                           aujourd_hui)
        memoire = dates_attendues(memoire, historique, modifies, jour, aujourd_hui)
        journal.append((sha, publication, modifies))
        parent, avant = sha, apres
    return memoire, journal


def serialiser(entrees):
    lignes = ['<?xml version="1.0" encoding="UTF-8"?>','<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for chemin,valeur in entrees.items():
        balise = f'<lastmod>{valeur.isoformat()}</lastmod>' if valeur else ''
        lignes.append(f'  <url><loc>{SITE}{chemin}</loc>{balise}</url>')
    return ('\n'.join(lignes+['</urlset>',''])).encode()


def date_du_commit(*, racine=None):
    message = git('show','-s','--format=%B','HEAD',racine=racine)
    resultat = subprocess.run(['git','interpret-trailers','--parse'],input=message,check=True,capture_output=True)
    dates = [l.partition(':')[2].strip() for l in resultat.stdout.decode().splitlines()
             if l.partition(':')[0].lower()=='lastmod-date']
    if len(dates)>1:
        raise ValueError('Une seule ligne Lastmod-Date est autorisée')
    return dates[0] if dates else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',required=True)
    parser.add_argument('--date')
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare',action='store_true')
    mode.add_argument('--check',action='store_true')
    parser.add_argument('--publication',action='store_true')
    parser.add_argument('--autoriser-rattrapage-20261208', action='store_true',
                        help='Vérifier uniquement le rattrapage daté et attesté lors du premier déploiement')
    args=parser.parse_args()
    try:
        maintenant=jour_paris()
        sha,lire_avant=arbre_git(args.base)
        if subprocess.run(['git','merge-base','--is-ancestor',sha,'HEAD']).returncode:
            raise ValueError('La base doit être un ancêtre du candidat. Actualiser le candidat depuis main.')
        racine,lire_apres=arbre_candidat()
        ancienne,nouvelle,modifies=comparer_sitemaps(lire_avant,lire_apres,maintenant)
        for chemin in modifies:
            print(f'Changement significatif : {chemin}')
        saisie=args.date or (date_du_commit() if args.check and modifies else None)
        preparation=date_valide(saisie,maintenant) if saisie is not None else None
        attendues=dates_attendues(ancienne,nouvelle,modifies,preparation,maintenant,args.publication)
        if (nouvelle != attendues and args.check and args.autoriser_rattrapage_20261208
                and sha == PUBLICATIONS_RATTRAPAGE[-1][0] and not modifies
                and list(ancienne) == list(nouvelle)):
            attendues = dates_rattrapage(sha,ancienne,nouvelle,modifies,maintenant)
            if nouvelle == attendues:
                print('Rattrapage historique vérifié contre les quatre publications attestées.')
        if nouvelle!=attendues:
            if args.check:
                verifier_dates(nouvelle,attendues)
            (racine/'sitemap.xml').write_bytes(serialiser(attendues))
        print(f'lastmod : {len(nouvelle)} URL, {len(modifies)} mises à jour significatives.')
    except (OSError,ValueError,TypeError,ET.ParseError,subprocess.CalledProcessError) as erreur:
        print(f'lastmod : {erreur}',file=sys.stderr)
        return 1
    return 0


if __name__=='__main__':
    sys.exit(main())
