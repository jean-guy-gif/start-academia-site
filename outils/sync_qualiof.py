"""Prépare un export public CaliOF v1 après validation et comparaison au dernier export valide."""
import argparse
from datetime import datetime, timezone
from html import unescape
import json
import math
import os
import pathlib
import re
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from urllib.parse import unquote

RACINE = pathlib.Path(__file__).resolve().parents[1]
SORTIE = RACINE / 'data' / 'qualiof.json'
BASE = os.environ.get('QUALIOF_API_BASE', 'https://qualiof.vercel.app').rstrip('/')
TIMEOUT = 20

PEDAGOGIE_REQUISE = ('methodesPedagogiques', 'modalitesEvaluation', 'delaiAcces')
PEDAGOGIE_FACULTATIVE = ('profilFormateur', 'supportsPedagogiques')
CHAMPS_PEDAGOGIQUES = PEDAGOGIE_REQUISE + PEDAGOGIE_FACULTATIVE
PEDAGOGIE_VERSION = 'pedagogieVersion'

CHAMPS_PROGRAMME = ('code', 'slug', 'titre', 'theme', 'dureeHeures', 'modalite', 'public',
                    'prerequis', 'objectifs', 'programme', 'misAJourLe', 'indicateurs', *CHAMPS_PEDAGOGIQUES)
TEXTES = ('titre', 'public', 'prerequis', 'programme')
COMPTEURS = ('apprenantsFormes', 'apprenantsEnCours', 'inscriptions', 'sessionsRealisees')
HEURES = ('heuresFormation', 'heuresStagiaires')
SATISFACTION = ('nbReponses', 'note5', 'tauxRecommandation')
# Modalités attestées par l'export et la fixture v1 versionnée. Aucune autre valeur déduite.
MODALITES = {'PRESENTIEL', 'DISTANCIEL', 'MIXTE'}
IDENTIFIANT = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]*')
COORDONNEES = re.compile(r'(?:\+33[\s.]?|\b0)[1-9](?:[\s.-]?\d{2}){4}\b|[\w.+-]+@[\w-]+(?:\.[\w-]+)+')

MARQUEURS_SENSIBLES = re.compile(
    r'\b(?:mot de passe|password|token|clé (?:privée|api)|contact nominatif|nom et prénom)\s*[:=]'
    r'|\bbearer\s+\S+', re.I,
)


class Invalide(Exception):
    pass


class RelectureRequise(Invalide):
    """Le périmètre pédagogique exige une décision humaine."""


def horodatage():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def lire_api(ressource, version_cache):
    chemin = f'/api/public/v1/{ressource}'
    try:
        req = urllib.request.Request(f'{BASE}{chemin}?v={version_cache}', headers={
            'Cache-Control': 'no-cache', 'Accept': 'application/json',
            'User-Agent': 'start-academia-site/sync-qualiof',
        })
    except ValueError:
        raise Invalide(f'API {ressource} : URL de la source invalide') from None
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as reponse:
            if reponse.status != 200:
                raise Invalide(f'API {ressource} : HTTP {reponse.status}')
            return json.load(reponse)
    except urllib.error.HTTPError as erreur:
        raise Invalide(f'API {ressource} : HTTP {erreur.code}') from None
    except (TimeoutError, urllib.error.URLError, OSError) as erreur:
        raison = getattr(erreur, 'reason', erreur)
        motif = 'délai dépassé' if isinstance(raison, TimeoutError) else 'injoignable'
        raise Invalide(f'API {ressource} : {motif}') from None
    except (ValueError, RecursionError):
        raise Invalide(f'API {ressource} : JSON illisible') from None


def lire_json(chemin, nom):
    try:
        return json.loads(chemin.read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError):
        raise Invalide(f'{nom} absent ou illisible') from None


def texte(valeur):
    return isinstance(valeur, str) and bool(valeur.strip())


def nombre(valeur):
    return type(valeur) is int or (type(valeur) is float and math.isfinite(valeur))


def entier_positif_ou_nul(valeur):
    return type(valeur) is int and valeur >= 0


