"""Construit le balisage des programmes publics à partir de l'export QualiOF validé.

Le code est la clé de rapprochement de la synchronisation, y compris pour les
approbations pédagogiques. Son immutabilité côté QualiOF reste à confirmer.
Un recodage est détecté comme un retrait et un ajout. Avant de les autoriser,
faire confirmer l'identité du programme, préserver son ancien @id au moyen
d'une correspondance explicite vers le code antérieur, et revoir le mappage de
sa fiche et ses approbations. Ne jamais rapprocher deux programmes par le titre.
"""
from decimal import Decimal
import re

from fiches_map import FICHES


SITE = 'https://www.start-academia.fr'
PROGRAMMES_MENTIONNES = {
    'formation-ia-nice/': ('PROD-0058', 'PROD-0066', 'PROD-0042'),
    'formation-loi-alur/': ('PROD-0062',),
}


def identifiant_cours(code):
    return f'{SITE}/formations/#course-{code}'


def objectifs_propres(objectifs):
    """Retire les puces et introductions, et recolle les lignes coupées."""
    resultat = []
    for objectif in objectifs:
        texte = re.sub(r'^[●•\-–\s]+', '', str(objectif)).strip()
        if not texte or texte.endswith(':'):
            continue
        if resultat and texte[0].islower():
            resultat[-1] += ' ' + texte
            continue
        if texte not in resultat:
            resultat.append(texte)
    return resultat


def noeud_cours(fiche):
    slug = FICHES.get(fiche['id'])
    url = f'{SITE}/formations/{slug}/' if slug else f'{SITE}/formations/#{fiche["id"]}'
    objectifs = [objectif.rstrip(' ;.') for objectif in objectifs_propres(fiche['obj'])]
    description = ' ; '.join(objectifs[:3]) or fiche['titre']
    heures = Decimal(str(fiche['heures'])).normalize()
    cours = {
        '@type': 'Course',
        '@id': identifiant_cours(fiche['code']),
        'name': fiche['titre'],
        'description': f'{description}. Modalité : {fiche["modalite"]["libelle"]}.',
        'url': url,
        'provider': {'@id': f'{SITE}/#organisation'},
        'timeRequired': f'PT{heures:f}H',
    }
    # L'export v1 ne renseigne pas la langue d'enseignement.
    if objectifs:
        cours['teaches'] = objectifs
    return cours


def mentions_cours(chemin, fiches):
    codes_publics = {fiche['code'] for fiche in fiches}
    return [{'@id': identifiant_cours(code)} for code in PROGRAMMES_MENTIONNES.get(chemin, ())
            if code in codes_publics]
