(() => {
  const shell = document.getElementById("appShell");
  const mobileMenu = document.getElementById("mobileMenu");
  const collapse = document.getElementById("collapseSidebar");
  const scrim = document.getElementById("sidebarScrim");
  const closeMobileMenu = () => {
    shell?.classList.remove("mobile-nav-open");
    mobileMenu?.setAttribute("aria-expanded", "false");
    mobileMenu?.setAttribute("aria-label", "Open navigation");
  };
  if (shell && collapse) {
    try { if (localStorage.getItem("404:sidebar-collapsed") === "true") shell.classList.add("sidebar-collapsed"); } catch (_) { /* preference is optional */ }
    collapse.setAttribute("aria-expanded", String(!shell.classList.contains("sidebar-collapsed")));
    collapse.addEventListener("click", () => {
      const collapsed = shell.classList.toggle("sidebar-collapsed");
      collapse.setAttribute("aria-expanded", String(!collapsed));
      collapse.setAttribute("aria-label", collapsed ? "Expand sidebar" : "Collapse sidebar");
      try { localStorage.setItem("404:sidebar-collapsed", String(collapsed)); } catch (_) { /* preference is optional */ }
    });
  }
  mobileMenu?.addEventListener("click", () => {
    const opened = shell.classList.toggle("mobile-nav-open");
    mobileMenu.setAttribute("aria-expanded", String(opened));
    mobileMenu.setAttribute("aria-label", opened ? "Close navigation" : "Open navigation");
  });
  scrim?.addEventListener("click", closeMobileMenu);
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") closeMobileMenu(); });
  document.querySelectorAll(".side-nav a").forEach((link) => link.addEventListener("click", closeMobileMenu));

  const search = document.querySelector("[data-page-search]");
  const searchEmpty = document.getElementById("searchEmpty");
  const searchable = [...document.querySelectorAll(".searchable")];
  search?.addEventListener("input", () => {
    const query = search.value.trim().toLocaleLowerCase();
    let visible = 0;
    searchable.forEach((item) => {
      const match = !query || item.textContent.toLocaleLowerCase().includes(query);
      item.hidden = !match;
      if (match) visible += 1;
    });
    if (searchEmpty) searchEmpty.hidden = !query || visible > 0 || searchable.length === 0;
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
      event.preventDefault();
      search?.focus();
    }
  });

  document.querySelectorAll(".toast-close").forEach((button) => button.addEventListener("click", () => button.closest(".toast")?.remove()));
  document.querySelectorAll(".toast").forEach((toast) => {
    window.setTimeout(() => {
      toast.classList.add("is-leaving");
      window.setTimeout(() => toast.remove(), 180);
    }, 5600);
  });
  document.querySelectorAll("form[data-loading-form]").forEach((form) => form.addEventListener("submit", (event) => {
    if (form.dataset.submitting === "true") { event.preventDefault(); return; }
    form.dataset.submitting = "true";
    const submitter = event.submitter || form.querySelector("button[type=submit],button:not([type])");
    if (submitter && !submitter.disabled) {
      submitter.disabled = true;
      submitter.setAttribute("aria-busy", "true");
      submitter.dataset.originalText = submitter.textContent.trim();
      submitter.classList.add("is-loading");
      submitter.textContent = window.studentSurvivalMessage?.("loading") || "Saving…";
    }
  }));

  let logoClicks = 0;
  let logoTimer;
  const showEasterEgg = () => {
    logoClicks += 1;
    window.clearTimeout(logoTimer);
    if (logoClicks >= 4) {
      logoClicks = 0;
      const notice = document.createElement("div");
      notice.className = "toast-meme";
      notice.setAttribute("role", "status");
      notice.textContent = "404: Hidden achievement unlocked. You found the extra credit.";
      document.body.append(notice);
      window.setTimeout(() => notice.remove(), 3200);
    } else {
      logoTimer = window.setTimeout(() => { logoClicks = 0; }, 1300);
    }
  };
  document.querySelectorAll("[data-easter-egg]").forEach((mark) => {
    mark.addEventListener("click", (event) => { event.preventDefault(); event.stopPropagation(); showEasterEgg(); });
    mark.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); showEasterEgg(); }
    });
  });
})();
