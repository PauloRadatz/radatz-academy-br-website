// Radatz Academy BR — Design System v1.0 Visual Showcase Runtime
(() => {
  const prefersReducedMotion =
    window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // 1. Scroll-triggered animations (Gemini + Digital Architect pattern)
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        const el = entry.target;
        if (el.classList.contains('animate-on-scroll')) {
          el.classList.add('animate');
        }
        if (el.classList.contains('reveal')) {
          el.classList.add('active');
        }
        if (
          el.classList.contains('text-reveal-wrapper') ||
          el.querySelectorAll('.text-reveal-wrapper').length > 0
        ) {
          el.classList.add('reveal-active');
        }
        observer.unobserve(el);
      });
    },
    { threshold: 0.01, rootMargin: '0px 0px -20px 0px' }
  );

  document
    .querySelectorAll('.animate-on-scroll, .reveal, #hero-title, [data-text-reveal]')
    .forEach((el) => observer.observe(el));

  window.addEventListener('load', () => {
    const heroTitle = document.getElementById('hero-title');
    if (heroTitle) heroTitle.classList.add('reveal-active');
  });

  // 2. Flashlight / Glow pointer tracking
  if (!prefersReducedMotion) {
    document.querySelectorAll('.glow-card, .flashlight-card').forEach((card) => {
      card.addEventListener('pointermove', (event) => {
        const rect = card.getBoundingClientRect();
        card.style.setProperty('--mouse-x', `${event.clientX - rect.left}px`);
        card.style.setProperty('--mouse-y', `${event.clientY - rect.top}px`);
      });
    });
  }

  // 3. Demo Modal interaction (click trigger, close button, backdrop, Escape)
  const modal = document.getElementById('ra-demo-modal');
  const openBtn = document.getElementById('ra-open-modal');
  const closeBtns = document.querySelectorAll('[data-close-modal]');

  const setModalOpen = (isOpen) => {
    if (!modal) return;
    modal.classList.toggle('is-open', isOpen);
    modal.setAttribute('aria-hidden', String(!isOpen));
    document.body.style.overflow = isOpen ? 'hidden' : '';
    if (isOpen) {
      const firstClose = modal.querySelector('[data-close-modal]');
      if (firstClose) firstClose.focus();
    } else if (openBtn) {
      openBtn.focus();
    }
  };

  if (openBtn) {
    openBtn.addEventListener('click', () => setModalOpen(true));
  }
  closeBtns.forEach((btn) =>
    btn.addEventListener('click', () => setModalOpen(false))
  );
  if (modal) {
    modal.addEventListener('click', (event) => {
      if (event.target === modal) setModalOpen(false);
    });
  }
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && modal && modal.classList.contains('is-open')) {
      setModalOpen(false);
    }
  });

  // 4. Demo FAQ accordion
  document.querySelectorAll('.ra-faq-q').forEach((btn) => {
    btn.addEventListener('click', () => {
      const item = btn.closest('.ra-faq-item');
      if (!item) return;
      const expanded = item.classList.toggle('open');
      btn.setAttribute('aria-expanded', String(expanded));
    });
  });

  // 5. Click-to-copy hex tokens in the Color System
  document.querySelectorAll('[data-copy-hex]').forEach((swatch) => {
    swatch.addEventListener('click', async () => {
      const hex = swatch.getAttribute('data-copy-hex');
      const badge = swatch.querySelector('[data-copy-feedback]');
      try {
        if (navigator.clipboard && hex) {
          await navigator.clipboard.writeText(hex);
        }
        if (badge) {
          const orig = badge.textContent;
          badge.textContent = 'COPIADO!';
          setTimeout(() => {
            badge.textContent = orig;
          }, 1200);
        }
      } catch {
        // Ignore clipboard denial on file:// origins
      }
    });
  });
})();
