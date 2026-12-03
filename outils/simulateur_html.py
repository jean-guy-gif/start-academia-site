"""Bloc du simulateur de financement et projection AGEFICE destinée au navigateur."""

import json

from baremes_financement import projection_simulateur


CAL = 'https://meet.brevo.com/jean-guy-ourmieres/appel-decouverte'


def montant(id_, label, aide):
    return f'''<div class="simu-champ">
            <label for="{id_}">{label}</label>
            <div class="simu-saisie"><input id="{id_}" type="text" inputmode="decimal" autocomplete="off" aria-describedby="{id_}-aide {id_}-erreur"><span aria-hidden="true">€</span></div>
            <p class="simu-aide" id="{id_}-aide">{aide}</p>
            <p class="simu-erreur" id="{id_}-erreur" hidden>Saisissez un montant valide, positif ou nul (ex. 12,50).</p>
          </div>'''


def appel():
    return f'''<div class="simu-suite">
          <a class="action" href="{CAL}" rel="noopener">Étudier mon financement<svg aria-hidden="true"><use href="#fleche"/></svg></a>
        </div>'''


def simulateur_financement(registre):
    projection = json.dumps(projection_simulateur(registre['baremes']), separators=(',', ':'))
    return f'''  <section class="bloc bloc-simu" id="simulateur-financement" aria-labelledby="titre-simu">
    <div class="simu-tete">
      <h2 id="titre-simu">Vérifiez vos possibilités de financement</h2>
      <p>Estimez votre budget annuel AGEFICE à partir de votre attestation CFP. Pour les autres financeurs, préparez une étude personnalisée.</p>
    </div>
    <div class="simu" id="simulateur">
      <p class="simu-note" id="simu-duree" hidden></p>
      <div class="simu-onglets" role="tablist" aria-label="Votre situation" hidden>
        <button type="button" role="tab" id="age-onglet" aria-selected="true" aria-controls="age-panneau">Je suis indépendant <span>AGEFICE / FIF PL</span></button>
        <button type="button" role="tab" id="opco-onglet" aria-selected="false" aria-controls="opco-panneau" tabindex="-1">J’emploie des salariés <span>OPCO EP</span></button>
      </div>
      <div class="simu-panneau" id="age-panneau">
        <div class="simu-questions">
          <p class="simu-note" id="simu-campagne" aria-live="polite">La campagne affichée est vérifiée à l’heure de Paris.</p>
          <fieldset id="simu-saisie" class="simu-champ" disabled>
            <legend>Exercez-vous à titre indépendant et votre attestation CFP indique-t-elle AGEFICE&nbsp;?</legend>
            <div class="simu-choix-liste"><label class="simu-choix"><input type="radio" name="simu-faf" value="inconnu" checked><span>Je ne sais pas</span></label><label class="simu-choix"><input type="radio" name="simu-faf" value="oui"><span>Oui</span></label><label class="simu-choix"><input type="radio" name="simu-faf" value="non"><span>Non</span></label></div>
            <p class="simu-aide">Téléchargez votre attestation dans votre <a href="https://www.autoentrepreneur.urssaf.fr/" rel="noopener">espace URSSAF</a>. Si elle indique le FIF PL, consultez le <a href="#fif-pl">parcours FIF PL</a>.</p>
            <div id="simu-montants" hidden>
              {montant("simu-cfp", "CFP inscrite sur votre attestation URSSAF", "Utilisez l’attestation de la campagne indiquée ci-dessus.")}
              {montant("simu-age-montant", "Budget AGEFICE déjà mobilisé", "Indiquez le total mobilisé pour cette campagne, ou 0 si vous n’avez rien mobilisé.")}
            </div>
          </fieldset>
          <noscript><p>Le calcul AGEFICE nécessite JavaScript. Lisez aussi les informations <a href="#fif-pl">FIF PL</a> et <a href="#opco-panneau">OPCO EP</a> ci-dessous.</p></noscript>
        </div>
        <aside class="simu-resultat" aria-labelledby="age-etiquette">
          <p class="simu-etiquette" id="age-etiquette">Estimation AGEFICE</p>
          <p class="simu-montant" id="age-reste" aria-live="polite">—</p>
          <p class="simu-legende">Budget potentiellement restant</p>
          <dl class="simu-detail">
            <div><dt>Plafond annuel théorique</dt><dd id="age-plafond">—</dd></div>
            <div><dt>Budget déjà mobilisé</dt><dd id="age-deja">—</dd></div>
          </dl>
          <p class="simu-message" id="age-message" role="status">Pour estimer votre budget, commencez par vérifier votre attestation CFP.</p>
          <button type="button" class="simu-copier" id="age-copier" disabled>Copier mon estimation</button>
          <p class="simu-reserve">Le prix au devis et le montant accordé par le financeur déterminent le reste à charge. Le budget estimé ne constitue pas un accord de financement.</p>
          {appel()}
        </aside>
      </div>
      <div class="simu-panneau" id="opco-panneau">
        <div class="simu-questions">
          <h3>Préparer une demande auprès de l’OPCO EP</h3>
          <p>Les critères de la branche Immobilier servent à préparer le dossier. Aucune estimation automatique n’est disponible pour l’OPCO EP.</p>
          <p>Préparez la convention collective, l’effectif de l’entreprise, le budget déjà mobilisé, le devis et le programme. Confirmez le dispositif auprès de votre OPCO.</p>
          <p><a class="lien-texte" href="https://www.opcoep.fr/criteres-de-financement?branche=187" rel="noopener">Critères officiels de l’OPCO EP, branche Immobilier</a></p>
        </div>
        <aside class="simu-resultat" aria-label="Étude de financement OPCO EP">
          <p class="simu-etiquette">OPCO EP · branche Immobilier</p>
          <p>Faites le point sur le financement de votre équipe et les pièces nécessaires.</p>
          {appel()}
        </aside>
      </div>
      <p class="simu-sources">Source officielle&nbsp;: <a href="https://communication-agefice.fr/" rel="noopener">AGEFICE</a></p>
      <script type="application/json" id="simu-baremes">{projection}</script>
    </div>
    <script src="/simulateur.js" defer></script>
  </section>'''
