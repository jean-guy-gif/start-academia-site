"""Contrat du registre des financeurs utilisé par le générateur."""

from copy import deepcopy
from datetime import date
from html import unescape
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit

from baremes_financement import (
    bareme_documente, date_iso, lire_registre, palier, plafond_agefice_general, selection_automatique,
)


CAMPAGNE = date(2026, 12, 3)


class RegistreFinancement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registre = lire_registre()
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
            for champ in ('publication_le', 'mise_a_jour_le', 'document_date_du', 'conseil_gestion_le'):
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

    def test_fifpl_categories_distinctes_et_approbation_annuelle(self):
        immobilier = self.campagne_2026['fifpl-agents-immobiliers']
        commercial = self.campagne_2026['fifpl-agents-commerciaux-immobilier']
        self.assertEqual(immobilier['public']['codes_activite'], ['6831Z'])
        self.assertEqual(commercial['public']['codes_activite'], [
            '4611Z', '4612B', '4613Z', '4614Z', '4615Z', '4616Z', '4617B', '4618Z', '4619B',
        ])
        self.assertEqual(immobilier['periode']['du'], '2026-07-01')
        self.assertIsNone(commercial['periode']['du'])
        self.assertEqual(self.registre['sources']['fifpl_commerciaux_2026']['document_date_du'], '2026-03-25')
        self.assertEqual(immobilier['estimation_annuelle']['statut'], 'valide')
        self.assertEqual(commercial['estimation_annuelle']['statut'], 'a_confirmer')
        for fiche, annuel, journalier in ((immobilier, 90000, 30000), (commercial, 105000, 35000)):
            self.assertEqual(fiche['regles']['plafond_annuel_coeur_de_metier'], annuel)
            self.assertEqual(fiche['regles']['plafond_journalier_coeur_de_metier'], journalier)
            self.assertIsNone(selection_automatique(
                self.baremes, financeur='FIF PL', public=fiche['public']['id'],
                jour=CAMPAGNE, rattachement_confirme=True,
            ))

    def test_complements_documentaires_fifpl_sans_activation(self):
        immobilier = self.campagne_2026['fifpl-agents-immobiliers']
        commercial = self.campagne_2026['fifpl-agents-commerciaux-immobilier']
        self.assertEqual(immobilier['regles']['formations_transversales'], {
            'plafond_annuel': 30000, 'plafond_demi_journee': 15000,
            'deduites_enveloppe_annuelle_principale': True,
        })
        for fiche in (immobilier, commercial):
            self.assertEqual(fiche['regles']['e_learning'], {
                'pourcentage_plafond_annuel': 50, 'pourcentage_plafond_journalier': 50,
            })
            self.assertIn('fifpl_eligibilite', fiche['sources'])
        recente = commercial['sources'][0]
        self.assertEqual(self.registre['sources'][recente]['conseil_gestion_le'], '2026-04-23')
        self.assertIsNone(commercial['periode']['du'])
        self.assertEqual(commercial['regles']['thematiques_exclues_confirmees'], ['Informatique générale'])
        self.assertIn('Intelligence artificielle', commercial['regles']['thematiques_eligibles_confirmees'])
        self.assertIsNone(self.opco['periode']['du'])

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


    def test_plafond_reel_sans_exception_ni_reconduction(self):
        params = dict(public=self.agefice['public']['id'], jour=CAMPAGNE, rattachement_confirme=True)
        for cfp, plafond in ((0, 0), (1, 60000), (699, 60000), (700, 300000), (20000, 300000)):
            self.assertEqual(plafond_agefice_general(self.baremes, cfp_attestee=cfp, **params), plafond)
        params['jour'] = date(2027, 1, 1)
        self.assertIsNone(plafond_agefice_general(self.baremes, cfp_attestee=700, **params))

    def test_documentation_seulement_si_periode_connue(self):
        immo = self.campagne_2026['fifpl-agents-immobiliers']
        args = dict(financeur='FIF PL', public=immo['public']['id'])
        self.assertIs(bareme_documente(self.baremes, jour=CAMPAGNE, **args), immo)
        self.assertIsNone(bareme_documente(self.baremes, jour=date(2026, 6, 30), **args))
        self.assertIsNone(bareme_documente(self.baremes, jour=date(2027, 1, 1), **args))

    def test_chevauchement_de_seuils_refuse_le_calcul(self):
        b = deepcopy(self.agefice)
        b['regles']['plafonds_annuels_par_cfp'][1]['cfp_max'] = 700
        self.assertIsNone(plafond_agefice_general(
            [b], public=b['public']['id'], jour=CAMPAGNE, rattachement_confirme=True, cfp_attestee=700,
        ))


class GuideFinancement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guide = Path(__file__).resolve().parents[1] / 'financement-formation-auto-entrepreneur/index.html'
        cls.html = guide.read_text(encoding='utf-8')

    def bloc(self, identifiant):
        debut = self.html.index(f'id="{identifiant}"')
        fin = self.html.index('<div class="bloc"', debut)
        return self.html[debut:fin]

    def verifier_reference_du_montant(self, bloc, devise):
        avis = re.compile(
            r"Barème de référence (\d{4}) — vérifiez les conditions applicables à l'année de votre demande\."
            r"</strong> [^.]+\1 au [^.]+\1"
        )
        reference = avis.search(bloc)
        self.assertIsNotNone(reference)
        self.assertLess(reference.start(), bloc.index(devise))

    def test_agefice_reference_visible_avant_les_montants(self):
        bloc = self.bloc('agefice')
        if '&nbsp;€' in bloc:
            self.verifier_reference_du_montant(bloc, '&nbsp;€')
        else:
            self.assertIn('Aucun barème AGEFICE vérifié', bloc)

    def test_fifpl_reference_visible_dans_la_ligne_chiffree(self):
        lignes = re.findall(r'<li>.*?</li>', self.bloc('fif-pl'))
        self.assertEqual(len(lignes), 2)
        for ligne in lignes:
            if '&nbsp;€' in ligne:
                self.verifier_reference_du_montant(ligne, '&nbsp;€')
            else:
                self.assertIn('Vérifiez la fiche correspondant à votre code d’activité et à votre campagne.', ligne)

    def test_retours_a_la_ligne_sans_changement_de_texte(self):
        bandeau = self.html.split('<section class="page-tete page-tete-financement">')[1].split('</section>')[0]
        titre = re.search(r'<h1>(.*?)</h1>', bandeau)[1]
        intro = re.search(r'<p class="promesse">(.*?)</p>', bandeau)[1]
        self.assertIn('<br ', titre)
        self.assertIn('<br ', intro)
        self.assertEqual(re.sub(r'<br [^>]+>', '', titre), 'Financer sa formation quand on est auto-entrepreneur')
        self.assertEqual(
            unescape(re.sub(r'<br [^>]+>', '', intro)).replace('\xa0', ' '),
            'Vous exercez à votre compte dans l’immobilier ? Commencez par identifier votre fonds de financement. '
            'Votre attestation CFP vous aide à préparer la demande.',
        )


if __name__ == '__main__':
    unittest.main()