def valider_indicateurs(ind, nom):
    if not isinstance(ind, dict):
        raise Invalide(f'{nom} : objet indicateurs manquant')
    for champ in COMPTEURS:
        if not entier_positif_ou_nul(ind.get(champ)):
            raise Invalide(f'{nom}.{champ} : entier positif ou nul attendu')
    for champ in HEURES:
        valeur = ind.get(champ)
        if not nombre(valeur) or valeur < 0:
            raise Invalide(f'{nom}.{champ} : nombre positif ou nul attendu')
    if ind['apprenantsFormes'] and not ind['sessionsRealisees']:
        raise Invalide(f'{nom} : apprenants formés sans session réalisée')
    sat = ind.get('satisfaction')
    if not isinstance(sat, dict) or not entier_positif_ou_nul(sat.get('nbReponses')):
        raise Invalide(f'{nom}.satisfaction : objet et nombre de réponses attendus')
    # L’échelle des questionnaires du référentiel versionné va de 1 à 5.
    for champ, minimum, maximum in (('note5', 1, 5), ('tauxRecommandation', 0, 100)):
        if champ not in sat:
            raise Invalide(f'{nom}.satisfaction.{champ} : champ manquant')
        valeur = sat[champ]
        if valeur is not None and (not nombre(valeur) or not minimum <= valeur <= maximum):
            raise Invalide(f'{nom}.satisfaction.{champ} : valeur hors barème')
        if valeur is not None and not sat['nbReponses']:
            raise Invalide(f'{nom}.satisfaction.{champ} : valeur sans réponse')


def valider(prog, ind):
    for nom, reponse in (('programmes', prog), ('indicateurs', ind)):
        if not isinstance(reponse, dict) or reponse.get('version') != '1':
            raise Invalide(f'{nom} : objet de version 1 attendu')
    liste = prog.get('programmes')
    if not isinstance(liste, list) or not liste:
        raise Invalide('programmes : liste non vide attendue')
    codes = set()
    for i, p in enumerate(liste, start=1):
        nom = f'programme #{i}'
        if not isinstance(p, dict):
            raise Invalide(f'{nom} : objet attendu')
        code = p.get('code')
        if not isinstance(code, str) or not IDENTIFIANT.fullmatch(code):
            raise Invalide(f'{nom}.code : identifiant technique invalide ou absent')
        if code in codes:
            raise Invalide(f'{nom}.code : identifiant dupliqué')
        codes.add(code)
        if not texte(p.get('titre')):
            raise Invalide(f'{nom}.titre : texte non vide attendu')
        duree = p.get('dureeHeures')
        if not nombre(duree) or duree <= 0:
            raise Invalide(f'{nom}.dureeHeures : nombre strictement positif attendu')
        objectifs = p.get('objectifs')
        if not isinstance(objectifs, list) or not objectifs or not all(map(texte, objectifs)):
            raise Invalide(f'{nom}.objectifs : liste non vide de textes attendue')
        for champ in ('slug', 'theme', 'public', 'prerequis', 'programme', 'misAJourLe'):
            valeur = p.get(champ)
            if valeur is not None and not isinstance(valeur, str):
                raise Invalide(f'{nom}.{champ} : texte ou null attendu')
        if p.get('slug') and not IDENTIFIANT.fullmatch(p['slug']):
            raise Invalide(f'{nom}.slug : ancre technique invalide')
        modalite = p.get('modalite')
        if (not isinstance(modalite, dict) or not isinstance(modalite.get('code'), str)
                or modalite['code'] not in MODALITES or not texte(modalite.get('libelle'))):
            raise Invalide(f'{nom}.modalite : code v1 reconnu et libellé attendus')
        valider_indicateurs(p.get('indicateurs'), nom)

    valider_agregats(ind)


def valider_agregats(ind):
    if not isinstance(ind, dict) or ind.get('version') != '1':
        raise Invalide('indicateurs : objet de version 1 attendu')
    valider_indicateurs(ind.get('total'), 'indicateurs.total')
    annees = ind.get('parAnnee')
    if not isinstance(annees, list):
        raise Invalide('indicateurs.parAnnee : liste attendue')
    vues = set()
    for i, annee in enumerate(annees, start=1):
        valider_indicateurs(annee, f'indicateurs.parAnnee #{i}')
        valeur = annee.get('annee')
        if type(valeur) is not int or valeur <= 0 or valeur in vues:
            raise Invalide('indicateurs.parAnnee : année invalide ou dupliquée')
        vues.add(valeur)


