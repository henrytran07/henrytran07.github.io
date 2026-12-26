(() => {
  const root = document.documentElement;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  const themeToggle = document.querySelector("[data-theme-toggle]");
  const themeMeta = document.querySelector('meta[name="theme-color"]');

  function applyTheme(theme, animate) {
    if (animate && !reducedMotion.matches) {
      root.classList.add("theme-transition");
      window.setTimeout(() => root.classList.remove("theme-transition"), 300);
    }
    root.dataset.theme = theme;
    if (themeMeta) themeMeta.content = theme === "dark" ? "#16181c" : "#f4f5f7";
    if (themeToggle) {
      themeToggle.setAttribute("aria-label", `Switch to ${theme === "dark" ? "light" : "dark"} theme`);
    }
  }

  applyTheme(root.dataset.theme === "light" ? "light" : "dark", false);

  if (themeToggle) {
    themeToggle.addEventListener("click", () => {
      const next = root.dataset.theme === "dark" ? "light" : "dark";
      applyTheme(next, true);
      try {
        localStorage.setItem("theme", next);
      } catch (error) {}
    });
  }

  const menuButton = document.querySelector("[data-menu-button]");
  const navList = document.getElementById("nav-list");

  function setMenu(open) {
    if (!menuButton || !navList) return;
    navList.classList.toggle("is-open", open);
    menuButton.setAttribute("aria-expanded", String(open));
    menuButton.setAttribute("aria-label", open ? "Close menu" : "Menu");
  }

  if (menuButton && navList) {
    menuButton.addEventListener("click", () => {
      setMenu(menuButton.getAttribute("aria-expanded") !== "true");
    });
    navList.addEventListener("click", (event) => {
      if (event.target.closest("a")) setMenu(false);
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && menuButton.getAttribute("aria-expanded") === "true") {
        setMenu(false);
        menuButton.focus();
      }
    });
    document.addEventListener("click", (event) => {
      if (!event.target.closest(".nav__bar")) setMenu(false);
    });
  }

  const spyLinks = new Map();
  document.querySelectorAll("[data-spy]").forEach((link) => spyLinks.set(link.dataset.spy, link));
  const sections = [...document.querySelectorAll("[data-section]")];

  if (sections.length && spyLinks.size) {
    const owner = (section) => {
      let index = sections.indexOf(section);
      while (index >= 0 && !spyLinks.has(sections[index].id)) index -= 1;
      return index >= 0 ? sections[index].id : null;
    };

    const setCurrent = (id) => {
      spyLinks.forEach((link, key) => {
        if (key === id) link.setAttribute("aria-current", "true");
        else link.removeAttribute("aria-current");
      });
    };

    const update = () => {
      const line = window.innerHeight * 0.35;
      let current = sections[0];
      sections.forEach((section) => {
        if (section.getBoundingClientRect().top <= line) current = section;
      });
      const atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
      setCurrent(owner(atBottom ? sections[sections.length - 1] : current));
    };

    let ticking = false;
    window.addEventListener("scroll", () => {
      if (ticking) return;
      ticking = true;
      window.requestAnimationFrame(() => {
        update();
        ticking = false;
      });
    }, { passive: true });
    window.addEventListener("resize", update);
    update();
  }

  const revealTargets = document.querySelectorAll("[data-reveal]");
  if (revealTargets.length && "IntersectionObserver" in window && !reducedMotion.matches) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.remove("reveal-pending");
        observer.unobserve(entry.target);
      });
    }, { rootMargin: "0px 0px -8% 0px" });

    revealTargets.forEach((target) => {
      if (target.getBoundingClientRect().top < window.innerHeight) return;
      target.classList.add("reveal-pending");
      window.requestAnimationFrame(() => target.classList.add("reveal-ready"));
      observer.observe(target);
    });
  }

  const filters = document.querySelector("[data-filters]");
  if (filters) {
    const cards = [...document.querySelectorAll("[data-project]")];
    const status = document.querySelector("[data-filter-status]");
    filters.addEventListener("click", (event) => {
      const button = event.target.closest("[data-filter]");
      if (!button) return;
      const value = button.dataset.filter;
      filters.querySelectorAll("[data-filter]").forEach((other) => {
        other.setAttribute("aria-pressed", String(other === button));
      });
      let shown = 0;
      cards.forEach((card) => {
        const match = value === "all" || card.dataset.categories.split(" ").includes(value);
        card.hidden = !match;
        if (match) shown += 1;
      });
      if (status) status.textContent = `Showing ${shown} of ${cards.length} projects`;
    });
  }

  const board = document.querySelector("[data-board]");
  if (board && Number(board.dataset.total) > Number(board.dataset.top)) {
    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "board-toggle";
    toggle.setAttribute("aria-controls", board.id);
    const sync = () => {
      const collapsed = board.classList.contains("is-collapsed");
      toggle.textContent = collapsed ? `Show all ${board.dataset.total} teams` : `Show top ${board.dataset.top}`;
      toggle.setAttribute("aria-expanded", String(!collapsed));
    };
    board.classList.add("is-collapsed");
    toggle.addEventListener("click", () => {
      board.classList.toggle("is-collapsed");
      if (board.classList.contains("is-collapsed")) board.scrollTop = 0;
      sync();
    });
    sync();
    board.after(toggle);
  }

  const chart = document.querySelector("[data-chart]");
  if (chart) {
    const tooltip = chart.querySelector("[data-chart-tooltip]");
    const svg = chart.querySelector("svg");
    const viewWidth = svg.viewBox.baseVal.width;
    chart.querySelectorAll("[data-bin]").forEach((bin) => {
      const title = bin.querySelector("title");
      if (title) title.remove();
      bin.addEventListener("pointerenter", () => {
        const scale = svg.getBoundingClientRect().width / viewWidth;
        const count = Number(bin.dataset.count);
        tooltip.replaceChildren();
        const strong = document.createElement("strong");
        strong.textContent = `${count} ${count === 1 ? "team" : "teams"}`;
        const range = document.createElement("span");
        range.textContent = bin.dataset.label;
        tooltip.append(strong, range);
        tooltip.style.left = `${Number(bin.dataset.x) * scale}px`;
        tooltip.style.top = `${Number(bin.dataset.y) * scale}px`;
        tooltip.hidden = false;
      });
      bin.addEventListener("pointerleave", () => {
        tooltip.hidden = true;
      });
    });
  }
})();
