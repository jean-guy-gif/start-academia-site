"""Contrôle la concordance des sorties QualiOF avant publication."""
import argparse
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

from approbations_qualiof import verifier_approbations
from chiffres import appliquer, valeurs
from course_jsonld import mentions_cours, noeud_cours
from fiches_map import FICHES, FICHES_FAQ_MODALITE, QUESTION_MODALITE
from formations import catalogue
from pedagogie_qualiof import LIBELLES
from sitemap_lastmod import (
    arbre_candidat, arbre_git, comparer_sitemaps, date_du_commit, date_valide,
    dates_attendues, dates_rattrapage, git, jour_paris, lire_sitemap, serialiser, verifier_dates,
)
from sync_qualiof import (
    Invalide, avec_agregats, horodatage, lire_export, projeter_agregats, valider_export,
)


RACINE = Path(__file__).resolve().parents[1]
SITE = 'https://www.start-academia.fr'


# Les FAQ d’offre renvoient à la fiche, tandis que les questions réglementaires
# et les démonstrations restent libres de parler d’autres formats.
FAQS_OFFRE = {
    'index.html': 'Où ont lieu les formations ?',
    'formation-ia-immobilier/index.html': 'Où se déroule la formation ?',
    'formation-ia-nice/index.html': 'Où ont lieu les formations IA immobilier dans les Alpes-Maritimes ?',
    'formation-immobilier-nice/index.html': 'Intervenez-vous en dehors de Nice ?',
    'formation-loi-alur/index.html': 'Où suivre sa formation loi ALUR à Nice ?',
    'formation-ia-directeur-agence-immobiliere/index.html': "Peut-on former toute l'équipe ensuite ?",
    'formation-ia-reseau-mandataires/index.html': 'Comment connaître la modalité proposée pour mon réseau ?',
}
MODE_AFFIRME = re.compile(
    r'\b(?:à distance|en (?:présentiel|distanciel|visio|individuel|groupe|format mixte)|'
    r'formation en ligne|formation collective|dans (?:votre agence|nos locaux))\b', re.I,
)


# Formulations explicites de la modalité générale dans un programme libre.
# Les mentions de visio, de groupe ou d'outils dans les exercices ne sont pas interprétées.
MODE_PROGRAMME = re.compile(
    r'(?:^|\n)\s*(?:[-*]\s+)?(?:\*\*)?'
    r'(?:Modalité\s*:\s*(?:\*\*)?|(?:La formation se déroule|Formation) en )'
    r'(présentiel|distanciel|mixte)(?=\s*(?:[.·*]|$))',
    re.I,
)


class CatalogueHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cartes = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'data-a-valider' in attrs:
            raise Invalide('catalogue : entrée de repli détectée')
        if tag == 'article' and 'carte-f' in attrs.get('class', '').split():
            ident = attrs.get('id')
            if not ident or ident in self.cartes:
                raise Invalide('catalogue : identité de carte absente ou dupliquée')
            self.cartes[ident] = (float(attrs['data-heures']), int(attrs['data-appr']))


BALISAGE_JSONLD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


def objets_jsonld(contenu):
    for bloc in BALISAGE_JSONLD.findall(contenu):
        doc = json.loads(bloc)
        yield from doc.get('@graph', [doc])


def texte(fragment):
    return ' '.join(unescape(re.sub(r'<[^>]+>', '', fragment)).split())


def verifier_libelle(contenu, emplacement, libelle):
    balises = re.findall(rf'<span data-qualiof-modalite="{emplacement}">(.*?)</span>', contenu, re.S)
    if len(balises) != 1 or unescape(balises[0]) != libelle:
        raise Invalide(f'{emplacement} : libellé visible différent de QualiOF')


def verifier_faq(contenu, objets, question, reponse_attendue=None):
    visibles = [texte(r) for q, r in re.findall(
        r'<details><summary>(.*?)</summary><p>(.*?)</p></details>', contenu, re.S,
    ) if texte(q) == question]
    structurees = [
        ' '.join(q['acceptedAnswer']['text'].split())
        for obj in objets if obj.get('@type') == 'FAQPage'
        for q in obj['mainEntity'] if ' '.join(q['name'].split()) == question
    ]
    if len(visibles) != 1 or visibles != structurees:
        raise Invalide('FAQ : réponse sur les modalités absente ou divergente du JSON-LD')
    reponse = visibles[0]
    if reponse_attendue is not None and reponse != reponse_attendue:
        raise Invalide('FAQ : réponse sur les modalités différente de QualiOF')
    if reponse_attendue is None and (not re.search(r'\bmodalités?\b', reponse, re.I) or MODE_AFFIRME.search(reponse)):
        raise Invalide('FAQ commerciale : modalité affirmée sans programme QualiOF')