def indicateurs_publics(ind):
    return {
        **{champ: ind[champ] for champ in (*COMPTEURS, *HEURES)},
        'satisfaction': {champ: ind['satisfaction'][champ] for champ in SATISFACTION},
    }


def donnees_pedagogiques(programme, nom):
    champs = {}
    for champ in CHAMPS_PEDAGOGIQUES:
        valeur = programme.get(champ)
        if valeur is None or isinstance(valeur, str) and not valeur.strip():
            if champ in PEDAGOGIE_REQUISE:
                raise Invalide(f'{nom}.{champ} : texte pédagogique requis')
            champs[champ] = None
            continue
        if not isinstance(valeur, str):
            raise Invalide(f'{nom}.{champ} : texte ou null attendu')
        lisible = unicodedata.normalize('NFKC', unescape(unquote(valeur)))
        sans_balises = re.sub(r'<[^>]+>', '', lisible)
        if any(COORDONNEES.search(t) or MARQUEURS_SENSIBLES.search(t)
               for t in (lisible, sans_balises)):
            raise Invalide(f'{nom}.{champ} : contenu potentiellement sensible, vérification nécessaire')
        champs[champ] = valeur
    return champs


def normaliser(prog, ind):
    retraits, programmes = 0, []
    for i, p in enumerate(sorted(prog['programmes'], key=lambda p: p['code']), start=1):
        q = {c: p.get(c) for c in CHAMPS_PROGRAMME}
        q.update(donnees_pedagogiques(p, f'programme #{i}'))
        for c in TEXTES:
            if isinstance(q[c], str):
                lignes = q[c].split('\n')
                publiques = [ligne for ligne in lignes if not COORDONNEES.search(ligne)]
                retraits += len(lignes) - len(publiques)
                q[c] = '\n'.join(publiques)
        q['objectifs'] = [o for o in p['objectifs'] if not COORDONNEES.search(o)]
        retraits += len(p['objectifs']) - len(q['objectifs'])
        q['modalite'] = {champ: p['modalite'][champ] for champ in ('code', 'libelle')}
        q['indicateurs'] = indicateurs_publics(p['indicateurs'])
        programmes.append(q)
    if retraits:
        print(f'sync CaliOF : {retraits} ligne(s) ou objectif(s) écartés par le filtre de coordonnées.')
    return {
        'source': prog.get('source', 'QualiOF'),
        'version': '1',
        PEDAGOGIE_VERSION: 1,
        'methodeIndicateurs': prog.get('methodeIndicateurs') or ind.get('methode'),
        'programmes': programmes,
        'indicateurs': projeter_agregats(ind),
    }


def projeter_agregats(ind):
    return {
        'total': indicateurs_publics(ind['total']),
        'parAnnee': [{'annee': a['annee'], **indicateurs_publics(a)} for a in ind['parAnnee']],
    }


def avec_agregats(reference, agregats):
    return {**reference, 'indicateurs': {**reference['indicateurs'],
                                        'total': agregats['total'], 'parAnnee': agregats['parAnnee']}}


def verifier_coordonnees(valeur):
    if isinstance(valeur, str) and COORDONNEES.search(valeur):
        raise Invalide('export : coordonnées détectées dans un champ à publier')
    if isinstance(valeur, dict):
        for element in valeur.values():
            verifier_coordonnees(element)
    elif isinstance(valeur, list):
        for element in valeur:
            verifier_coordonnees(element)


