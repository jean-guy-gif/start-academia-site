"""Empreinte du contenu publié, indépendante de la mise en forme."""
from dataclasses import dataclass, field
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin, urlsplit

VIDES = set('area base br col embed hr img input link meta param source track wbr'.split())
STRUCTURE = set('h1 h2 h3 h4 h5 h6 p dl dt dd ol ul li table thead tbody tr th td blockquote figure '
                'figcaption details summary pre a form label input button select option textarea iframe'.split())
ATTRIBUTS = set('href alt action method formaction type name value min max step checked selected disabled '
                'required open start reversed colspan rowspan scope datetime placeholder'.split())
FONCTIONNELS = set('data-appr data-heures data-ia data-gain data-unite data-temps data-etape data-lien '
                   'data-niveau data-profils data-immo data-min data-max data-duree data-choix '
                   'data-demarrer data-plan data-jours data-code data-pour data-format'.split())
SCRIPTS_VISUELS = {'/logo.js', '/logo3d.js', '/allumage.js', '/fin.js', '/mur.js', '/voyage.js'}
DECORS = {'noel-neige', 'noel-voeux', 'noel-mot', 'noel-sapin', 'saison-frise', 'saison-mot', 'saison-voeux'}
ESPACES = re.compile(r'[ \t\r\n\f]+')
RETRAITS = ('script', 'style', 'head', 'template')


@dataclass
class Noeud:
    balise: str
    attributs: dict = field(default_factory=dict)
    enfants: list = field(default_factory=list)


class Document(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.racine = Noeud('document')
        self.pile = [self.racine]
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.ouvrir(tag, attrs, tag not in VIDES)

    def handle_startendtag(self, tag, attrs):
        self.ouvrir(tag, attrs, False)

    def ouvrir(self, tag, attrs, empiler):
        noeud = Noeud(tag, dict(attrs))
        self.pile[-1].enfants.append(noeud)
        if empiler:
            self.pile.append(noeud)

    def handle_endtag(self, tag):
        for i in range(len(self.pile) - 1, 0, -1):
            if self.pile[i].balise == tag:
                del self.pile[i:]
                return

    def handle_data(self, data):
        self.pile[-1].enfants.append(data)


def descendants(noeud):
    if isinstance(noeud, Noeud):
        yield noeud
        for enfant in noeud.enfants:
            yield from descendants(enfant)


def texte(noeud):
    if isinstance(noeud, str):
        return noeud
    return ''.join(map(texte, noeud.enfants))


def normaliser(valeur):
    return ESPACES.sub(' ', valeur).strip()


def contenu(noeud, chemin, dans_resultats=False):
    if isinstance(noeud, str):
        yield noeud
        return
    tag, attrs = noeud.balise, noeud.attributs
    if tag in RETRAITS or set((attrs.get('class') or '').split()) & DECORS:
        return
    if tag == 'svg':  # Le texte alternatif des images et le libellé de leur lien sont conservés.
        return
    if tag == 'span' and texte(noeud).lstrip().startswith('©'):
        return
    dans_resultats = dans_resultats or (chemin == '/' and attrs.get('id') == 'resultats')
    if attrs.get('data-qualiof') == 'apprenantsFormes' and not dans_resultats and chemin != '/resultats/':
        yield re.sub(r'\b[0-9]+(?:[ \u00a0\u202f][0-9]{3})*\b', '#apprenantsFormes', texte(noeud), count=1)
        return
    if 'data-date-generation' in attrs:
        return
    attributs = sorted((k, v) for k,v in attrs.items() if k in ATTRIBUTS or k in FONCTIONNELS)
    utile = tag in STRUCTURE or bool(attributs)
    if utile:
        yield (tag if tag in STRUCTURE else '', attributs)
    if tag in ('pre', 'textarea'):
        yield (tag + ':texte', texte(noeud).replace('\r\n','\n'))
    else:
        for enfant in noeud.enfants:
            yield from contenu(enfant, chemin, dans_resultats)
    if utile and tag not in VIDES:
        yield ('/'+(tag if tag in STRUCTURE else ''),)


def jetons(noeud, chemin):
    tampon = ''
    for fragment in contenu(noeud, chemin):
        if isinstance(fragment, str):
            tampon += fragment
        else:
            if normaliser(tampon):
                yield normaliser(tampon)
            tampon = ''
            yield fragment
    if normaliser(tampon):
        yield normaliser(tampon)


def donnees_scripts(noeuds, chemin, lire_ressource):
    for noeud in noeuds:
        if noeud.balise != 'script':
            continue
        attrs = noeud.attributs
        src, type_ = attrs.get('src'), attrs.get('type', '').lower()
        if type_ in ('application/ld+json','application/json'):
            # L'encodeur trie les clés sans trier les tableaux.
            yield (type_, attrs.get('id'), json.loads(texte(noeud)))
        elif src:
            url = urlsplit(urljoin('https://www.start-academia.fr'+chemin, src))
            if url.path in SCRIPTS_VISUELS and url.netloc == 'www.start-academia.fr':
                continue
            if url.scheme == 'https' and url.netloc == 'www.start-academia.fr':
                contenu_js = lire_ressource(url.path.removeprefix('/'))
                yield ('script', url.path, sha256(contenu_js).hexdigest())
            else:
                yield ('script-externe', src)
        elif normaliser(texte(noeud)):
            # JavaScript peut donner un sens aux sauts de ligne et aux espaces des chaînes.
            yield ('script-integre', texte(noeud).replace('\r\n','\n').strip())


def empreinte(source, chemin, lire_ressource):
    document = Document(source)
    noeuds = list(descendants(document.racine))
    titres = [normaliser(texte(n)) for n in noeuds if n.balise == 'title']
    corps = [n for n in noeuds if n.balise == 'body']
    if len(corps) != 1 or len(titres) != 1 or not titres[0]:
        raise ValueError(f'HTML incomplet : {chemin}')
    descriptions = [normaliser(n.attributs.get('content') or '') for n in noeuds
                    if n.balise == 'meta' and n.attributs.get('name','').lower() == 'description']
    document_normalise = [titres, descriptions, list(jetons(corps[0],chemin)),
                          list(donnees_scripts(noeuds,chemin,lire_ressource))]
    return sha256(json.dumps(document_normalise, ensure_ascii=False, sort_keys=True,
                             separators=(',',':'), allow_nan=False).encode()).hexdigest()
