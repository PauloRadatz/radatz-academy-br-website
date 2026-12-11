/* Radatz Academy BR — Design System v1.0 runtime enhancements */
(() => {
  const prefersReducedMotion =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // 1. Accessible FAQ accordion
  document.querySelectorAll(".faq-q").forEach((btn) => {
    btn.addEventListener("click", () => {
      const item = btn.closest(".faq-item");
      if (!item) return;
      const isOpen = item.classList.toggle("open");
      btn.setAttribute("aria-expanded", String(isOpen));
    });
  });

  // 2. Sticky header scroll state & mobile navigation drawer
  const header = document.querySelector(".site-header");
  const navToggle = document.querySelector(".nav-toggle");
  const mobileMenu = document.getElementById("mobile-menu");

  if (header) {
    const syncHeader = () => {
      header.classList.toggle("is-scrolled", window.scrollY > 18);
    };
    syncHeader();
    window.addEventListener("scroll", syncHeader, { passive: true });
  }

  if (navToggle && mobileMenu) {
    const closeMenu = () => {
      mobileMenu.classList.remove("is-open");
      navToggle.setAttribute("aria-expanded", "false");
    };

    navToggle.addEventListener("click", () => {
      const open = mobileMenu.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", String(open));
    });

    mobileMenu.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", closeMenu);
    });

    document.addEventListener("click", (event) => {
      if (
        mobileMenu.classList.contains("is-open") &&
        !mobileMenu.contains(event.target) &&
        !navToggle.contains(event.target)
      ) {
        closeMenu();
      }
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && mobileMenu.classList.contains("is-open")) {
        closeMenu();
        navToggle.focus();
      }
    });
  }

  // 3. Active section indicator in header nav
  const navLinks = [...document.querySelectorAll('.site-nav a[href^="#"]')];
  if (navLinks.length > 0 && "IntersectionObserver" in window) {
    const sectionToLink = new Map();
    navLinks.forEach((link) => {
      const id = link.getAttribute("href").slice(1);
      const sec = document.getElementById(id);
      if (sec) sectionToLink.set(sec, link);
    });

    if (sectionToLink.size > 0) {
      const navObserver = new IntersectionObserver(
        (entries) => {
          const visible = entries
            .filter((entry) => entry.isIntersecting)
            .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
          if (!visible) return;
          navLinks.forEach((l) => l.classList.remove("is-active"));
          const active = sectionToLink.get(visible.target);
          if (active) active.classList.add("is-active");
        },
        { rootMargin: "-22% 0px -62% 0px", threshold: 0 }
      );
      sectionToLink.forEach((_, sec) => navObserver.observe(sec));
    }
  }

  // 4. Flashlight radial glow pointer tracking
  if (!prefersReducedMotion) {
    document.querySelectorAll(".glow-card").forEach((card) => {
      card.addEventListener("pointermove", (event) => {
        const rect = card.getBoundingClientRect();
        card.style.setProperty("--mouse-x", `${event.clientX - rect.left}px`);
        card.style.setProperty("--mouse-y", `${event.clientY - rect.top}px`);
      });
    });
  }

  // 5. Progressive-enhancement scroll reveal (below-the-fold sections)
  if (!prefersReducedMotion && "IntersectionObserver" in window) {
    const candidates = [...document.querySelectorAll(".ra-reveal")];
    const fold = window.innerHeight * 0.96;
    const belowFold = [];

    candidates.forEach((el) => {
      if (el.getBoundingClientRect().top <= fold) {
        el.classList.add("is-visible");
      } else {
        belowFold.push(el);
      }
    });

    if (belowFold.length > 0) {
      document.documentElement.classList.add("ra-js");
      const revealObserver = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (!entry.isIntersecting && entry.boundingClientRect.top > window.innerHeight) {
              return;
            }
            entry.target.classList.add("is-visible");
            revealObserver.unobserve(entry.target);
          });
        },
        { rootMargin: "0px 0px -20px 0px", threshold: 0.01 }
      );
      belowFold.forEach((el) => revealObserver.observe(el));

      // Ensure anchor-jumped sections reveal immediately
      const revealTargetFromHash = () => {
        if (!window.location.hash) return;
        const target = document.querySelector(window.location.hash);
        if (target && target.classList.contains("ra-reveal")) {
          target.classList.add("is-visible");
          revealObserver.unobserve(target);
        }
      };
      window.addEventListener("hashchange", revealTargetFromHash);
      revealTargetFromHash();
    }
  }
})();
