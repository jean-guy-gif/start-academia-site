"""Rend les modalités QualiOF dans les pages et les CourseInstance."""
from html import escape

from sync_qualiof import Invalide

# Schema.org courseMode (Text) donne ces trois libellés en exemple.
MODES_SCHEMA = {'PRESENTIEL': 'onsite', 'DISTANCIEL': 'online', 'MIXTE': 'blended'}


def libelle_modalite(modalite, emplacement):
    return f'<span data-qualiof-modalite="{emplacement}">{escape(modalite["libelle"])}</span>'


def instances_cours(modalite, charge=None):
    try:
        mode = MODES_SCHEMA[modalite['code']]
    except (KeyError, TypeError):
        raise Invalide('modalité QualiOF absente ou sans correspondance Schema.org') from None
    instance = {'@type': 'CourseInstance', 'courseMode': mode}
    if charge is not None:
        instance['courseWorkload'] = charge
    return [instance]
