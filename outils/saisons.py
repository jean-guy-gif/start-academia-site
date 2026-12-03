"""Le site au fil des saisons : génère une petite feuille de style par décor, dans saisons/.

Le décor du moment est choisi par logo.js (classe « s-… » sur <html>, date de Paris). Ce script écrit, pour chaque
décor, les mêmes éléments que pour Noël, en plus sobre :
  - une frise fine en haut de toutes les pages (::after de l'en-tête) ;
  - un accessoire sur le logo (::before du lien de marque) ;
  - une chute légère dans le film et sur le dernier écran de l'accueil (éléments .noel-neige) ;
  - un mot de saison dans le film (.saison-mot) et un vœu avant le pied de page (.saison-voeux) ;
  - pour quelques décors, un liseré posé sur les boutons d'appel.
Aucun texte de page, titre, adresse ou donnée CaliOF n'est touché : tout passe par des pseudo-éléments.
Seule la feuille du décor en cours est chargée (par logo.js) : styles.css ne grossit pas.
Le décor de Noël garde son bloc écrit à la main, en fin de styles.css.

Usage : python3 outils/saisons.py   (réécrit saisons/<décor>.css pour chaque décor)."""
import pathlib, re

RACINE = pathlib.Path(__file__).resolve().parents[1]
DOSSIER = RACINE / 'saisons'

BLEU, BLEU_M, BLEU_P, ORANGE, BLANC = '#2f44ce', '#6988ee', '#b9cdff', '#fe5500', '#ffffff'
OR, ROSE, VERT, BRUN, VIOLET = '#ffd166', '#ffb3c7', '#7fd6a0', '#c9742b', '#a48bff'


def uri(svg):
    """SVG en ligne pour une feuille de style (guillemets simples, caractères réservés encodés)."""
    svg = re.sub(r'\s+', ' ', svg.strip()).replace('"', "'")
    for a, b in (('%', '%25'), ('#', '%23'), ('<', '%3C'), ('>', '%3E')):
        svg = svg.replace(a, b)
    return f'url("data:image/svg+xml,{svg}")'


# ---------- Frises (une tuile de 240 × 20 répétée sur la largeur) ----------
XS = [30, 60, 90, 150, 180, 210]


def y_fil(x):
    t = (x % 120) / 120
    return 2 + 22 * t * (1 - t)


def fil(couleur=BLEU_P, opacite=.55):
    return f"<path d='M0 2Q60 13 120 2T240 2' fill='none' stroke='{couleur}' stroke-opacity='{opacite}' stroke-width='.9'/>"


def tuile(contenu):
    return uri(f"<svg xmlns='http://www.w3.org/2000/svg' width='240' height='20' viewBox='0 0 240 20'>{contenu}</svg>")


def pendus(forme, couleurs, dy=3.6):
    """Une forme (centrée sur 0,0) accrochée sous le fil à chaque point, avec sa couleur."""
    return ''.join(f"<g transform='translate({x} {y_fil(x) + dy:.1f})' fill='{c}'>{forme}</g>" for x, c in zip(XS, couleurs))