def verifier_pedagogie(contenu, donnees, emplacement):
    champs = re.findall(r'<div data-qualiof-pedagogie="([^"]+)"><dt>(.*?)</dt><dd>(.*?)</dd></div>',
                        contenu, re.S)
    attends = [(f'{emplacement}:{champ}', LIBELLES[champ], valeur)
               for champ, valeur in donnees.items() if valeur]
    visibles = [
        (marqueur, unescape(libelle), unescape(texte.replace('<br>', '\n')))
        for marqueur, libelle, texte in champs
    ]
    if visibles != attends or len(champs) != contenu.count('data-qualiof-pedagogie='):
        raise Invalide(f'{emplacement} : données pédagogiques visibles différentes de QualiOF')
    if any(re.search(r'<[^>]*>', texte.replace('<br>', '')) for _, _, texte in champs):
        raise Invalide(f'{emplacement} : balise inattendue dans le texte pédagogique')


def cours_jsonld(objets):
    for objet in objets:
        if isinstance(objet, dict):
            if objet.get('@type') in ('Course', 'CourseInstance'):
                yield objet
            yield from cours_jsonld(objet.values())
        elif isinstance(objet, list):
            yield from cours_jsonld(objet)


def verifier_fiche(contenu, slug, fiche, cours):
    modalite, pedagogie = fiche['modalite'], fiche['pedagogie']
    verifier_pedagogie(contenu, pedagogie, 'fiche')
    verifier_libelle(contenu, 'fiche', modalite['libelle'])
    (format_visible,) = re.findall(r'<li><strong>Format&nbsp;:</strong>(.*?)</li>', contenu, re.S)
    if texte(format_visible) != ' '.join(modalite['libelle'].split()):
        raise Invalide(f'fiche {slug} : format visible différent de QualiOF')
    objets = list(objets_jsonld(contenu))
    (page,) = [obj for obj in objets if obj.get('@type') == 'WebPage']
    if (list(cours_jsonld(objets)) != [cours] or cours not in objets
            or page.get('mainEntity') != {'@id': cours['@id']}):
        raise Invalide(f'fiche {slug} : Course ou référence différent du catalogue QualiOF')
    if slug in FICHES_FAQ_MODALITE:
        verifier_libelle(contenu, 'faq', modalite['libelle'])
        attendu = ' '.join(f'{modalite["libelle"]}.{FICHES_FAQ_MODALITE[slug]}'.split())
        verifier_faq(contenu, objets, texte(QUESTION_MODALITE), attendu)


def verifier_lastmod(base=None, date_preparation=None, rattrapage=False, *, statistiques_seules=False):
    """Compare le worktree généré à son HEAD, ou un commit à sa base explicite."""
    maintenant = jour_paris()
    sha, lire_avant = arbre_git(base or 'HEAD', racine=RACINE)
    if base:
        tete, lire_apres = arbre_git('HEAD', racine=RACINE)
        if sha == tete or subprocess.run(
            ['git', 'merge-base', '--is-ancestor', sha, tete], cwd=RACINE, check=False,
        ).returncode:
            raise ValueError('La base doit précéder le candidat dans son historique Git')
        if git('status', '--porcelain', '--untracked-files=all', racine=RACINE):
            raise ValueError('Le contrôle d’un candidat commité exige un worktree propre')
    else:
        _, lire_apres = arbre_candidat(racine=RACINE)

    ancienne, nouvelle, modifies = comparer_sitemaps(lire_avant, lire_apres, maintenant)
    if (not base or statistiques_seules) and list(ancienne) != list(nouvelle):
        raise ValueError('La synchronisation doit conserver les URL du sitemap et leur ordre')
    if rattrapage:
        attendues = dates_rattrapage(sha, ancienne, nouvelle, modifies, maintenant, racine=RACINE)
    else:
        if modifies and base:
            date_preparation = date_du_commit(racine=RACINE)
        if modifies and not date_preparation:
            verifier_dates(nouvelle, dates_attendues(ancienne, nouvelle, modifies, maintenant, maintenant))
            raise ValueError('Date explicite requise avant publication : ' + ', '.join(modifies))
        preparation = date_valide(date_preparation, maintenant) if date_preparation else None
        attendues = dates_attendues(ancienne, nouvelle, modifies, preparation, maintenant, publication=True)
    verifier_dates(nouvelle, attendues)
    if statistiques_seules:
        attendu = lire_avant('sitemap.xml') if ancienne == attendues else serialiser(attendues)
        if lire_apres('sitemap.xml') != attendu:
            raise ValueError('sitemap : modification hors des dates attendues')
    print(f'lastmod : {len(nouvelle)} URL, {len(modifies)} mises à jour significatives vérifiées.')


