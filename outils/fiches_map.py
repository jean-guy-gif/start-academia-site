"""Formations qui ont leur propre page (/formations/<slug>/) : identifiant de la fiche QualiOF -> slug de la page.
Partagé par formations.py (lien « Voir la fiche » sur la carte) et fiches_formations.py (génération des pages).
Ajouter une formation ici, puis son texte d'accroche dans fiches_formations.py."""

FICHES = {
    'l-intelligence-artificielle-au-service-des-conseillers-immobiliers-72h': 'formation-ia-conseillers-immobiliers-72h',
    'tracfin': 'formation-tracfin-immobilier',
    'l-intelligence-artificielle-au-service-des-conseillers-immobiliers-16h': 'formation-ia-conseillers-immobiliers-16h',
    'l-ia-au-service-des-conseillers-immobiliers-8h': 'formation-ia-conseillers-immobiliers-8h',
    'non-discrimination-tracfin-et-deontologie': 'formation-non-discrimination-deontologie-tracfin',
    'formation-logiciel-cadastre-com-level-1': 'formation-cadastre-com',
    'cycle-complet-de-prospection-relation-client-et-negociation-immobiliere': 'formation-prospection-negociation-immobiliere',
    'vendez-mieux-avec-l-ia': 'formation-ia-suivi-vendeur-annonces',
    'anglais-professionnel-booste-par-l-ia': 'formation-anglais-immobilier-ia',
    'du-surfeur-au-pilote-etape-2-consolider-le-pilotage-maitriser-la-route-de-l-exclusivite': 'formation-mandat-exclusif-pilotage',
}


QUESTION_MODALITE = "Quelle est la modalité de cette formation&nbsp;?"
FICHES_FAQ_MODALITE = {
    'formation-ia-conseillers-immobiliers-8h': '',
    'formation-ia-conseillers-immobiliers-72h': '',
    'formation-non-discrimination-deontologie-tracfin': ' Une attestation est remise à chaque participant.',
}