COEUR = "<path d='M0 3.2C-5-1.200-2-4.400 0-1.700 2-4.400 5-1.200 0 3.200z'/>"
OEUF = "<ellipse rx='2.700' ry='3.500'/><path d='M-2.300-.600q2.300 1.500 4.600 0' fill='none' stroke='#0b1033' stroke-opacity='.35' stroke-width='.8'/>"
FEUILLE = "<path d='M0-3.800C3.200-2.600 3.200 2.400 0 4.200-3.200 2.400-3.200-2.600 0-3.800z'/>"
CLOCHE = "<path d='M-2.500-.500a2.500 2.500 0 0 1 5 0v1.900q-1.250 1-2.500 0q-1.250 1-2.500 0z'/>"
FANION = "<path d='M-5-3.400h10l-5 8.400z'/>"
ETOILE = "<path d='M0-4.200 1.100-1.100 4.200 0 1.100 1.100 0 4.200-1.100 1.100-4.200 0-1.100-1.100z'/>"
FLEUR = "<circle cy='-2.200' r='1.500'/><circle cx='2.100' cy='-.700' r='1.500'/><circle cx='1.300' cy='1.800' r='1.500'/><circle cx='-1.300' cy='1.800' r='1.500'/><circle cx='-2.100' cy='-.700' r='1.500'/><circle r='1.100' fill='#ffd166'/>"
CITROUILLE = "<ellipse rx='3.900' ry='3.200'/><path d='M-.500-3.200q.200-1.800 1.700-2' fill='none' stroke='#7fd6a0' stroke-width='1.100' stroke-linecap='round'/><path d='M-1.700-.700l1 1.300h-2zM1.700-.700l1 1.300h-2zM-1.600 1.500h3.200l-.800.900h-1.600z' fill='#0b1033'/>"
FANTOME = "<path d='M-3 4.200V-.500a3 3 0 0 1 6 0V4.200l-1.500-1.300L0 4.200l-1.500-1.300z'/><circle cx='-1.100' cy='-.500' r='.700' fill='#0b1033'/><circle cx='1.100' cy='-.500' r='.700' fill='#0b1033'/>"
CHAUVE_SOURIS = "<path d='M0-1.200q1.200-1.400 2 0 2.200-2.600 5 .200-2 .200-2.600 2.400-1.300-1.500-2.200-.200Q1 2.500 0 3.400-1 2.500-2.200 1.200-3.100-.100-4.400 1.400-5 -.800-7-1q2.800-2.800 5-.200.800-1.400 2 0z'/>"
FLOCON = "<g fill='none' stroke='#fff' stroke-width='1' stroke-linecap='round'><path d='M0-4.500V4.500M-3.900-2.250 3.900 2.250M3.900-2.250-3.900 2.250'/></g>"
POISSON = "<path d='M-5.500 0q5.500-5 11 0-5.500 5-11 0zM5 0l4-3.200v6.400z'/><circle cx='-2.600' cy='-.600' r='.800' fill='#0b1033'/>"
NOTE = "<ellipse cx='-1.200' cy='3' rx='2.400' ry='1.800' transform='rotate(-20 -1.200 3)'/><path d='M.900 3V-5.500q2.600.600 3.400 3.300' fill='none' stroke-width='1.200' stroke-linecap='round'/>"
SOLEIL = "<circle r='3'/><g fill='none' stroke-width='1.100' stroke-linecap='round'><path d='M0-4.600V-6M0 4.600V6M-4.600 0H-6M4.600 0H6M-3.300-3.300l-1-1M3.300-3.300l1-1M-3.300 3.300l-1 1M3.300 3.300l1 1'/></g>"
GERBE = "<g fill='none' stroke-width='1.100' stroke-linecap='round'><path d='M0-2.500V-7M0 2.500V6.500M-2.500 0H-7M2.500 0H7M-1.800-1.800l-3.200-3.200M1.800-1.800l3.200-3.200M-1.800 1.800l-3 3M1.800 1.800l3 3'/></g><circle r='1.200'/>"


def libres(forme, points, attr='fill'):
    """Des formes posées librement : points = [(x, y, couleur, échelle)]."""
    return ''.join(f"<g transform='translate({x} {y}) scale({s})' {attr}='{c}' {'stroke=' + repr(c) if 'stroke-width' in forme and attr == 'fill' else ''}>{forme}</g>" for x, y, c, s in points)


def points(couleurs, r=1.1):
    return ''.join(f"<circle cx='{x}' cy='{y}' r='{r}' fill='{c}'/>" for x, y, c in couleurs)


