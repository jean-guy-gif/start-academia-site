"""Contrat du registre des financeurs et de sa future sélection automatique.

Les fonctions de sélection servent aux tests. Aucun générateur ni simulateur
ne charge ce fichier.
"""

from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import unittest
from urllib.parse import urlsplit


REGISTRE = Path(__file__).resolve().parents[1] / 'data' / 'baremes-financement.json'
CAMPAGNE = date(2026, 12, 3)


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


def selection_automatique(baremes, *, financeur, public, jour, rattachement_confirme):
    """Sélection stricte, à reproduire lors de l’intégration du registre."""
    if rattachement_confirme is not True:
        return None

    candidats = []
    for bareme in baremes:
        if (bareme['financeur'], bareme['public']['id'], bareme['annee']) != (financeur, public, jour.year):
            continue
        if (bareme['verification']['statut'] != 'valide'
                or bareme['utilisation'] != 'estimation_conditionnelle'):
            continue
        periode = bareme['periode']
        if not (periode['du'] and periode['au']):
            continue
        if date_iso(periode['du']) <= jour <= date_iso(periode['au']):
            candidats.append(bareme)
    return candidats[0] if len(candidats) == 1 else None


def palier(paliers, valeur, axe):
    """Les minima et maxima sont inclusifs, dans l’unité de l’axe."""
    if type(valeur) is not int or valeur < 0:
        return None
    return next(
        (p for p in paliers if p[f'{axe}_min'] <= valeur
         and (p[f'{axe}_max'] is None or valeur <= p[f'{axe}_max'])),
        None,
    )


