"""Rapproche IndexNow avec la version servie sur le domaine canonique."""
import argparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
from secrets import token_hex
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser
from zipfile import ZipFile

from contenu_significatif import Document, descendants
from sitemap_lastmod import SITE, arbre_git, chemin_html, empreinte, est_canonique, jour_paris, lire_sitemap

RACINE = Path(__file__).resolve().parents[1]
HOTE = urlsplit(SITE).netloc
CLE = '62f2ab297f13a71e6dc94e5b6e794bb9'
MARQUEUR = '/__indexnow-version.txt'
ENDPOINT = 'https://api.indexnow.org/indexnow'
DEPOT = 'jean-guy-gif/start-academia-site'
WORKFLOW = '.github/workflows/indexnow.yml'
SHA = re.compile(r'[0-9a-f]{40}')
CHEMIN = re.compile(r'/(?:[A-Za-z0-9_-]+/)*')
DELAI = 300
TENTATIVES = 3
RENOUVELLEMENT = 86400
DELAI_CONTROLE = 21600
TAILLE = 256 * 1024
CONFIG_WEB = ('headers', 'routes', 'redirects', 'rewrites', 'cleanUrls', 'trailingSlash')
TRANSITIONS = {'retrait', 'redirection', 'noindex'}
REMPLACEMENTS = {301, 308}
DEFINITIFS = {400, 403, 422}
REPRISE = {'a_envoyer', 'differe', 'incertain', 'intention'}


class Diagnostic(ValueError):
    """Information nécessaire absente ou incohérente."""


def git(*args):
    return subprocess.check_output(['git', *args], cwd=RACINE).decode().strip()


def ancetre(avant, apres):
    return subprocess.run(['git', 'merge-base', '--is-ancestor', avant, apres],
                          cwd=RACINE, check=False).returncode == 0