def verifier_statistiques_seules(export, base):
    """Reconstruit les fichiers autorisés depuis la référence Git et les agrégats candidats."""
    sha, lire_avant = arbre_git(base or 'HEAD', racine=RACINE)
    reference = json.loads(lire_avant('data/qualiof.json'))
    valider_export(reference)
    attendu = avec_agregats(reference, projeter_agregats(export['indicateurs']))
    if json.dumps(export, sort_keys=True) != json.dumps(attendu, sort_keys=True):
        raise Invalide('statistiques seules : export modifié hors des agrégats autorisés')

    racine, lire_apres = arbre_candidat(racine=RACINE)
    autorises = {'data/qualiof.json', 'sitemap.xml'}
    compteurs = valeurs(attendu['indicateurs']['total'])
    for fichier in git('ls-tree', '-r', '-z', '--name-only', sha, racine=RACINE).decode().split('\0'):
        chemin = Path(fichier)
        if chemin.name != 'index.html' or set(chemin.parts) & {'outils', 'data', 'node_modules'}:
            continue
        reference_html = lire_avant(fichier).decode()
        page = reference_html
        for champ, valeur in compteurs.items():
            page, _ = appliquer(page, champ, valeur)
        if (lire_apres(fichier) != page.encode()
                or BALISAGE_JSONLD.findall(page) != BALISAGE_JSONLD.findall(reference_html)):
            raise Invalide(f'statistiques seules : HTML hors du périmètre autorisé ({fichier})')
        autorises.add(fichier)

    modifies = git('diff', '--name-only', '--no-renames', '-z', sha, '--', racine=racine)
    nouveaux = git('ls-files', '--others', '--exclude-standard', '-z', racine=racine)
    chemins = {f for liste in (modifies, nouveaux) for f in liste.decode().split('\0') if f}
    structure = git('diff', '--summary', '--no-renames', sha, '--', racine=racine)
    if chemins - autorises or structure:
        raise Invalide('statistiques seules : fichiers ou modes modifiés hors périmètre')
    print('Statistiques seules : export et HTML reconstruits à partir de la référence Git.')