FRISES = {
    'nouvel-an': tuile(libres(ETOILE, [(22, 8, OR, 1), (96, 6, BLANC, .8), (150, 10, OR, .9), (214, 7, BLANC, 1)])
                       + points([(54, 12, ORANGE), (72, 5, BLEU_P), (122, 13, OR), (176, 5, ORANGE), (194, 13, BLEU_P), (236, 12, BLANC)], 1.3)),
    'hiver': tuile(libres(FLOCON, [(30, 9, BLANC, 1), (90, 8, BLANC, .8), (150, 10, BLANC, 1), (210, 8, BLANC, .8)])
                   + points([(60, 6, BLEU_P), (120, 13, BLANC), (180, 5, BLEU_P), (236, 13, BLANC)], 1.2)),
    'saint-valentin': tuile(fil() + pendus(COEUR, [ORANGE, BLANC, ROSE, ORANGE, BLEU_P, ROSE])),
    'printemps': tuile(fil(VERT, .8) + pendus(FLEUR, [BLANC, ROSE, BLANC, ROSE, BLANC, ROSE], 3)
                       + ''.join(f"<g transform='translate({x} {y_fil(x) + 1.6:.1f}) rotate({r}) scale(.75)' fill='{VERT}'>{FEUILLE}</g>" for x, r in ((14, 60), (46, -50), (76, 55), (106, -60), (134, 60), (166, -50), (196, 55), (226, -60)))),
    'poisson-avril': tuile(libres(POISSON, [(36, 9, BLEU_P, 1), (118, 11, BLANC, .9), (198, 8, '#ffb48f', 1)])
                           + ''.join(f"<circle cx='{x}' cy='{y}' r='{r}' fill='none' stroke='{BLEU_P}' stroke-opacity='.7' stroke-width='.7'/>" for x, y, r in ((62, 6, 1.4), (70, 12, .9), (146, 5, 1.2), (156, 13, 1.5), (226, 12, 1)))),
    'paques': tuile(fil() + pendus(OEUF, [OR, BLEU_P, BLANC, ROSE, ORANGE, VERT])),
    'muguet': tuile(fil(VERT, .9) + pendus(CLOCHE, [BLANC] * 6, 2.6)
                    + ''.join(f"<g transform='translate({x} {y_fil(x) + 1.6:.1f}) rotate({r}) scale(.8)' fill='{VERT}'>{FEUILLE}</g>" for x, r in ((45, -50), (105, 55), (165, -50), (225, 55)))),
    'beaux-jours': tuile(fil(BLANC, .6) + pendus(FANION, [ORANGE, BLANC, BLEU_M, OR, BLEU_P, ORANGE], 4.2)),
    'musique': tuile(''.join(f"<path d='M0 {y}H240' stroke='{BLEU_P}' stroke-opacity='.35' stroke-width='.6'/>" for y in (5, 9, 13))
                     + libres(NOTE, [(26, 8, BLANC, 1), (74, 10, ORANGE, 1), (118, 7, OR, 1), (166, 10, BLANC, 1), (212, 8, ORANGE, 1)])),
    'ete': tuile(f"<path d='M0 13q15-6 30 0t30 0 30 0 30 0 30 0 30 0 30 0 30 0' fill='none' stroke='{BLEU_P}' stroke-opacity='.8' stroke-width='1.200'/>"
                 f"<path d='M0 17q15-5 30 0t30 0 30 0 30 0 30 0 30 0 30 0 30 0' fill='none' stroke='{BLEU_M}' stroke-opacity='.7' stroke-width='1'/>"
                 + libres(SOLEIL, [(60, 7, OR, .8), (180, 7, OR, .8)])),
    'fete-nationale': tuile(libres(GERBE, [(36, 10, OR, 1), (112, 9, BLANC, .8), (186, 10, ORANGE, 1)])
                            + points([(70, 5, BLEU_P), (84, 13, BLANC), (146, 6, OR), (156, 14, BLEU_P), (222, 6, BLANC), (232, 13, OR)], 1.1)),
    'rentree': tuile("<rect width='240' height='9.500' fill='#ffe29a'/><path d='M0 9.500H240' stroke='#e0b84a' stroke-width='.8'/>"
                     + ''.join(f"<path d='M{x} 0V{7 if x % 30 == 0 else 5 if x % 15 == 0 else 3}' stroke='#0b1033' stroke-opacity='{.9 if x % 30 == 0 else .6}' stroke-width='.8'/>" for x in range(0, 240, 5))),
    'automne': tuile(fil('#e0a070', .8) + ''.join(f"<g transform='translate({x} {y_fil(x) + 3.8:.1f}) rotate({r})' fill='{c}'>{FEUILLE}</g>" for x, c, r in zip(XS, [ORANGE, OR, BRUN, '#ff9a4d', OR, ORANGE], [20, -25, 15, -20, 25, -15]))),
    'halloween': tuile(fil(VIOLET, .7) + ''.join(f"<g transform='translate({x} {y_fil(x) + dy:.1f})' fill='{c}'>{f}</g>" for x, c, f, dy in (
        (30, ORANGE, CITROUILLE, 5.5), (60, BLANC, FANTOME, 3.5), (90, VIOLET, CHAUVE_SOURIS, 4), (150, ORANGE, CITROUILLE, 5.5), (180, VIOLET, CHAUVE_SOURIS, 4), (210, BLANC, FANTOME, 3.5)))),
}