class SansRedirection(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def requete(url, *, donnees=None):
    entetes = {'Cache-Control': 'no-cache', 'User-Agent': 'StartAcademia-IndexNow/1'}
    if donnees is not None:
        entetes['Content-Type'] = 'application/json; charset=utf-8'
    try:
        reponse = build_opener(SansRedirection()).open(Request(url, data=donnees, headers=entetes), timeout=12)
    except HTTPError as erreur:
        reponse = erreur
    with reponse:
        entetes = {k.lower(): ', '.join(reponse.headers.get_all(k)) for k in reponse.headers}
        corps = reponse.read(8 * 1024 * 1024 + 1) if donnees is None else b''
        if len(corps) > 8 * 1024 * 1024:
            raise Diagnostic('Réponse HTTP trop volumineuse')
        return reponse.code, entetes, corps


def lire_public(chemin):
    return requete(f'{SITE}{chemin}?verification={time.time_ns()}')


def lire_marqueur(verification):
    return requete(f'{SITE}{MARQUEUR}?verification={verification}')


def sha_public(lire=lire_marqueur):
    verification = token_hex(16)
    code, entetes, corps = lire(verification)
    directives = {x.strip().lower() for x in entetes.get('cache-control', '').split(',')}
    robots = {x.strip().lower() for x in entetes.get('x-robots-tag', '').split(',')}
    cache = {x.strip().upper() for x in entetes.get('x-vercel-cache', '').split(',')}
    if (code != 200 or 'no-store' not in directives or not {'noindex', 'nofollow'} <= robots
            or entetes.get('age', '0') != '0'
            or cache & {'HIT', 'STALE', 'PRERENDER', 'REVALIDATED'}):
        raise Diagnostic('Marqueur public indisponible, indexable ou mis en cache')
    if entetes.get('x-indexnow-verification') != verification:
        raise Diagnostic('Défi de fraîcheur du marqueur public absent ou différent')
    if entetes.get('content-type', '').partition(';')[0].strip().lower() != 'text/plain':
        raise Diagnostic('Type HTTP du marqueur public invalide')
    valeur = corps.decode('ascii', errors='replace')
    if not SHA.fullmatch(valeur):
        raise Diagnostic('Format du marqueur public invalide')
    return valeur


def valider_version(sha, base):
    if not SHA.fullmatch(sha) or not SHA.fullmatch(base):
        raise Diagnostic('SHA public ou de reprise invalide')
    main = git('rev-parse', '--verify', 'refs/remotes/origin/main^{commit}')
    if git('cat-file', '-t', sha) != 'commit' or not ancetre(sha, main):
        raise Diagnostic('La version publique ne fait pas partie de main')
    if not ancetre(base, sha):
        raise Diagnostic('Recul ou divergence de la version publique')


def bloquant(directive):
    return bool(re.search(r'\b(?:noindex|none)\b', directive, re.I))


def canonique_html(source, chemin):
    canoniques = [n.attributs.get('href') for n in descendants(Document(source).racine)
                  if n.balise == 'link' and 'canonical' in (n.attributs.get('rel') or '').lower().split()]
    return canoniques == [SITE + chemin]


def projection(avant, apres, aujourd_hui):
    anciennes = lire_sitemap(avant('sitemap.xml'), aujourd_hui)
    nouvelles = lire_sitemap(apres('sitemap.xml'), aujourd_hui)
    config_avant, config_apres = [json.loads(lire('vercel.json')) for lire in (avant, apres)]
    config = (any(config_avant.get(k) != config_apres.get(k) for k in CONFIG_WEB)
              or avant('robots.txt') != apres('robots.txt'))
    projections = {}
    for chemin in dict.fromkeys((*anciennes, *nouvelles)):
        if chemin not in nouvelles:
            projections[chemin] = 'sortie_sitemap'
            continue
        fichier = chemin_html(chemin)
        source = apres(fichier).decode()
        if chemin not in anciennes:
            projections[chemin] = 'creation'
        elif not est_canonique(source, chemin):
            projections[chemin] = 'controle'
        elif empreinte(avant(fichier).decode(), chemin, avant) != empreinte(source, chemin, apres):
            projections[chemin] = 'modification'
        elif config:
            projections[chemin] = 'controle'
    return projections, anciennes, nouvelles


def etat_url(chemin, raison, connue, dans_sitemap, arbre, robots, lire):
    code, entetes, corps = lire(chemin)
    if not robots.can_fetch('bingbot', SITE + chemin) or not robots.can_fetch('*', SITE + chemin):
        return None, 'exploration bloquée par robots.txt'
    transition = connue and raison in TRANSITIONS | {'controle', 'sortie_sitemap'}
    if code in {404, 410}:
        return ('retrait', str(code)) if transition else (None, 'disparition non justifiée')
    if code in REMPLACEMENTS:
        destination = urlsplit(urljoin(SITE + chemin, entetes.get('location', '')))
        if transition and entetes.get('location') and destination.scheme in {'http', 'https'} and destination.netloc:
            preuve = sha256(destination._replace(fragment='').geturl().encode()).hexdigest()
            return 'redirection', f'{code} {preuve}'
        return None, 'redirection non justifiée'
    if code != 200:
        return None, f'HTTP {code}'
    source = corps.decode()
    fichier = chemin_html(chemin)
    if not dans_sitemap and raison == 'sortie_sitemap' and not bloquant(entetes.get('x-robots-tag', '')):
        if est_canonique(source, chemin):
            return None, 'sortie du sitemap sans retrait public'
    try:
        attendu = arbre(fichier)
    except (ValueError, KeyError, FileNotFoundError):
        return None, 'HTML public absent du commit'
    if corps != attendu:
        raise Diagnostic(f'HTML public différent du commit : {chemin}')
    if bloquant(entetes.get('x-robots-tag', '')) or (
            canonique_html(source, chemin) and not est_canonique(source, chemin)):
        return ('noindex', '200 noindex') if transition else (None, 'exclusion non justifiée')
    if not dans_sitemap or not est_canonique(source, chemin):
        return None, 'URL hors sitemap ou canonical divergente'
    if raison in {'creation', 'modification'}:
        return raison, empreinte(source, chemin, arbre)
    return 'stable', empreinte(source, chemin, arbre)


def verifier_robots(arbre, lire):
    code, _, corps = lire('/robots.txt')
    if code != 200 or corps != arbre('robots.txt'):
        raise Diagnostic('robots.txt public différent du commit')
    robots = RobotFileParser()
    robots.parse(corps.decode().splitlines())
    return robots


def verifier_sitemap_public(arbre, lire):
    code, _, corps = lire('/sitemap.xml')
    if code != 200 or corps != arbre('sitemap.xml'):
        raise Diagnostic('Sitemap public différent du commit')


def maintenant_utc(seconde):
    return datetime.fromtimestamp(seconde, timezone.utc).isoformat()


def delai_retry(valeur, maintenant):
    if not valeur:
        return 0
    if valeur.isdigit():
        return int(valeur)
    try:
        return max(0, int(parsedate_to_datetime(valeur).timestamp() - maintenant))
    except (ValueError, TypeError, OverflowError):
        return 0


def resultat(code, entetes, maintenant, tentative):
    if code == 200:
        return 'accepte', 0
    if code == 202:
        return 'recu_cle_en_attente', 0
    if code in DEFINITIFS or (code is not None and code != 429 and not 500 <= code <= 599):
        return 'refuse', 0
    attente = DELAI * 2 ** (tentative - 1)
    if code == 429:
        attente = max(attente, delai_retry(entetes.get('retry-after'), maintenant))
    if tentative >= TENTATIVES:
        return ('incertain_epuise' if code is None else 'epuise'), attente
    return ('incertain' if code is None else 'differe'), attente


def encode(objet):
    return json.dumps(objet, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def ecrire(fichier, etat):
    corps = encode(etat)
    donnees = encode({'empreinte': sha256(corps).hexdigest(), 'etat': etat})
    if len(donnees) > TAILLE:
        raise Diagnostic('Journal trop volumineux')
    temporaire = fichier.with_suffix('.tmp')
    temporaire.write_bytes(donnees)
    temporaire.replace(fichier)


def decoder(donnees, mode, run_id):
    enveloppe = json.loads(donnees)
    etat = enveloppe['etat']
    if (enveloppe['empreinte'] != sha256(encode(etat)).hexdigest()
            or etat['version'] != 2 or etat['mode'] != mode or etat['run'] != run_id
            or etat['depot'] != DEPOT or not SHA.fullmatch(etat['sha'])
            or not SHA.fullmatch(etat['base_initiale'])
            or not isinstance(etat['reprendre_apres'], int)):
        raise Diagnostic('Journal incohérent, corrompu ou d’origine inattendue')
    for chemin, item in etat['urls'].items():
        if (not CHEMIN.fullmatch(chemin) or not isinstance(item['trace'], list)
                or item['statut'] not in REPRISE | {'accepte', 'recu_cle_en_attente', 'refuse',
                                                   'epuise', 'incertain_epuise', 'simule', 'indisponible', 'obsolete'}
                or not SHA.fullmatch(item['sha']) or not 0 <= item['tentatives'] <= TENTATIVES
                or not isinstance(item['reprendre_apres'], int)):
            raise Diagnostic('Entrée de journal invalide')
    if etat['intentions'] != [chemin for chemin in etat['intentions']
                              if chemin in etat['urls'] and etat['urls'][chemin]['statut'] == 'intention']:
        raise Diagnostic('Intention de journal invalide')
    return etat


def api(chemin, *, brut=False):
    proces = subprocess.run(['gh', 'api', chemin], capture_output=True, check=False, timeout=25)
    if proces.returncode:
        raise Diagnostic('Lecture de l’API GitHub ou de l’archive impossible')
    return proces.stdout if brut else json.loads(proces.stdout)


def nom_artefact(mode, type_):
    return f'indexnow-{mode}-{type_}'


def charger(mode, *, lire_api=api):
    prefixe = f'repos/{DEPOT}'
    candidats = []
    for type_ in ('journal', 'intention'):
        nom = nom_artefact(mode, type_)
        items = lire_api(f'{prefixe}/actions/artifacts?name={nom}&per_page=1')
        if items['total_count'] and not items['artifacts']:
            raise Diagnostic('Liste des artefacts incomplète')
        for artefact in items['artifacts']:
            if artefact['name'] != nom:
                raise Diagnostic('Nom d’artefact inattendu')
            candidats.append(artefact)
    if not candidats:
        return None
    artefact = max(candidats, key=lambda a: (a['created_at'], a['id']))
    return charger_artefact(artefact, mode, lire_api=lire_api)


def charger_artefact(artefact, mode, *, lire_api=api):
    prefixe = f'repos/{DEPOT}'
    if artefact['name'] not in {nom_artefact(mode, type_) for type_ in ('journal', 'intention')}:
        raise Diagnostic('Nom d’artefact inattendu')
    if artefact['expired']:
        raise Diagnostic('Le journal IndexNow a expiré')
    provenance = artefact['workflow_run']
    execution = lire_api(f'{prefixe}/actions/runs/{provenance["id"]}')
    if (execution['path'] != WORKFLOW or execution['head_branch'] != 'main'
            or execution['repository']['full_name'] != DEPOT
            or execution['head_repository']['full_name'] != DEPOT
            or execution['event'] not in {'push', 'schedule', 'workflow_dispatch'}
            or execution['head_sha'] != provenance['head_sha']):
        raise Diagnostic('Le journal ne provient pas du workflow autorisé sur main')
    if artefact['size_in_bytes'] > TAILLE:
        raise Diagnostic('Archive IndexNow trop volumineuse')
    zip_octets = lire_api(f'{prefixe}/actions/artifacts/{artefact["id"]}/zip', brut=True)
    if artefact['digest'] != 'sha256:' + sha256(zip_octets).hexdigest():
        raise Diagnostic('Empreinte de l’archive IndexNow invalide')
    with ZipFile(BytesIO(zip_octets)) as archive:
        if archive.namelist() != ['etat.json'] or archive.getinfo('etat.json').file_size > TAILLE:
            raise Diagnostic('Structure de l’archive IndexNow invalide')
        return decoder(archive.read('etat.json'), mode, str(execution['id']))


def nouveau_journal(mode, sha, maintenant):
    return {'version': 2, 'mode': mode, 'depot': DEPOT, 'run': '', 'sha': sha, 'base_initiale': sha,
            'initialise': maintenant, 'sauvegarde': 0, 'reprendre_apres': 0, 'intentions': [], 'urls': {}}


def tracer(item, statut, maintenant, code=None):
    item['statut'] = statut
    item['trace'] = (item['trace'] + [{'date': maintenant_utc(maintenant),
                                     'statut': statut, 'http': code, 'sha': item['sha']}])[-8:]


def reprendre_intentions(etat, maintenant):
    for chemin in etat['intentions']:
        item = etat['urls'][chemin]
        statut, attente = resultat(None, {}, maintenant, item['tentatives'])
        item['reprendre_apres'] = max(item['reprendre_apres'], maintenant + attente)
        tracer(item, statut, maintenant)
    etat['intentions'] = []


def item_url(sha, raison, empreinte_url, precedent, maintenant):
    item = {'sha': sha, 'motif': raison, 'empreinte': empreinte_url, 'tentatives': 0,
            'reprendre_apres': max(maintenant, precedent.get('reprendre_apres', 0)),
            'trace': precedent.get('trace', [])}
    tracer(item, 'a_envoyer', maintenant)
    return item


def preparer_etat(etat, sha, maintenant, *, arbres=arbre_git, lire=lire_public):
    reprendre_intentions(etat, maintenant)
    eligibles = [u for u, item in etat['urls'].items()
                 if item['statut'] in REPRISE | {'indisponible'} and item['reprendre_apres'] <= maintenant]
    if sha == etat['sha'] and not eligibles:
        return []
    apres = arbres(sha)[1]
    if sha != etat['sha']:
        avant = arbres(etat['sha'])[1]
        projets, anciennes, nouvelles = projection(avant, apres, jour_paris())
    else:
        projets, anciennes, nouvelles = {}, {}, {}
    if not projets and not eligibles:
        etat['sha'] = sha
        return []
    if not nouvelles:
        nouvelles = lire_sitemap(apres('sitemap.xml'), jour_paris())
    verifier_sitemap_public(apres, lire)
    robots = verifier_robots(apres, lire)
    for chemin in dict.fromkeys((*projets, *eligibles)):
        precedent = etat['urls'].get(chemin, {})
        motif = projets.get(chemin, precedent.get('motif'))
        connu = chemin in anciennes or precedent.get('connue', False)
        try:
            raison, preuve = etat_url(chemin, motif, connu, chemin in nouvelles, apres, robots, lire)
        except (URLError, TimeoutError, OSError, UnicodeError) as erreur:
            raison, preuve = None, f'Contrôle public impossible ({type(erreur).__name__})'
        if raison == 'stable' and precedent.get('statut') in REPRISE | {'indisponible'}:
            if precedent['motif'] in TRANSITIONS | {'controle', 'sortie_sitemap'}:
                precedent.pop('anomalie', None)
                tracer(precedent, 'obsolete', maintenant)
            elif precedent['empreinte'] != preuve:
                etat['urls'][chemin] = item_url(sha, 'modification', preuve, precedent, maintenant)
            elif precedent['statut'] == 'indisponible':
                precedent.pop('anomalie', None)
                precedent['statut'] = precedent.pop('avant_anomalie', 'a_envoyer')
            continue
        if raison == 'stable':
            continue
        if raison is None:
            item = precedent if precedent.get('motif') == motif or motif == 'controle' else {}
            if not item:
                item = item_url(sha, motif, '', precedent, maintenant)
            if item['statut'] != 'indisponible':
                item['avant_anomalie'] = item['statut']
            item.update(connue=connu, anomalie=preuve,
                        reprendre_apres=max(maintenant + DELAI_CONTROLE, item['reprendre_apres']))
            tracer(item, 'indisponible', maintenant)
            etat['urls'][chemin] = item
            continue
        if precedent.get('empreinte') != preuve or precedent.get('motif') != raison:
            item = item_url(sha, raison, preuve, precedent, maintenant)
        else:
            item = precedent
            if item['statut'] == 'indisponible':
                item['statut'] = item.pop('avant_anomalie', 'a_envoyer')
        item.pop('anomalie', None)
        item['connue'] = connu
        etat['urls'][chemin] = item
    etat['sha'] = sha
    return sorted(chemin for chemin, item in etat['urls'].items()
                  if item['statut'] in REPRISE
                  and max(item['reprendre_apres'], etat['reprendre_apres']) <= maintenant)


def preparer_intention(etat, urls, maintenant):
    etat['intentions'] = urls
    for chemin in urls:
        item = etat['urls'][chemin]
        item['tentatives'] += 1
        item['reprendre_apres'] = maintenant + DELAI
        tracer(item, 'intention', maintenant)


def transmettre(etat, *, lire_sha=sha_public, envoyer=requete, horloge=time.time):
    if lire_sha() != etat['sha']:
        raise Diagnostic('Le déploiement public a changé avant le POST')
    urls = etat['intentions']
    if not urls:
        raise Diagnostic('Aucune intention d’envoi enregistrée')
    charge = {'host': HOTE, 'key': CLE, 'keyLocation': f'{SITE}/{CLE}.txt',
              'urlList': [SITE + chemin for chemin in urls]}
    try:
        code, entetes, _ = envoyer(ENDPOINT, donnees=encode(charge))
    except (URLError, TimeoutError, OSError):
        code, entetes = None, {}
    maintenant = int(horloge())
    for chemin in urls:
        item = etat['urls'][chemin]
        statut, attente = resultat(code, entetes, maintenant, item['tentatives'])
        item['reprendre_apres'] = maintenant + max(DELAI, attente)
        tracer(item, statut, maintenant, code)
        if code == 429:
            etat['reprendre_apres'] = max(etat['reprendre_apres'], item['reprendre_apres'])
    etat['intentions'] = []


def resume(etat, maintenant):
    lignes = [f'## IndexNow · {etat["mode"]}', '', f'- Version publique `{etat["sha"]}`',
              f'- Référence initiale de reprise `{etat["base_initiale"]}`',
              f'- Contrôle {maintenant_utc(maintenant)}']
    for chemin, item in sorted(etat['urls'].items()):
        trace = item['trace'][-1] if item['trace'] else {}
        code = f' (HTTP {trace["http"]})' if trace.get('http') else ''
        anomalie = f' · {item["anomalie"]}' if item.get('anomalie') else ''
        lignes.append(f'- `{chemin}` · {item["motif"]} · {item["statut"]}{code}'
                      f' · {item["tentatives"]} tentative(s) · `{item["sha"][:12]}`{anomalie}')
    texte = '\n'.join(lignes) + '\n'
    print(texte)
    if fichier := os.environ.get('GITHUB_STEP_SUMMARY'):
        with Path(fichier).open('a') as sortie:
            sortie.write(texte)


def sorties(**valeurs):
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as fichier:
        for cle, valeur in valeurs.items():
            fichier.write(f'{cle}={str(valeur).lower()}\n')


def en_anomalie(etat):
    anomalies = {'refuse', 'epuise', 'incertain_epuise', 'indisponible', 'differe', 'incertain'}
    return any(x['statut'] in anomalies for x in etat['urls'].values())


def initialiser_journal(mode, reference, sha, maintenant):
    if not SHA.fullmatch(reference):
        raise Diagnostic('Journal absent ou expiré sans métadonnées. Aucune initialisation automatique')
    if mode == 'simulation':
        if reference != sha:
            raise Diagnostic('Le SHA initial de simulation doit correspondre au SHA public')
    else:
        simulation = charger('simulation')
        if simulation is None:
            raise Diagnostic('Journal de simulation absent ou expiré. Activation bloquée')
        if reference != simulation['base_initiale']:
            raise Diagnostic('La référence doit correspondre à la base initiale de la simulation vérifiée')
        valider_version(simulation['sha'], reference)
        valider_version(sha, simulation['sha'])
    valider_version(sha, reference)
    verifier_sitemap_public(arbre_git(sha)[1], lire_public)
    # Le journal de simulation atteste la base. Ses résultats ne valent pas
    # accusé de réception et ne sont jamais copiés dans la file de production.
    return nouveau_journal(mode, reference, maintenant)


def preparer(args, run_id, maintenant):
    sha = sha_public()
    etat = charger(args.mode)
    if etat is None:
        etat = initialiser_journal(args.mode, args.initialiser, sha, maintenant)
    elif args.initialiser:
        raise Diagnostic('Un journal existe déjà. Utiliser le rapprochement ordinaire')
    valider_version(sha, etat['sha'])
    if etat['base_initiale'] != etat['sha'] and not ancetre(etat['base_initiale'], etat['sha']):
        raise Diagnostic('La référence initiale du journal n’est pas un ancêtre du SHA traité')
    initial = encode(etat)
    urls = preparer_etat(etat, sha, maintenant)
    if args.mode == 'simulation':
        for chemin in urls:
            tracer(etat['urls'][chemin], 'simule', maintenant)
    changement = initial != encode(etat)
    etat['run'] = run_id
    sauvegarder = changement or maintenant - etat['sauvegarde'] >= RENOUVELLEMENT
    if args.mode == 'production' and urls:
        preparer_intention(etat, urls, maintenant)
        etat['sauvegarde'] = maintenant
        ecrire(args.journal, etat)
        sorties(intention=True, journal=False, anomalie=False)
    else:
        if sauvegarder:
            etat['sauvegarde'] = maintenant
            ecrire(args.journal, etat)
        sorties(intention=False, journal=sauvegarder, anomalie=en_anomalie(etat))
    resume(etat, maintenant)


def main():
    if len(sys.argv) == 3 and all(SHA.fullmatch(x) for x in sys.argv[1:]):
        print('IndexNow historique : notification confiée au workflow de rapprochement.')
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('preparer', 'envoyer', 'verifier-resultat'))
    parser.add_argument('--mode', required=True, choices=('simulation', 'production'))
    parser.add_argument('--journal', required=True, type=Path)
    parser.add_argument('--initialiser', default='')
    parser.add_argument('--artefact-intention', default='')
    args = parser.parse_args()
    try:
        if (os.environ.get('GITHUB_REPOSITORY') != DEPOT
                or os.environ.get('GITHUB_REF') != 'refs/heads/main'
                or os.environ.get('GITHUB_WORKFLOW_REF') != f'{DEPOT}/{WORKFLOW}@refs/heads/main'):
            raise Diagnostic('Contexte GitHub non autorisé')
        run_id = os.environ['GITHUB_RUN_ID']
        maintenant = int(time.time())
        if args.action == 'preparer':
            if args.initialiser and os.environ.get('GITHUB_EVENT_NAME') != 'workflow_dispatch':
                raise Diagnostic('L’initialisation exige un déclenchement manuel')
            preparer(args, run_id, maintenant)
        else:
            etat = decoder(args.journal.read_bytes(), args.mode, run_id)
            if args.action == 'envoyer':
                if args.mode != 'production' or not args.artefact_intention.isdigit():
                    raise Diagnostic('Envoi interdit sans sauvegarde préalable de l’intention')
                artefact = api(f'repos/{DEPOT}/actions/artifacts/{args.artefact_intention}')
                if (artefact['name'] != nom_artefact('production', 'intention')
                        or charger_artefact(artefact, args.mode) != etat):
                    raise Diagnostic('Intention distante différente du lot à envoyer')
                transmettre(etat)
                etat['sauvegarde'] = maintenant
                ecrire(args.journal, etat)
                sorties(journal=True)
                resume(etat, maintenant)
            elif en_anomalie(etat):
                raise Diagnostic('Anomalie IndexNow conservée dans le journal')
    except (Diagnostic, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as erreur:
        print(f'::error title=IndexNow::{erreur}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
