"""Rendu textuel commun aux cartes et aux fiches des programmes QualiOF."""
from html import escape

from sync_qualiof import CHAMPS_PEDAGOGIQUES


LIBELLES = {
    'methodesPedagogiques': 'Méthodes pédagogiques',
    'modalitesEvaluation': 'Modalités d’évaluation',
    'delaiAcces': 'Délai d’accès',
    'profilFormateur': 'Profil du formateur',
    'supportsPedagogiques': 'Supports pédagogiques',
}


def blocs_pedagogiques(programme, emplacement):
    lignes = []
    for champ in CHAMPS_PEDAGOGIQUES:
        if valeur := programme.get(champ):
            texte = escape(valeur).replace('\n', '<br>')
            lignes.append(f'<div data-qualiof-pedagogie="{emplacement}:{champ}">'
                          f'<dt>{LIBELLES[champ]}</dt><dd>{texte}</dd></div>')
    return ''.join(lignes)