def valider_export(export):
    if not isinstance(export, dict) or not isinstance(export.get('indicateurs'), dict):
        raise Invalide('export : objet programmes et indicateurs attendu')
    for champ in ('source', 'methodeIndicateurs'):
        if export.get(champ) is not None and not isinstance(export[champ], str):
            raise Invalide(f'export.{champ} : texte ou null attendu')
    valider(export, {**export['indicateurs'], 'version': export.get('version')})
    if PEDAGOGIE_VERSION in export:
        if type(export[PEDAGOGIE_VERSION]) is not int or export[PEDAGOGIE_VERSION] != 1:
            raise Invalide('export : version des champs pédagogiques inconnue')
        for i, programme in enumerate(export['programmes'], start=1):
            attendu = donnees_pedagogiques(programme, f'programme #{i}')
            if any(programme.get(champ) != valeur for champ, valeur in attendu.items()):
                raise Invalide(f'programme #{i} : champs pédagogiques non normalisés')
    elif any(set(p) & set(CHAMPS_PEDAGOGIQUES) for p in export['programmes']):
        raise Invalide('export : champs pédagogiques sans version de projection')
    verifier_coordonnees(export)
    if not any(p['indicateurs']['apprenantsFormes'] for p in export['programmes']):
        raise Invalide('export : aucune formation dispensée, génération publique bloquée')


def lire_export(chemin=SORTIE):
    export = lire_json(chemin, 'export CaliOF')
    valider_export(export)
    return export


def comparer(avant, apres, retraits_confirmes):
    if PEDAGOGIE_VERSION in avant and PEDAGOGIE_VERSION not in apres:
        raise Invalide('export : régression vers un export sans données pédagogiques')
    anciens = {p['code']: p for p in avant['programmes']}
    nouveaux = {p['code']: p for p in apres['programmes']}
    retraits = anciens.keys() - nouveaux.keys()
    ajouts = nouveaux.keys() - anciens.keys()
    print(f'sync CaliOF : {len(anciens)} → {len(nouveaux)} programmes, '
          f'{len(ajouts)} ajout(s), {len(retraits)} retrait(s).')
    if retraits != retraits_confirmes:
        non_confirmes = ', '.join(sorted(retraits - retraits_confirmes))
        sans_objet = ', '.join(sorted(retraits_confirmes - retraits))
        erreur = Invalide if sans_objet else RelectureRequise
        raise erreur('écart avec la liste exacte des retraits autorisés'
                       + (f' ; à confirmer : {non_confirmes}' if non_confirmes else '')
                       + (f' ; confirmations sans objet : {sans_objet}' if sans_objet else ''))
    total_avant, total_apres = avant['indicateurs']['total'], apres['indicateurs']['total']
    for champ in (*COMPTEURS, *HEURES):
        if total_avant[champ] != total_apres[champ]:
            print(f'sync CaliOF : total {champ} : {total_avant[champ]} → {total_apres[champ]}.')
    for champ in SATISFACTION:
        prec, valeur = total_avant['satisfaction'][champ], total_apres['satisfaction'][champ]
        if valeur != prec:
            print(f'sync CaliOF : total satisfaction.{champ} : {prec} → {valeur}.')
    pertes = reculs = modalites = 0
    for code in anciens.keys() & nouveaux.keys():
        prec = anciens[code]['indicateurs']['apprenantsFormes']
        valeur = nouveaux[code]['indicateurs']['apprenantsFormes']
        pertes += prec > 0 and valeur == 0
        reculs += prec > valeur
        modalites += anciens[code]['modalite']['code'] != nouveaux[code]['modalite']['code']
    if reculs:
        print(f'sync CaliOF : effectif formé en baisse pour {reculs} programme(s), '
              f'dont {pertes} ne passent plus le filtre actuel.')
    if modalites:
        print(f'sync CaliOF : changement du code de modalité pour {modalites} programme(s).')
    annees_avant = {a['annee'] for a in avant['indicateurs']['parAnnee']}
    annees_apres = {a['annee'] for a in apres['indicateurs']['parAnnee']}
    if annees_avant - annees_apres:
        print(f'sync CaliOF : {len(annees_avant - annees_apres)} année(s) ne sont plus renvoyées.')


def preparer_export(avant, prog, ind, confirme):
    valider(prog, ind)
    export = normaliser(prog, ind)
    valider_export(export)
    sources = {p['code']: p for p in prog['programmes']}
    for i, programme in enumerate(export['programmes'], start=1):
        attendu = donnees_pedagogiques(sources[programme['code']], f'programme #{i}')
        if {champ: programme.get(champ) for champ in CHAMPS_PEDAGOGIQUES} != attendu:
            raise Invalide(f'programme #{i} : discordance pédagogique entre API et export')
    comparer(avant, export, confirme)
    return export