# ---------- Accessoires du logo : (dessin, gauche, haut, largeur, hauteur, rotation) en pixels ----------
def acc(vb, contenu):
    return uri(f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='{vb}'>{contenu}</svg>")


BONNET = "<path d='M5 25C6 11 19 3 32 7c-5 3-6 9-2 18z' fill='{a}'/><path d='M5 25C6 11 19 3 32 7c-9 0-17 6-19 18z' fill='{b}'/><rect x='2' y='22' width='31' height='8.500' rx='4.250' fill='#fff'/><circle cx='33.500' cy='7' r='5' fill='#fff'/>"
ACCESSOIRES = {
    'nouvel-an': (acc('0 0 40 34', f"<path d='M8 30 20 4l12 26z' fill='{ORANGE}'/><path d='M14.500 16l11 5M11.700 22l15 6.500M17.300 10l6 2.700' stroke='{OR}' stroke-width='2.200'/><rect x='6' y='28' width='28' height='5' rx='2.500' fill='#fff'/><circle cx='20' cy='4' r='3.600' fill='{OR}'/>"), 12, -15, 28, 24, 12),
    'hiver': (acc('0 0 40 32', BONNET.format(a=BLEU_M, b='#8ea6f6')), 13, -12, 30, 24, 14),
    'saint-valentin': (acc('0 0 40 34', f"<path d='M20 31C3 18 8 5 20 13 32 5 37 18 20 31z' fill='{ORANGE}'/><path d='M12.500 13.500q-3 2-2 6' fill='none' stroke='#fff' stroke-opacity='.7' stroke-width='2' stroke-linecap='round'/>"), 24, -8, 20, 17, 14),
    'printemps': (acc('0 0 40 40', "<g fill='#fff'><circle cx='20' cy='9' r='7'/><circle cx='30.500' cy='16.500' r='7'/><circle cx='26.500' cy='29' r='7'/><circle cx='13.500' cy='29' r='7'/><circle cx='9.500' cy='16.500' r='7'/></g>" f"<circle cx='20' cy='20' r='6' fill='{OR}'/>"), 24, -9, 20, 20, 0),
    'poisson-avril': (acc('0 0 44 30', f"<path d='M3 15q14-14 28 0-14 14-28 0z' fill='#fff'/><path d='M29 15l12-9v18z' fill='{BLEU_P}'/><circle cx='11' cy='12.500' r='2.200' fill='#0b1033'/><path d='M17 8q4 7 0 14' fill='none' stroke='{BLEU_M}' stroke-width='1.500'/>"), 20, -9, 26, 18, -18),
    'paques': (acc('0 0 40 40', f"<ellipse cx='13' cy='20' rx='6' ry='17' transform='rotate(-12 13 20)' fill='#fff'/><ellipse cx='27' cy='20' rx='6' ry='17' transform='rotate(12 27 20)' fill='#fff'/><ellipse cx='13.300' cy='21' rx='2.600' ry='11' transform='rotate(-12 13 20)' fill='{ROSE}'/><ellipse cx='26.700' cy='21' rx='2.600' ry='11' transform='rotate(12 27 20)' fill='{ROSE}'/>"), 7, -20, 24, 24, 0),
    'muguet': (acc('0 0 40 40', f"<path d='M10 38Q14 12 32 6' fill='none' stroke='{VERT}' stroke-width='2.400' stroke-linecap='round'/><path d='M9 38q-7-14 3-24 4 12-3 24z' fill='{VERT}'/><g fill='#fff'><path d='M17 17a5 5 0 0 1 10 0v4q-2.500 2-5 0-2.500 2-5 0z'/><path d='M24 10a4.500 4.500 0 0 1 9 0v3.600q-2.250 1.800-4.500 0-2.250 1.800-4.500 0z'/><path d='M12 26a4.500 4.500 0 0 1 9 0v3.600q-2.250 1.800-4.500 0-2.250 1.800-4.500 0z'/></g>"), 24, -12, 22, 22, 8),
    'beaux-jours': (acc('0 0 44 26', f"<ellipse cx='22' cy='20' rx='21' ry='5.500' fill='{OR}'/><path d='M10 20V10q0-7 12-7t12 7v10z' fill='#ffe29a'/><path d='M10 14.500h24V20H10z' fill='{ORANGE}'/>"), 2, -12, 36, 21, -8),
    'musique': (acc('0 0 46 38', f"<path d='M7 28V20a16 16 0 0 1 32 0v8' fill='none' stroke='#fff' stroke-width='3.400' stroke-linecap='round'/><rect x='1' y='22' width='9' height='15' rx='4' fill='{ORANGE}'/><rect x='36' y='22' width='9' height='15' rx='4' fill='{ORANGE}'/>"), -4, -7, 46, 38, 0),
    'ete': (acc('0 0 44 18', "<path d='M2 5h40' stroke='#fff' stroke-width='2.400' stroke-linecap='round'/><rect x='3' y='3' width='16' height='13' rx='6' fill='#0b1033' stroke='#fff' stroke-width='2'/><rect x='25' y='3' width='16' height='13' rx='6' fill='#0b1033' stroke='#fff' stroke-width='2'/><path d='M6.500 8l4-3M28.500 8l4-3' stroke='#fff' stroke-opacity='.6' stroke-width='1.600' stroke-linecap='round'/>"), 2, 9, 34, 14, 0),
    'fete-nationale': (acc('0 0 40 40', f"<g fill='none' stroke-linecap='round' stroke-width='2.600'><path d='M20 14V3M20 26v10M14 20H3M26 20h11' stroke='{OR}'/><path d='M15.800 15.800 8 8M24.200 15.800 32 8M15.800 24.200 9 31M24.200 24.200 31 31' stroke='#fff'/></g><circle cx='20' cy='20' r='3.400' fill='{ORANGE}'/>"), 24, -12, 22, 22, 0),
    'rentree': (acc('0 0 44 32', f"<path d='M11 15v9q11 6 22 0v-9' fill='{BLEU_P}'/><path d='M22 3 42 12 22 21 2 12z' fill='#fff'/><path d='M38 13.500V24' stroke='{ORANGE}' stroke-width='2.200' stroke-linecap='round'/><circle cx='38' cy='26' r='3' fill='{ORANGE}'/>"), 2, -15, 36, 26, -8),
    'automne': (acc('0 0 40 40', f"<path d='M20 3C33 9 35 24 20 35 5 24 7 9 20 3z' fill='{ORANGE}'/><path d='M20 8V38M20 16l6-5M20 22l-7-5M20 27l6-4' fill='none' stroke='#8a3a00' stroke-opacity='.55' stroke-width='1.600' stroke-linecap='round'/>"), 24, -10, 20, 20, 28),
    'halloween': (acc('0 0 44 34', f"<path d='M12 27 24 3l4 7-3 1 7 16z' fill='#8f78ff'/><path d='M13.500 24h17l1.300 3.500H12z' fill='{ORANGE}'/><rect x='19' y='23.200' width='6' height='4.800' rx='1' fill='none' stroke='{OR}' stroke-width='1.600'/><ellipse cx='22' cy='28.500' rx='20' ry='4.500' fill='#7b61ff'/>"), 6, -18, 32, 25, -10),
}

# ---------- Mot de saison (dans le film) et vœu (avant le pied de page) ----------
# Le signe est suivi du sélecteur de variante « texte » pour ne pas être remplacé par un émoji.
MOTS = {
    'nouvel-an': ('✦', 'Très belle année à vous', 'Toute l’équipe Start Academia vous souhaite une très belle année.'),
    'hiver': ('❄', 'Bel hiver à vous', 'Un bel hiver et de beaux mandats, de la part de toute l’équipe.'),
    'saint-valentin': ('♥', 'Bonne Saint-Valentin', 'Bonne Saint-Valentin, de la part de toute l’équipe Start Academia.'),
    'printemps': ('✿', 'Le printemps est là', 'Le printemps est là : belle saison à vous, de la part de toute l’équipe.'),
    'poisson-avril': ('➤', 'Poisson d’avril !', 'Poisson d’avril ! Nos formations, elles, sont bien réelles.'),
    'paques': ('✿', 'Belles fêtes de Pâques', 'Toute l’équipe Start Academia vous souhaite de belles fêtes de Pâques.'),
    'muguet': ('❀', 'Un brin de muguet pour vous', 'Un brin de muguet pour vous, de la part de toute l’équipe Start Academia.'),
    'beaux-jours': ('☀', 'Les beaux jours sont là', 'Les beaux jours sont là : bonne saison à vous, de la part de toute l’équipe.'),
    'musique': ('♪', 'Bonne Fête de la musique', 'Bonne Fête de la musique, de la part de toute l’équipe Start Academia.'),
    'ete': ('☀', 'Bel été à vous', 'Toute l’équipe Start Academia vous souhaite un très bel été.'),
    'fete-nationale': ('✦', 'Bon 14 juillet', 'Bon 14 juillet et bel été, de la part de toute l’équipe Start Academia.'),
    'rentree': ('✎', 'Bonne rentrée', 'Bonne rentrée ! C’est le moment de fixer vos objectifs de l’année.'),
    'automne': ('❧', 'Bel automne à vous', 'Un bel automne à vous, de la part de toute l’équipe Start Academia.'),
    'halloween': ('☾', 'Joyeux Halloween', 'Joyeux Halloween, de la part de toute l’équipe Start Academia.'),
}

# ---------- Chute : ce qui tombe (ou monte) doucement dans le film et sur le dernier écran ----------
NEIGE = ''
CONFETTIS = '''{s} .noel-neige i {{ width: calc(var(--t, 5px) * 1.1); height: calc(var(--t, 5px) * 2); border-radius: 1px; box-shadow: none; background: var(--c, #fff); animation-name: saison-tourbillon; }}
{s} .noel-neige i:nth-child(4n+1) {{ --c: #fe5500; }} {s} .noel-neige i:nth-child(4n+2) {{ --c: #ffd166; }} {s} .noel-neige i:nth-child(4n+3) {{ --c: #b9cdff; }}'''
PETALES = '''{s} .noel-neige i {{ width: calc(var(--t, 5px) * 1.7); height: calc(var(--t, 5px) * 1.7); border-radius: 80% 0 80% 0; box-shadow: none; background: var(--c, #fff); animation-name: saison-tourbillon; }}
{s} .noel-neige i:nth-child(3n+1) {{ --c: #ffd3e0; }} {s} .noel-neige i:nth-child(3n+2) {{ --c: #ffe9a8; }}
{s} .noel-neige i:nth-child(2n) {{ display: none; }}'''
FEUILLES = '''{s} .noel-neige i {{ width: calc(var(--t, 5px) * 2); height: calc(var(--t, 5px) * 2); border-radius: 0 80% 0 80%; box-shadow: none; background: var(--c, #fe5500); animation-name: saison-tourbillon; }}
{s} .noel-neige i:nth-child(4n+1) {{ --c: #ffd166; }} {s} .noel-neige i:nth-child(4n+2) {{ --c: #c9742b; }} {s} .noel-neige i:nth-child(4n+3) {{ --c: #ff9a4d; }}
{s} .noel-neige i:nth-child(3n) {{ display: none; }}'''
SIGNES = '''{s} .noel-neige i {{ width: auto; height: auto; border-radius: 0; background: none; box-shadow: none; }}
{s} .noel-neige i::before {{ content: "{a}"; font: calc(var(--t, 5px) * 3.2)/1 var(--texte); color: var(--c, #fff); }}
{s} .noel-neige i:nth-child(3n+1) {{ --c: {c1}; }} {s} .noel-neige i:nth-child(3n+2) {{ --c: {c2}; }}
{s} .noel-neige i:nth-child(4n+1)::before {{ content: "{b}"; }}
{s} .noel-neige i:nth-child(2n) {{ display: none; }}'''
LUCIOLES = '''{s} .noel-neige i {{ top: auto; bottom: -12px; background: var(--c, #ffd166); box-shadow: 0 0 10px 2px var(--c, #ffd166); animation-name: saison-monte; }}
{s} .noel-neige i:nth-child(2n) {{ display: none; }}'''
ETINCELLES = LUCIOLES + '''
{s} .noel-neige i:nth-child(3n+1) {{ --c: #fff; }} {s} .noel-neige i:nth-child(3n+2) {{ --c: #fe5500; }}'''
RIEN = '{s} .noel-neige {{ display: none; }}'
CHUTES = {
    'nouvel-an': CONFETTIS,
    'hiver': '{s} .noel-neige i:nth-child(3n) {{ display: none; }}',
    'saint-valentin': SIGNES.replace('{a}', '♥\\FE0E').replace('{b}', '♥\\FE0E').replace('{c1}', '#fe5500').replace('{c2}', '#ffb3c7'),
    'printemps': PETALES, 'paques': PETALES, 'muguet': PETALES,
    'poisson-avril': RIEN, 'beaux-jours': RIEN, 'rentree': RIEN,
    'musique': SIGNES.replace('{a}', '♪\\FE0E').replace('{b}', '♫\\FE0E').replace('{c1}', '#fe5500').replace('{c2}', '#ffd166'),
    'ete': LUCIOLES, 'fete-nationale': ETINCELLES,
    'automne': FEUILLES, 'halloween': FEUILLES,
}

# ---------- Liserés posés sur les boutons d'appel ----------
BOUTONS = '{s} .voyage .action, {s} .final .action, {s} .barre-mobile .action, {s} .al-bilan .action'
NEIGE_POSEE = uri("<svg xmlns='http://www.w3.org/2000/svg' width='150' height='15' viewBox='0 0 150 15' preserveAspectRatio='none'><path d='M0 9.500C6 4 14 3 22 6c7-5 17-5 25-1 8-4 18-3 25 1 8-5 19-4 27 0 8-3 17-3 24 1 9-3 19-2 27 3.500V11c-6 0-9 4-14 2-4-2-9 1-15 0s-9-3-15-2-10 4-16 2.500S80 10 73 11s-11 3.500-17 2-11-2-17-1.500S27 14 21 13 9 11 0 11.500z' fill='#fff'/></svg>")
HERBE = uri(f"<svg xmlns='http://www.w3.org/2000/svg' width='120' height='14' viewBox='0 0 120 14'><g fill='none' stroke='{VERT}' stroke-width='1.600' stroke-linecap='round'><path d='M6 14q-1-6-4-9M8 14q0-7 2-11M12 14q1-5 4-7M30 14q-1-5-3-8M33 14q0-6 2-9M52 14q-1-6-4-8M55 14q0-7 1-10M58 14q1-5 4-8M78 14q-1-5-3-7M81 14q0-6 2-10M100 14q-1-6-4-9M103 14q0-6 2-9M107 14q1-4 4-7'/></g><g fill='#fff'><circle cx='21' cy='7' r='2.400'/><circle cx='68' cy='6' r='2.400'/><circle cx='114' cy='8' r='2.200'/></g><g fill='{OR}'><circle cx='21' cy='7' r='1'/><circle cx='68' cy='6' r='1'/><circle cx='114' cy='8' r='.900'/></g><g fill='{ROSE}'><circle cx='43' cy='8' r='2.200'/><circle cx='90' cy='7' r='2.200'/></g></svg>")
TAS_FEUILLES = uri(f"<svg xmlns='http://www.w3.org/2000/svg' width='120' height='14' viewBox='0 0 120 14'><g>" + ''.join(f"<path transform='translate({x} {y}) rotate({r})' d='M0-5C4-3.500 4 3 0 5.500-4 3-4-3.500 0-5z' fill='{c}'/>" for x, y, r, c in ((8, 9, 70, ORANGE), (20, 10, -60, OR), (33, 9, 80, BRUN), (47, 10, -75, '#ff9a4d'), (60, 9, 65, ORANGE), (74, 10, -70, OR), (88, 9, 75, BRUN), (101, 10, -65, ORANGE), (113, 9, 70, OR))) + "</g></svg>")
LISERES = {
    'hiver': (NEIGE_POSEE, '100% 100%', 'no-repeat', 15, -8),
    'printemps': (HERBE, '120px 14px', 'repeat-x', 14, -12), 'paques': (HERBE, '120px 14px', 'repeat-x', 14, -12), 'muguet': (HERBE, '120px 14px', 'repeat-x', 14, -12),
    'automne': (TAS_FEUILLES, '120px 14px', 'repeat-x', 14, -9), 'halloween': (TAS_FEUILLES, '120px 14px', 'repeat-x', 14, -9),
}


BASE = [
    '.saison .entete .marque { position: relative; }',
    '.saison .entete::after { content: ""; position: absolute; inset: 0 0 auto; height: 20px; pointer-events: none; background-repeat: repeat-x; background-size: 240px 20px; }',
    '.saison .entete .marque::before { content: ""; position: absolute; z-index: 2; pointer-events: none; background: center / contain no-repeat; filter: drop-shadow(0 2px 3px rgb(0 0 0 / .35)); }',
    '.saison .noel-neige { display: block; position: absolute; inset: 0; z-index: 1; pointer-events: none; overflow: hidden; }',
    '@keyframes saison-tourbillon { from { transform: translate3d(0, -4vh, 0) rotate(0deg); } to { transform: translate3d(var(--v, 4vw), 106vh, 0) rotate(560deg); } }',
    '@keyframes saison-monte { 0% { transform: translate3d(0, 4vh, 0); opacity: 0; } 15% { opacity: var(--o, .8); } 85% { opacity: var(--o, .8); } 100% { transform: translate3d(var(--v, 4vw), -106vh, 0); opacity: 0; } }',
    '.saison .saison-mot { display: inline-flex; align-items: center; gap: 9px; margin: 0 0 16px; padding: 8px 15px 8px 12px; width: fit-content; border-radius: 999px; border: 1px solid rgb(255 255 255 / .35); background: linear-gradient(90deg, rgb(254 85 0 / .32), rgb(47 68 206 / .38)); color: #fff; font: .8125rem var(--mono); }',
    '.saison .saison-voeux { display: flex; align-items: center; gap: 12px; margin-top: 30px; padding: 11px 22px 11px 16px; border-radius: 999px; border: 1px solid rgb(185 205 255 / .3); background: rgb(11 16 51 / .5); backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px); color: #fff; font: .8125rem/1.45 var(--mono); text-align: left; }',
    '.saison-mot::before, .saison-voeux::before { color: #ffd166; font: 1rem/1 var(--texte); }',
    '.saison-voeux::before { font-size: 1.35rem; }',
]
PIED = [
    '@media (max-width: 640px) {',
    '  .saison .entete::after { height: 16px; background-size: 192px 16px; }',
    '  .saison .entete .marque::before { scale: .86; translate: -3px 1px; }',
    '  .saison .noel-neige i:nth-child(n+25) { display: none; }',
    '  .saison .saison-voeux { border-radius: 20px; }',
    '}',
    '@media (prefers-reduced-motion: reduce) { .saison .noel-neige i { animation: none; top: calc(var(--x) * 0.9%); bottom: auto; } }',
]


def feuille(nom):
    s = '.s-' + nom
    dessin, gauche, haut, largeur, hauteur, rotation = ACCESSOIRES[nom]
    signe, mot, voeu = MOTS[nom]
    r = [f'/* Décor « {nom} » : feuille générée par outils/saisons.py, ne pas modifier à la main. Chargée par logo.js à la bonne période. */'] + BASE
    r.append(f'{s} .entete::after {{ background-image: {FRISES[nom]}; }}')
    r.append(f'{s} .entete .marque::before {{ left: {gauche}px; top: {haut}px; width: {largeur}px; height: {hauteur}px; transform: rotate({rotation}deg); background-image: {dessin}; }}')
    r.append(f'{s} .saison-mot::before, {s} .saison-voeux::before {{ content: "{signe}\\FE0E"; }}')
    r.append(f'{s} .saison-mot::after {{ content: "{mot}"; }}')
    r.append(f'{s} .saison-voeux::after {{ content: "{voeu}"; }}')
    if CHUTES[nom]:
        r.append(CHUTES[nom].format(s=s))
    if nom in LISERES:
        image, taille, repete, hauteur_l, haut_l = LISERES[nom]
        cibles = BOUTONS.format(s=s)
        r.append(f'{cibles}, {s} .al-commande {{ position: relative; }}')
        r.append(f'{s} .al-commande {{ position: sticky; }}')
        r.append(', '.join(c + '::before' for c in cibles.split(', ')) + f', {s} .al-commande::before {{ content: ""; position: absolute; left: 9%; right: 9%; top: {haut_l}px; height: {hauteur_l}px; pointer-events: none; background: {image} center / {taille} {repete}; filter: drop-shadow(0 2px 2px rgb(11 16 51 / .25)); }}')
        r.append(f'{s} .al-commande::before {{ left: 4%; right: 4%; }}')
    return '\n'.join(r + PIED) + '\n'


def main():
    DOSSIER.mkdir(exist_ok=True)
    total = 0
    for nom in FRISES:
        css = feuille(nom)
        (DOSSIER / f'{nom}.css').write_text(css, encoding='utf-8')
        total += len(css.encode('utf-8'))
    print(f'saisons : {len(FRISES)} feuilles dans saisons/, {total // len(FRISES) / 1024:.1f} Ko en moyenne')


if __name__ == '__main__':
    main()
