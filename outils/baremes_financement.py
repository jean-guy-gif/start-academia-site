"""Lecture et sélection des barèmes des financeurs, séparées de QualiOF."""

from datetime import date, datetime
import json
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo


REGISTRE = Path(__file__).resolve().parents[1] / 'data' / 'baremes-financement.json'
CAMPAGNE_PARIS = ZoneInfo('Europe/Paris')
PUBLIC_AGEFICE = 'independants-rattaches-agefice'


def sans_doublon(paires):
    objet = {}
    for cle, valeur in paires:
        if cle in objet:
            raise ValueError(f'Clé JSON dupliquée : {cle}')
        objet[cle] = valeur
    return objet


def date_iso(valeur):
    resultat = date.fromisoformat(valeur)
    if resultat.isoformat() != valeur:
        raise ValueError(f'Date ISO attendue : {valeur}')
    return resultat


def lire_registre(chemin=REGISTRE):
    registre = json.loads(chemin.read_text(encoding='utf-8'), object_pairs_hook=sans_doublon)
    if type(registre['version']) is not int or registre['version'] != 1 or registre['unite_montants'] != 'centime_eur':
        raise ValueError('Format du registre des financeurs inconnu')
    sources = registre['sources']
    for source in sources.values():
        url = urlsplit(source['url'])
        if url.scheme != 'https' or not url.hostname or url.username is not None:
            raise ValueError('Une source de financement doit avoir une URL HTTPS sans identifiants')
    if not set(registre['sources_generales']) <= sources.keys():
        raise ValueError('Source générale de financement inconnue')
    for bareme in registre['baremes']:
        if not bareme['sources'] or not set(bareme['sources']) <= sources.keys():
            raise ValueError('Source de barème manquante ou inconnue')
    return registre


def date_du_site():
    return datetime.now(CAMPAGNE_PARIS).date()


def periode_documentee(bareme):
    verification = bareme['verification']
    periode = bareme['periode']
    if (verification['statut'] != 'valide' or not verification['verifie_le']
            or not periode['du'] or not periode['au']):
        return None
    debut, fin = date_iso(periode['du']), date_iso(periode['au'])
    if debut.year == fin.year == bareme['annee'] and debut <= fin:
        return debut, fin
    return None


def bareme_documente(baremes, *, financeur, public, jour):
    """Renvoie un barème vérifié et daté pour un seul public."""
    choix = []
    for bareme in baremes:
        if (bareme['financeur'], bareme['public']['id'], bareme['annee']) != (financeur, public, jour.year):
            continue
        periode = periode_documentee(bareme)
        if periode and periode[0] <= jour <= periode[1]:
            choix.append(bareme)
    return choix[0] if len(choix) == 1 else None


def selection_automatique(baremes, *, financeur, public, jour, rattachement_confirme):
    if rattachement_confirme is not True:
        return None
    bareme = bareme_documente(baremes, financeur=financeur, public=public, jour=jour)
    if bareme and bareme['utilisation'] == 'estimation_conditionnelle':
        return bareme
    return None


def palier(paliers, valeur, axe):
    """Minima et maxima inclusifs. Un chevauchement rend le calcul ambigu."""
    if type(valeur) is not int or valeur < 0:
        return None
    choix = [ligne for ligne in paliers if ligne[f'{axe}_min'] <= valeur
             and (ligne[f'{axe}_max'] is None or valeur <= ligne[f'{axe}_max'])]
    return choix[0] if len(choix) == 1 else None


def plafond_agefice_general(baremes, *, public, jour, rattachement_confirme, cfp_attestee):
    """Plafond annuel théorique en centimes, hors exceptions et hors devis."""
    bareme = selection_automatique(
        baremes, financeur='AGEFICE', public=public, jour=jour, rattachement_confirme=rattachement_confirme,
    )
    if bareme is None or bareme['id'] != 'agefice-dispositif-general':
        return None
    ligne = palier(bareme['regles']['plafonds_annuels_par_cfp'], cfp_attestee, 'cfp')
    return ligne['plafond'] if ligne else None


def projection_simulateur(baremes):
    """Projette les périodes et paliers du seul dispositif général AGEFICE."""
    bornes = set()
    for bareme in baremes:
        if (bareme['financeur'], bareme['public']['id']) != ('AGEFICE', PUBLIC_AGEFICE):
            continue
        periode = periode_documentee(bareme)
        if periode:
            bornes.update((periode[0].toordinal(), periode[1].toordinal() + 1))

    campagnes = []
    dates = sorted(bornes)
    for du, lendemain in zip(dates, dates[1:]):
        debut = date.fromordinal(du)
        bareme = selection_automatique(
            baremes, financeur='AGEFICE', public=PUBLIC_AGEFICE, jour=debut, rattachement_confirme=True,
        )
        if bareme is None or bareme['id'] != 'agefice-dispositif-general':
            continue
        campagnes.append({
            'du': debut.isoformat(),
            'au': date.fromordinal(lendemain - 1).isoformat(),
            'paliers': [
                {cle: ligne[cle] for cle in ('cfp_min', 'cfp_max', 'plafond')}
                for ligne in bareme['regles']['plafonds_annuels_par_cfp']
            ],
        })
    return campagnes