def preparer_agregats(avant, ind):
    valider_agregats(ind)
    methode = ind.get('methode')
    reference = avant.get('methodeIndicateurs')
    if not texte(methode) or not texte(reference) or methode.split() != reference.split():
        raise Invalide('indicateurs : méthode absente, incompatible ou non vérifiable')
    export = avec_agregats(avant, projeter_agregats(ind))
    valider_export(export)
    return export


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', type=pathlib.Path, help='Réponses locales, sans appel API')
    parser.add_argument('--sortie', type=pathlib.Path, default=SORTIE, help='Fichier export candidat')
    parser.add_argument('--retraits-confirmes', default='', help='Codes exacts des retraits validés, séparés par des virgules')
    parser.add_argument('--mode-publication', type=pathlib.Path,
                        help='Autoriser les agrégats seuls après refus de relecture et consigner le périmètre')
    args = parser.parse_args()
    recus = 'inconnu'
    etape = 'référence versionnée'
    try:
        avant = lire_export()
        etape = 'lecture API'
        confirme = {c.strip() for c in args.retraits_confirmes.split(',') if c.strip()}
        if not all(IDENTIFIANT.fullmatch(c) for c in confirme):
            raise Invalide('liste des retraits : identifiants techniques séparés par des virgules attendus')
        if args.fixture:
            fixture = lire_json(args.fixture, 'fixture')
            if not isinstance(fixture, dict):
                raise Invalide('fixture : objet attendu')
            prog, ind = fixture.get('programmes'), fixture.get('indicateurs')
        else:
            version_cache = int(time.time())
            prog = lire_api('programmes', version_cache)
        if isinstance(prog, dict) and isinstance(prog.get('programmes'), list):
            recus = len(prog['programmes'])
        if not args.fixture:
            ind = lire_api('indicateurs', version_cache)
        etape = 'validation et comparaison'
        mode = 'complete'
        motif = ''
        if args.mode_publication:
            from approbations_qualiof import verifier_approbations
        try:
            export = preparer_export(avant, prog, ind, confirme)
            if args.mode_publication:
                verifier_approbations(export)
        except RelectureRequise as erreur:
            if not args.mode_publication:
                raise
            motif = str(erreur)
            print(f'Catalogue en attente d’approbation : {motif}.')
            etape = 'validation des agrégats indépendants'
            verifier_approbations(avant)
            export = preparer_agregats(avant, ind)
            mode = 'statistiques'
        etape = 'écriture du candidat'
        contenu = json.dumps(export, ensure_ascii=False, indent=2, sort_keys=True) + '\n'
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=args.sortie.parent,
                                         delete=False) as fichier:
            tmp = pathlib.Path(fichier.name)
            try:
                fichier.write(contenu)
                fichier.close()
                tmp.replace(args.sortie)
            finally:
                tmp.unlink(missing_ok=True)
        if args.mode_publication:
            args.mode_publication.write_text(f'{mode}\n{motif}\n', encoding='utf-8')
    except (Invalide, OSError, RecursionError) as erreur:
        detail = str(erreur) if isinstance(erreur, Invalide) else 'traitement local impossible'
        message = (f'{horodatage()} · sync CaliOF · {etape} · programmes reçus : {recus} · {detail}. '
                   'Aucune publication par cette tentative. Vérifier la source ou la référence, puis relancer.')
        print(message, file=sys.stderr)
        if args.mode_publication and (resume := os.environ.get('GITHUB_STEP_SUMMARY')):
            with open(resume, 'a', encoding='utf-8') as fichier:
                fichier.write(message + '\n\n')
        return 1
    print(f'{horodatage()} · sync CaliOF · export validé · programmes reçus : {recus}.')
    return 0


if __name__ == '__main__':
    # Le vérificateur des approbations doit partager les mêmes classes d’erreur.
    sys.modules['sync_qualiof'] = sys.modules[__name__]
    sys.exit(main())
