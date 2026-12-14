"""Contrôle des approbations humaines avant la publication QualiOF."""
import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from sync_qualiof import CHAMPS_PEDAGOGIQUES, Invalide, PEDAGOGIE_VERSION, RACINE, RelectureRequise, SORTIE, lire_export, lire_json


REGISTRE = RACINE / 'data' / 'approbations-pedagogie-qualiof.json'
SHA256 = re.compile(r'[a-f0-9]{64}')


def empreinte(code, champ, valeur):
    octets = json.dumps([code, champ, valeur], ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    return sha256(octets.encode('utf-8')).hexdigest()


def verifier_approbations(export, chemin=REGISTRE):
    if export.get(PEDAGOGIE_VERSION) != 1:
        raise Invalide('approbations QualiOF : export enrichi requis')
    registre = lire_json(chemin, 'registre des approbations QualiOF')
    if not isinstance(registre, dict) or type(registre.get('version')) is not int or registre['version'] != 1:
        raise Invalide('approbations QualiOF : version du registre invalide')
    programmes = registre.get('programmes')
    if not isinstance(programmes, dict):
        raise Invalide('approbations QualiOF : programmes du registre invalides')
    codes = {programme['code'] for programme in export['programmes']}
    if programmes.keys() != codes:
        ajouts = ', '.join(sorted(codes - programmes.keys()))
        retraits = ', '.join(sorted(programmes.keys() - codes))
        raise RelectureRequise(f'approbations QualiOF : périmètre à approuver (ajouts : {ajouts or "aucun"}, '
                       f'retraits : {retraits or "aucun"})')
    for programme in export['programmes']:
        code = programme['code']
        champs = programmes[code]
        if not isinstance(champs, dict) or champs.keys() != set(CHAMPS_PEDAGOGIQUES):
            raise Invalide(f'approbations QualiOF : champs du registre incomplets pour {code}')
        for champ in CHAMPS_PEDAGOGIQUES:
            entree = champs[champ]
            if not isinstance(entree, dict) or entree.keys() != {'sha256', 'dateApprobation', 'exportSha256'}:
                raise Invalide(f'approbations QualiOF : approbation invalide pour {code}.{champ}')
            try:
                jour = entree['dateApprobation']
                valide = date.fromisoformat(jour).isoformat() == jour and SHA256.fullmatch(entree['exportSha256'])
            except (TypeError, ValueError):
                valide = False
            if not valide:
                raise Invalide(f'approbations QualiOF : provenance invalide pour {code}.{champ}')
            if entree['sha256'] != empreinte(code, champ, programme.get(champ)):
                raise RelectureRequise(f'approbations QualiOF : valeur non approuvée pour {code}.{champ}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', nargs='?', default=SORTIE, type=Path)
    try:
        verifier_approbations(lire_export(parser.parse_args().export))
    except Invalide as erreur:
        sys.exit(str(erreur))
