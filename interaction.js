(() => {
  const finePointer = window.matchMedia('(pointer:fine)').matches;
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reducedMotion) return;

  const root = document.documentElement;
  let raf = 0;
  let pointerX = window.innerWidth / 2;
  let pointerY = window.innerHeight / 2;

  const moveGlow = () => {
    raf = 0;
    root.style.setProperty('--pointer-x', pointerX + 'px');
    root.style.setProperty('--pointer-y', pointerY + 'px');
  };
  window.addEventListener('pointermove', event => {
    pointerX = event.clientX;
    pointerY = event.clientY;
    if (!raf) raf = requestAnimationFrame(moveGlow);
  }, { passive: true });

  if (!finePointer) return;

  const selector = '.market-card, .live-card, .stats-performance, .stats-chart-card, .stats-verdict, .bankroll, .engine-grid .panel';
  const attachTilt = card => {
    if (card.dataset.depthReady) return;
    card.dataset.depthReady = '1';
    card.addEventListener('pointermove', event => {
      if (event.pointerType !== 'mouse') return;
      const rect = card.getBoundingClientRect();
      const x = (event.clientX - rect.left) / rect.width;
      const y = (event.clientY - rect.top) / rect.height;
      const rotateY = (x - .5) * 4;
      const rotateX = (.5 - y) * 3;
      card.style.setProperty('--tilt-x', rotateX.toFixed(2) + 'deg');
      card.style.setProperty('--tilt-y', rotateY.toFixed(2) + 'deg');
      card.style.setProperty('--shine-x', (x * 100).toFixed(1) + '%');
      card.style.setProperty('--shine-y', (y * 100).toFixed(1) + '%');
      card.classList.add('depth-active');
    });
    card.addEventListener('pointerleave', () => {
      card.classList.remove('depth-active');
      card.style.setProperty('--tilt-x', '0deg');
      card.style.setProperty('--tilt-y', '0deg');
    });
  };

  const scan = () => document.querySelectorAll(selector).forEach(attachTilt);
  scan();
  new MutationObserver(scan).observe(document.body, { childList: true, subtree: true });

  document.querySelectorAll('.nav-btn, .primary-btn, .secondary-btn, .install, .track-btn').forEach(button => {
    button.addEventListener('pointerdown', () => button.classList.add('press-depth'));
    ['pointerup', 'pointercancel', 'pointerleave'].forEach(type =>
      button.addEventListener(type, () => button.classList.remove('press-depth'))
    );
  });
})();