class RegistreFinancement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registre = json.loads(REGISTRE.read_text(encoding='utf-8'), object_pairs_hook=sans_doublon)
        cls.baremes = cls.registre['baremes']
        cls.campagne_2026 = {b['id']: b for b in cls.baremes if b['annee'] == 2026}
        cls.agefice = cls.campagne_2026['agefice-dispositif-general']
        cls.opco = cls.campagne_2026['opco-ep-entreprises-immobilier']

    def selection_agefice(self, jour=CAMPAGNE, rattachement_confirme=True, baremes=None):
        return selection_automatique(
            self.baremes if baremes is None else baremes,
            financeur='AGEFICE',
            public='independants-rattaches-agefice',
            jour=jour,
            rattachement_confirme=rattachement_confirme,
        )

    def test_structure_provenance_et_dates(self):
        self.assertEqual(self.registre['version'], 1)
        self.assertEqual(self.registre['unite_montants'], 'centime_eur')
        self.assertEqual(len({(b['id'], b['annee']) for b in self.baremes}), len(self.baremes))
        sources = self.registre['sources']
        self.assertTrue(set(self.registre['sources_generales']) <= sources.keys())
        for source in sources.values():
            self.assertEqual(urlsplit(source['url']).scheme, 'https')
            self.assertTrue(urlsplit(source['url']).hostname and source['titre'])
            for champ in ('publication_le', 'mise_a_jour_le', 'document_date_du'):
                if source.get(champ) is not None:
                    date_iso(source[champ])
        for b in self.baremes:
            with self.subTest(bareme=b['id'], annee=b['annee']):
                v, p = b['verification'], b['periode']
                self.assertIn(v['statut'], ('valide', 'a_confirmer'))
                self.assertIn(b['utilisation'], ('estimation_conditionnelle', 'documentation_uniquement'))
                self.assertTrue(b['public']['id'] and b['public']['libelle'])
                self.assertTrue(b['criteres_eligibilite'] and b['regles'])
                self.assertTrue(b['sources'] and set(b['sources']) <= sources.keys())
                if v['statut'] == 'valide':
                    self.assertTrue(v['provenance'])
                    date_iso(v['verifie_le'])
                fin = date_iso(p['au'])
                self.assertEqual(fin.year, b['annee'])
                if p['du'] is not None:
                    debut = date_iso(p['du'])
                    self.assertEqual(debut.year, b['annee'])
                    self.assertLessEqual(debut, fin)
                if b['utilisation'] == 'estimation_conditionnelle':
                    self.assertTrue(p['du'] and p['au'])
                    self.assertEqual(v['statut'], 'valide')

    def test_campagne_2026_complete(self):
        self.assertEqual(set(self.campagne_2026), {
            'agefice-dispositif-general', 'fifpl-agents-immobiliers',
            'fifpl-agents-commerciaux-immobilier', 'opco-ep-entreprises-immobilier',
        })
        sources = self.registre['sources']
        self.assertEqual(sources['agefice_tableau_2026']['document_date_du'], '2025-12-26')
        self.assertEqual(sources['opco_ep_immobilier_2026']['mise_a_jour_le'], '2026-11-19')

    def test_agefice_seuils_cfp_en_centimes(self):
        paliers = self.agefice['regles']['plafonds_annuels_par_cfp']
        self.assertEqual(paliers, [
            {'cfp_min': 0, 'cfp_max': 0, 'plafond': 0},
            {'cfp_min': 1, 'cfp_max': 699, 'plafond': 60000},
            {'cfp_min': 700, 'cfp_max': None, 'plafond': 300000},
        ])
        for cfp, plafond in ((0, 0), (1, 60000), (699, 60000), (700, 300000), (701, 300000)):
            self.assertEqual(palier(paliers, cfp, 'cfp')['plafond'], plafond)
        for valeur in (-1, 6.99, False, None):
            self.assertIsNone(palier(paliers, valeur, 'cfp'))

    def test_agefice_modalites_delais_et_exception_distincts(self):
        r = self.agefice['regles']
        self.assertEqual(r['plafonds_horaires'], {
            'presentiel': 4200, 'distanciel_synchrone': 3500, 'distanciel_asynchrone': 2000,
        })
        self.assertEqual(r['depot_au_siege'], {
            'minimum_avant_debut': {'valeur': 15, 'unite': 'jour_calendaire'},
            'maximum_avant_debut': {'valeur': 4, 'unite': 'mois'},
        })
        exception, = self.agefice['exceptions']
        self.assertEqual(exception['plafond_annuel_max'], 500000)
        self.assertEqual(exception['utilisation'], 'verification_manuelle')
        self.assertNotIn(500000, [p['plafond'] for p in r['plafonds_annuels_par_cfp']])
        self.assertNotIn('indemnite_perte_de_ressources', r)

    def test_fifpl_categories_distinctes_sans_proratisation_calculable(self):
        immobilier = self.campagne_2026['fifpl-agents-immobiliers']
        commercial = self.campagne_2026['fifpl-agents-commerciaux-immobilier']
        self.assertEqual(immobilier['public']['codes_activite'], ['6831Z'])
        self.assertIsNone(commercial['public']['codes_activite'])
        self.assertEqual(immobilier['periode']['du'], '2026-07-01')
        self.assertIsNone(commercial['periode']['du'])
        for fiche, annuel, journalier in ((immobilier, 90000, 30000), (commercial, 105000, 35000)):
            self.assertEqual(fiche['regles'], {
                'plafond_annuel_coeur_de_metier': annuel,
                'plafond_journalier_coeur_de_metier': journalier,
            })
            self.assertIsNone(selection_automatique(
                self.baremes, financeur='FIF PL', public=fiche['public']['id'],
                jour=CAMPAGNE, rattachement_confirme=True,
            ))

    def test_opco_effectifs_et_assiette_conventionnelle(self):
        paliers = self.opco['regles']['plafonds_entreprise_par_effectif']
        self.assertEqual(paliers, [
            {'salaries_min': 1, 'salaries_max': 10, 'plafond_annuel_ht': 250000},
            {'salaries_min': 11, 'salaries_max': 50, 'plafond_annuel_ht': 450000},
            {'salaries_min': 51, 'salaries_max': None, 'pourcentage_cotisation_conventionnelle': 100},
        ])
        self.assertIsNone(palier(paliers, 0, 'salaries'))
        for effectif, montant in ((1, 250000), (10, 250000), (11, 450000), (50, 450000)):
            self.assertEqual(palier(paliers, effectif, 'salaries')['plafond_annuel_ht'], montant)
        self.assertNotIn('plafond_annuel_ht', palier(paliers, 51, 'salaries'))
        self.assertEqual(palier(paliers, 51, 'salaries')['pourcentage_cotisation_conventionnelle'], 100)
        self.assertIsNone(selection_automatique(
            self.baremes, financeur='OPCO EP', public=self.opco['public']['id'],
            jour=CAMPAGNE, rattachement_confirme=True,
        ))

    def test_dates_inclusives_et_absence_de_reconduction(self):
        for jour in (date(2026, 1, 1), CAMPAGNE, date(2026, 12, 31)):
            self.assertIs(self.selection_agefice(jour), self.agefice)
        for jour in (date(2025, 12, 31), date(2027, 1, 1)):
            self.assertIsNone(self.selection_agefice(jour, baremes=list(self.campagne_2026.values())))

    def test_expiration_independante_de_l_annee(self):
        entree = deepcopy(self.agefice)
        entree['periode']['au'] = '2026-11-30'
        self.assertIsNone(self.selection_agefice(baremes=[entree]))

    def test_rattachement_public_et_validation_sont_requis(self):
        self.assertIsNone(self.selection_agefice(rattachement_confirme=False))
        self.assertIsNone(selection_automatique(
            self.baremes, financeur='AGEFICE', public='mandataire-immobilier',
            jour=CAMPAGNE, rattachement_confirme=True,
        ))
        entree = deepcopy(self.agefice)
        entree['verification']['statut'] = 'a_confirmer'
        self.assertIsNone(self.selection_agefice(baremes=[entree]))

    def test_periode_incomplete_ou_selection_ambigue_refusee(self):
        entree = deepcopy(self.agefice)
        entree['periode']['du'] = None
        self.assertIsNone(self.selection_agefice(baremes=[entree]))
        self.assertIsNone(self.selection_agefice(baremes=[self.agefice, self.agefice]))


if __name__ == '__main__':
    unittest.main()
