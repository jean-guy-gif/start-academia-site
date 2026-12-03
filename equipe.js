// Bloc « Qui vous forme » de l'accueil : deux vraies photos de session posées l'une sur l'autre.
// La petite passe devant quand on la touche (clic, Entrée ou Espace). Sans script, les deux restent visibles.
(() => {
  const pile = document.querySelector('.eq-pile');
  if (!pile) return;
  const vues = [...pile.querySelectorAll('.eq-vue')];
  if (vues.length < 2) return;
  const regler = () => vues.forEach((vue, i) => {
    const petite = pile.dataset.devant !== String(i + 1);
    vue.tabIndex = petite ? 0 : -1;
    if (petite) {
      vue.setAttribute('role', 'button');
      vue.setAttribute('aria-label', 'Agrandir cette photo. ' + vue.querySelector('img').alt);
    } else {
      vue.removeAttribute('role');
      vue.removeAttribute('aria-label');
    }
  });
  const passer = (i, auClavier) => {
    if (pile.dataset.devant === String(i + 1)) return;
    pile.dataset.devant = String(i + 1);
    regler();
    if (auClavier) vues[1 - i].focus();
    if (window.va) window.va('event', { name: 'equipe_photo', data: { photo: i + 1 } });
  };
  vues.forEach((vue, i) => {
    vue.addEventListener('click', () => passer(i, false));
    vue.addEventListener('keydown', (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      e.preventDefault();
      passer(i, true);
    });
  });
  pile.classList.add('pile-active');
  regler();
})();
