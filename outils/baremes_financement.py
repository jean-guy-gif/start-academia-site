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
    proratisations = registre.get('proratisations', {})
    for proratisation in proratisations.values():
        if proratisation['source'] not in sources:
            raise ValueError('Source de proratisation inconnue')
    for bareme in registre['baremes']:
        if not bareme['sources'] or not set(bareme['sources']) <= sources.keys():
            raise ValueError('Source de barème manquante ou inconnue')
        proratisation = bareme.get('estimation_annuelle', {}).get('proratisation_micro')
        if proratisation and proratisation not in proratisations:
            raise ValueError('Proratisation micro inconnue')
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


def projection_budgets_annuels(registre):
    """Seules les fenêtres explicitement validées pour une estimation annuelle sont publiques."""
    baremes = registre['baremes']
    proratisations = registre.get('proratisations', {})
    publics = {
        (b['financeur'], b['public']['id'])
        for b in baremes
        if b['financeur'] in ('FIF PL', 'OPCO EP') and b.get('estimation_annuelle', {}).get('statut') == 'valide'
    }
    campagnes = []
    for financeur, public in sorted(publics):
        editions = [b for b in baremes if (b['financeur'], b['public']['id']) == (financeur, public)]
        bornes = set()
        for edition in editions:
            micro = proratisations.get(edition.get('estimation_annuelle', {}).get('proratisation_micro'))
            for fiche in (edition, micro):
                periode = periode_documentee(fiche) if fiche else None
                if periode:
                    bornes.update((periode[0].toordinal(), periode[1].toordinal() + 1))

        dates = sorted(bornes)
        for du, lendemain in zip(dates, dates[1:]):
            debut = date.fromordinal(du)
            fiche = bareme_documente(editions, financeur=financeur, public=public, jour=debut)
            if not fiche or fiche.get('estimation_annuelle', {}).get('statut') != 'valide':
                continue
            campagne = {
                'du': debut.isoformat(), 'au': date.fromordinal(lendemain - 1).isoformat(),
                'financeur': financeur, 'public': public,
            }
            if financeur == 'FIF PL':
                micro = proratisations.get(fiche['estimation_annuelle'].get('proratisation_micro'))
                periode_micro = periode_documentee(micro) if micro else None
                campagne.update(
                    codes=fiche['public']['codes_activite'],
                    plafond=fiche['regles']['plafond_annuel_coeur_de_metier'],
                    paliers_micro=[
                        {cle: ligne[cle] for cle in ('cfp_min', 'cfp_max', 'pourcentage')}
                        for ligne in micro['paliers_cfp']
                    ] if periode_micro and micro['financeur'] == financeur and periode_micro[0] <= debut <= periode_micro[1] else [],
                )
            else:
                campagne['paliers_effectif'] = [
                    {cle: ligne[cle] for cle in ('salaries_min', 'salaries_max', 'plafond_annuel_ht') if cle in ligne}
                    for ligne in fiche['regles']['plafonds_entreprise_par_effectif']
                ]
            campagnes.append(campagne)
    return campagnes


def entier_navigateur(valeur):
    return type(valeur) is int and 0 <= valeur <= 2**53 - 1


def estimer_budget_annuel(campagnes, *, jour, financeur, public, rattachement_confirme, mobilise,
                          code=None, micro=None, cfp=None, effectif=None):
    if rattachement_confirme is not True or not entier_navigateur(mobilise):
        return None
    choix = [c for c in campagnes if (c['financeur'], c['public']) == (financeur, public)
             and c['du'] <= jour.isoformat() <= c['au']]
    if len(choix) != 1:
        return None
    campagne = choix[0]
    if financeur == 'FIF PL':
        if type(micro) is not bool or code not in (campagne['codes'] or []):
            return None
        plafond = campagne['plafond']
        if micro:
            tranche = palier(campagne['paliers_micro'], cfp, 'cfp') if entier_navigateur(cfp) else None
            if tranche is None:
                return None
            plafond, fraction = divmod(plafond * tranche['pourcentage'], 100)
            if fraction:
                return None
    elif financeur == 'OPCO EP':
        tranche = palier(campagne['paliers_effectif'], effectif, 'salaries') if entier_navigateur(effectif) else None
        plafond = tranche.get('plafond_annuel_ht') if tranche else None
    else:
        return None
    if not entier_navigateur(plafond):
        return None
    return {'plafond': plafond, 'mobilise': mobilise, 'reste': max(0, plafond - mobilise)}