def verifier(base=None, date_preparation=None, rattrapage=False, *, statistiques_seules=False):
    export = lire_export()
    verifier_approbations(export)
    if statistiques_seules:
        verifier_statistiques_seules(export, base)
    fiches, _ = catalogue()
    attendu = {f['id']: (f['heures'], f['ind']['apprenantsFormes']) for f in fiches}
    if len(attendu) != len(fiches):
        raise Invalide('catalogue : collision entre ancres calculées')
    html = (RACINE / 'formations/index.html').read_text(encoding='utf-8')
    pages = CatalogueHTML()
    pages.feed(html)
    if pages.cartes != attendu:
        raise Invalide('catalogue : cartes, durées ou effectifs différents du candidat')
    if not re.search(r'>Toutes<span class="ch-nb">' + str(len(fiches)) + r'</span>', html):
        raise Invalide('catalogue : compteur visible différent du candidat')
    for fiche in fiches:
        code = fiche['modalite']['code']
        if any(m.upper().replace('É', 'E') != code for m in MODE_PROGRAMME.findall(fiche['corps'])):
            raise Invalide('programme : mode annoncé dans le texte différent de la modalité QualiOF')
    modalites = {f['id']: f['modalite'] for f in fiches}
    pedagogies = {f['id']: f['pedagogie'] for f in fiches}
    blocs_cartes = dict(re.findall(r'<article class="carte-f" id="([^"]+)"[^>]*>(.*?)</article>', html, re.S))
    if blocs_cartes.keys() != modalites.keys():
        raise Invalide('catalogue : cartes de modalités manquantes')
    for ident, corps in blocs_cartes.items():
        verifier_pedagogie(corps, pedagogies[ident], 'catalogue')
        libelle = modalites[ident]['libelle']
        verifier_libelle(corps, 'catalogue', libelle)
        (modalite_visible,) = re.findall(r'<dt>Modalité</dt><dd>(.*?)</dd>', corps, re.S)
        if texte(modalite_visible) != ' '.join(libelle.split()):
            raise Invalide('catalogue : modalité visible différente de QualiOF')
    if re.search(r'<dt>Modalités</dt>', html):
        raise Invalide('catalogue : modalité commune hors des fiches QualiOF')
    (communs,) = re.findall(r'<aside class="communs"[^>]*>(.*?)</aside>', html, re.S)
    if any(texte(t) in {'Méthodes', 'Évaluation', 'Délai d’accès', 'Formateurs', *LIBELLES.values()}
           for t in re.findall(r'<dt>(.*?)</dt>', communs, re.S)):
        raise Invalide('catalogue : données pédagogiques génériques dans le bloc commun')
    objets = list(objets_jsonld(html))
    (liste,) = [x for x in objets if x.get('@type') == 'ItemList']
    cours_attendus = {fiche['id']: noeud_cours(fiche) for fiche in fiches}
    cours = list(cours_jsonld(objets))
    ids = {programme['@id'] for programme in cours}
    if (cours != list(cours_attendus.values()) or len(ids) != len(fiches)
            or any(programme not in objets for programme in cours)):
        raise Invalide('catalogue : nœuds Course différents de QualiOF')
    elements = [
        {'@type': 'ListItem', 'position': i, 'url': programme['url'], 'item': {'@id': programme['@id']}}
        for i, programme in enumerate(cours, start=1)
    ]
    if liste['numberOfItems'] != len(fiches) or liste['itemListElement'] != elements:
        raise Invalide('catalogue : ItemList ou référence Course différente de QualiOF')

    sitemap = lire_sitemap((RACINE / 'sitemap.xml').read_bytes(), jour_paris())
    urls_sitemap = [f'{SITE}{chemin}' for chemin in sitemap]
    fiches_par_ancre = {fiche['id']: fiche for fiche in fiches}
    for ident, slug in FICHES.items():
        url = f'{SITE}/formations/{slug}/'
        chemin = RACINE / 'formations' / slug / 'index.html'
        if ident not in attendu:
            if chemin.exists() or url in urls_sitemap:
                raise Invalide(f'fiche historique {slug} : retrait du catalogue à traiter explicitement')
        else:
            contenu_fiche = chemin.read_text(encoding='utf-8')
            if urls_sitemap.count(url) != 1 or f'<link rel="canonical" href="{url}">' not in contenu_fiche:
                raise Invalide(f'fiche {slug} : canonical ou sitemap incohérent')
            verifier_fiche(contenu_fiche, slug, fiches_par_ancre[ident], cours_attendus[ident])

    fiches_publics = {f'formations/{slug}/index.html' for slug in FICHES.values()}

    compteurs = {**valeurs(export['indicateurs']['total']), 'nbFormations': str(len(fiches))}
    for page in RACINE.rglob('index.html'):
        if '.git' in page.relative_to(RACINE).parts:
            continue
        contenu = page.read_text(encoding='utf-8')
        chemin = page.relative_to(RACINE).as_posix()
        if chemin not in fiches_publics and chemin != 'formations/index.html':
            objets = list(objets_jsonld(contenu))
            if list(cours_jsonld(objets)):
                raise Invalide('page sans programme QualiOF : Course ou CourseInstance non justifié')
            mentions = mentions_cours(chemin.removesuffix('index.html'), fiches)
            mentions_cours_page = [
                mention for obj in objets if obj.get('@type') == 'WebPage'
                for mention in obj.get('mentions', [])
                if mention.get('@id', '').startswith(f'{SITE}/formations/#course-')
            ]
            if mentions_cours_page != mentions:
                raise Invalide('page éditoriale : références Course non concordantes')
            if chemin in FAQS_OFFRE:
                verifier_faq(contenu, objets, FAQS_OFFRE[chemin])
        for champ, valeur in compteurs.items():
            if appliquer(contenu, champ, valeur)[0] != contenu:
                raise Invalide(f'statistiques : valeur {champ} non synchronisée')
    try:
        verifier_lastmod(base, date_preparation, rattrapage, statistiques_seules=statistiques_seules)
    except (OSError, ValueError, TypeError, ET.ParseError, subprocess.CalledProcessError) as erreur:
        raise Invalide(f'lastmod : {erreur}') from erreur
    print(f'{horodatage()} · contrôle du candidat · {len(export["programmes"])} programmes, '
          f'{len(fiches)} cartes, modalités, FAQ, fiches, sitemap et compteurs concordants.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    contexte = parser.add_mutually_exclusive_group()
    contexte.add_argument('--base', help='Base Git du candidat commité')
    contexte.add_argument('--date-preparation', help='Date de préparation du worktree en Europe/Paris')
    parser.add_argument('--autoriser-rattrapage-20261208', action='store_true',
                        help='Vérifier le rattrapage historique attesté sur sa base exacte')
    parser.add_argument('--statistiques-seules', action='store_true',
                        help='Prouver que seuls les agrégats, leur HTML et leurs dates ont changé')
    args = parser.parse_args()
    if args.autoriser_rattrapage_20261208 and not args.base:
        parser.error('Le rattrapage historique exige une base Git explicite.')
    if args.statistiques_seules and args.autoriser_rattrapage_20261208:
        parser.error('Le rattrapage historique est incompatible avec une publication statistique.')
    try:
        verifier(args.base, args.date_preparation, args.autoriser_rattrapage_20261208,
                 statistiques_seules=args.statistiques_seules)
    except Invalide as erreur:
        sys.exit(f'{horodatage()} · contrôle du candidat · {erreur}.')
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError):
        sys.exit(f'{horodatage()} · contrôle du candidat · fichier absent, illisible ou incomplet.')


if __name__ == '__main__':
    main()
