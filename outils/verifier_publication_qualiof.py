"""Contrôle la concordance des sorties CaliOF avant publication."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

from chiffres import appliquer, valeurs
from fiches_map import FICHES
from formations import catalogue
from sync_qualiof import Invalide, horodatage, lire_export


RACINE = Path(__file__).resolve().parents[1]
SITE = 'https://www.start-academia.fr'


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


def verifier():
    export = lire_export()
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
    (bloc,) = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    (liste,) = [x for x in json.loads(bloc)['@graph'] if x.get('@type') == 'ItemList']
    urls = [e['item']['url'] for e in liste['itemListElement']]
    if liste['numberOfItems'] != len(fiches) or sorted(urls) != sorted(
            f'{SITE}/formations/#{ident}' for ident in attendu):
        raise Invalide('catalogue : ItemList différent du candidat')

    sitemap = ET.parse(RACINE / 'sitemap.xml')
    urls_sitemap = [e.text for e in sitemap.findall('.//{*}loc')]
    for ident, slug in FICHES.items():
        url = f'{SITE}/formations/{slug}/'
        chemin = RACINE / 'formations' / slug / 'index.html'
        if ident not in attendu:
            if chemin.exists() or url in urls_sitemap:
                raise Invalide(f'fiche historique {slug} : retrait du catalogue à traiter explicitement')
        elif urls_sitemap.count(url) != 1 or f'<link rel="canonical" href="{url}">' not in chemin.read_text(encoding='utf-8'):
            raise Invalide(f'fiche {slug} : canonical ou sitemap incohérent')

    compteurs = {**valeurs(export['indicateurs']['total']), 'nbFormations': str(len(fiches))}
    for page in RACINE.rglob('index.html'):
        if '.git' in page.relative_to(RACINE).parts:
            continue
        contenu = page.read_text(encoding='utf-8')
        for champ, valeur in compteurs.items():
            if appliquer(contenu, champ, valeur)[0] != contenu:
                raise Invalide(f'statistiques : valeur {champ} non synchronisée')
    print(f'{horodatage()} · contrôle du candidat · {len(export["programmes"])} programmes, '
          f'{len(fiches)} cartes, fiches, sitemap et compteurs concordants.')


if __name__ == '__main__':
    try:
        verifier()
    except Invalide as erreur:
        sys.exit(f'{horodatage()} · contrôle du candidat · {erreur}.')
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError):
        sys.exit(f'{horodatage()} · contrôle du candidat · fichier absent, illisible ou incomplet.')
