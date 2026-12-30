/* DripLab v2 — Multi-User Personal AI Wardrobe & Outfit Studio */

(() => {
  const CATEGORY_ORDER = ["Top Wear", "Bottom Wear", "Shoes", "Accessories"];
  const CATEGORY_TO_SLOT = {
    "Top Wear": "top",
    "Bottom Wear": "bottom",
    Shoes: "shoes",
    Accessories: "accessory",
  };
  const SLOT_TO_CATEGORY = {
    top: "Top Wear",
    bottom: "Bottom Wear",
    shoes: "Shoes",
    accessory: "Accessories",
  };

  const COLOR_SWATCHES = {
    white: "#FFFFFF",
    "off-white": "#F4F2EB",
    cream: "#F2E9D8",
    ivory: "#F7F3E8",
    black: "#15171C",
    charcoal: "#2F343F",
    gray: "#8D93A0",
    grey: "#8D93A0",
    silver: "#C2C7D0",
    cobalt: "#1A4CE0",
    "cobalt blue": "#1A4CE0",
    blue: "#3464C9",
    navy: "#1F2E4D",
    indigo: "#2E405C",
    sand: "#C8B99E",
    beige: "#D8C8AE",
    khaki: "#BAA887",
    tan: "#C19B72",
    camel: "#B88A5A",
    olive: "#5F6644",
    green: "#2F6F4E",
    brown: "#6E4F3A",
    burgundy: "#6D2333",
    red: "#B83232",
    denim: "#354E72",
  };

  const state = {
    user: null,
    envStatus: {
      gemini_configured: false,
      tryon_configured: false,
      rembg_available: false,
    },
    allItems: [],
    filteredItems: [],
    savedOutfits: [],
    activeTab: "wardrobe",
    filterCategory: "All",
    searchQuery: "",
    anchorCategoryFilter: "All",
    selectedAnchorId: null,
    studioCategory: "Top Wear",
    studioMode: "lookbook",
    outfit: { top: null, bottom: null, shoes: null, accessory: null },
    uploadMode: "upload",
    confirmDeleteId: null,
    confirmDeleteTimer: null,
  };

  const $ = (id) => document.getElementById(id);

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function swatchHex(colorName) {
    const key = (colorName || "").trim().toLowerCase();
    if (COLOR_SWATCHES[key]) return COLOR_SWATCHES[key];
    for (const [name, hex] of Object.entries(COLOR_SWATCHES)) {
      if (key.includes(name)) return hex;
    }
    return "#B9BCC4";
  }

  function showToast(message, isError = false) {
    const container = $("toast-container");
    const el = document.createElement("div");
    el.className = `toast${isError ? " error" : ""}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => el.remove(), 3600);
  }

  async function apiFetch(url, options = {}) {
    const res = await fetch(url, {
      credentials: "same-origin",
      ...options,
    });
    let data = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }
    if (!res.ok) {
      if (res.status === 401 && !url.startsWith("/api/auth/")) {
        showAuthScreen();
      }
      throw new Error(data?.detail || `Request failed (${res.status})`);
    }
    return data;
  }

  function getItem(id) {
    if (!id) return null;
    return state.allItems.find((i) => i.id === id) || null;
  }

  // -------------------------------------------------------------------------
  // Auth Screen & Session
  // -------------------------------------------------------------------------

  function switchAuthMode(mode) {
    const isLogin = mode === "login";
    $("auth-tab-login").classList.toggle("active", isLogin);
    $("auth-tab-login").setAttribute("aria-selected", String(isLogin));
    $("auth-tab-register").classList.toggle("active", !isLogin);
    $("auth-tab-register").setAttribute("aria-selected", String(!isLogin));
    $("login-form").classList.toggle("hidden", !isLogin);
    $("register-form").classList.toggle("hidden", isLogin);
    $("login-error").classList.add("hidden");
    $("register-error").classList.add("hidden");
  }

  function showAuthScreen() {
    state.user = null;
    state.allItems = [];
    state.filteredItems = [];
    state.savedOutfits = [];
    state.selectedAnchorId = null;
    state.outfit = { top: null, bottom: null, shoes: null, accessory: null };
    $("app-shell").classList.add("hidden");
    $("auth-screen").classList.remove("hidden");
  }

  async function enterApp(user, statusObj) {
    state.user = user;
    if (statusObj) state.envStatus = statusObj;

    $("user-name").textContent = user.name;
    $("user-avatar").textContent = (user.name || "U").trim().charAt(0).toUpperCase();

    applyEnvStatusUI();

    $("auth-screen").classList.add("hidden");
    $("app-shell").classList.remove("hidden");
    $("stylist-results-wrap").classList.add("hidden");

    await loadAllItems();
    await loadSavedOutfits();
    switchTab("wardrobe");
  }

  function applyEnvStatusUI() {
    const badge = $("stylist-engine-badge");
    const notice = $("gemini-config-notice");
    if (state.envStatus.gemini_configured) {
      badge.textContent = "Gemini AI Connected";
      badge.classList.add("live");
      notice.classList.add("hidden");
    } else {
      badge.textContent = "Rule-Based Mode";
      badge.classList.remove("live");
      notice.classList.remove("hidden");
    }

    const rembgHint = $("rembg-status-hint");
    rembgHint.textContent = state.envStatus.rembg_available
      ? "(ready)"
      : "(install rembg[cpu] to enable)";
  }

  async function handleLoginSubmit(e) {
    e.preventDefault();
    const errBox = $("login-error");
    errBox.classList.add("hidden");
    const btn = $("login-submit-btn");
    btn.disabled = true;
    btn.textContent = "Signing in...";

    try {
      const data = await apiFetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: $("login-email").value.trim(),
          password: $("login-password").value,
        }),
      });
      $("login-form").reset();
      await enterApp(data.user, data.status);
      showToast(`Welcome back, ${data.user.name}`);
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    } finally {
      btn.disabled = false;
      btn.textContent = "Sign In";
    }
  }

  async function handleRegisterSubmit(e) {
    e.preventDefault();
    const errBox = $("register-error");
    errBox.classList.add("hidden");
    const btn = $("register-submit-btn");
    btn.disabled = true;
    btn.textContent = "Creating account...";

    try {
      const data = await apiFetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: $("reg-name").value.trim(),
          email: $("reg-email").value.trim(),
          password: $("reg-password").value,
          load_samples: $("reg-load-samples").checked,
        }),
      });
      $("register-form").reset();
      await enterApp(data.user, data.status);
      showToast(`Private closet created for ${data.user.name}`);
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    } finally {
      btn.disabled = false;
      btn.textContent = "Create Private Closet";
    }
  }

  async function handleLogout() {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } catch {
      // ignore
    }
    showAuthScreen();
    switchAuthMode("login");
    showToast("Signed out");
  }

  // -------------------------------------------------------------------------
  // Navigation / Tabs
  // -------------------------------------------------------------------------

  function switchTab(tabName) {
    state.activeTab = tabName;
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      const active = btn.dataset.tab === tabName;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    document.querySelectorAll(".view").forEach((view) => {
      view.classList.toggle("active", view.id === `view-${tabName}`);
    });
    if (tabName === "stylist") {
      renderAnchorPicker();
    } else if (tabName === "studio") {
      renderStudioPicker();
      renderStudioStage();
      renderSavedOutfits();
    }
  }

  // -------------------------------------------------------------------------
  // Data Loading
  // -------------------------------------------------------------------------

  async function loadAllItems() {
    state.allItems = await apiFetch("/api/items");

    // Revalidate selections
    if (state.selectedAnchorId && !getItem(state.selectedAnchorId)) {
      state.selectedAnchorId = null;
    }
    for (const slot of Object.keys(state.outfit)) {
      if (state.outfit[slot] && !getItem(state.outfit[slot])) {
        state.outfit[slot] = null;
      }
    }
    if (!state.selectedAnchorId && state.allItems.length > 0) {
      state.selectedAnchorId = state.allItems[0].id;
    }

    updateCounts();
    await loadFilteredItems();
    renderAnchorPicker();
    renderStudioPicker();
    renderStudioStage();
  }

  async function loadFilteredItems() {
    const params = new URLSearchParams();
    if (state.filterCategory !== "All") params.set("category", state.filterCategory);
    if (state.searchQuery.trim()) params.set("search", state.searchQuery.trim());
    const qs = params.toString();
    state.filteredItems = await apiFetch(`/api/items${qs ? `?${qs}` : ""}`);
    renderWardrobeGrid();
  }

  async function loadSavedOutfits() {
    state.savedOutfits = await apiFetch("/api/outfits");
    renderSavedOutfits();
  }

  function updateCounts() {
    const counts = {
      all: state.allItems.length,
      "Top Wear": 0,
      "Bottom Wear": 0,
      Shoes: 0,
      Accessories: 0,
    };
    state.allItems.forEach((i) => {
      if (counts[i.category] !== undefined) counts[i.category] += 1;
    });
    $("nav-wardrobe-count").textContent = counts.all;
    $("count-all").textContent = counts.all;
    $("count-top").textContent = counts["Top Wear"];
    $("count-bottom").textContent = counts["Bottom Wear"];
    $("count-shoes").textContent = counts.Shoes;
    $("count-accessories").textContent = counts.Accessories;
  }

  async function handleSeedSamples() {
    try {
      const data = await apiFetch("/api/items/seed", { method: "POST" });
      showToast(`Sample wardrobe loaded (${data.total_items} items in your closet)`);
      await loadAllItems();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  // -------------------------------------------------------------------------
  // Tab 1: My Wardrobe
  // -------------------------------------------------------------------------

  function renderWardrobeGrid() {
    const grid = $("wardrobe-grid");
    const empty = $("wardrobe-empty");

    if (state.filteredItems.length === 0) {
      grid.innerHTML = "";
      const hasFilters = state.filterCategory !== "All" || state.searchQuery.trim() !== "";
      $("empty-wardrobe-title").textContent = hasFilters
        ? "No matching pieces found."
        : "Your private closet is empty.";
      $("empty-wardrobe-text").textContent = hasFilters
        ? "Try clearing your category filter or search query."
        : "Upload your own clothing photos or load 12 curated sample items across all 4 categories.";
      $("clear-filters-btn").classList.toggle("hidden", !hasFilters);
      $("empty-seed-btn").classList.toggle("hidden", hasFilters);
      empty.classList.remove("hidden");
      return;
    }

    empty.classList.add("hidden");
    grid.innerHTML = state.filteredItems
      .map((item) => {
        const tags = (item.styles || "")
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean)
          .slice(0, 4);
        const isConfirming = state.confirmDeleteId === item.id;
        return `
          <article class="item-card" data-id="${item.id}">
            <div class="item-media">
              <span class="category-badge">${escapeHtml(item.category)}</span>
              <img src="${escapeHtml(item.image_url)}" alt="${escapeHtml(item.name)}" loading="lazy" />
            </div>
            <div class="item-body">
              <h3 class="item-title">${escapeHtml(item.name)}</h3>
              <div class="item-meta">
                <span class="color-swatch" style="background:${swatchHex(item.color)}"></span>
                <span>${escapeHtml(item.color)}</span>
              </div>
              ${
                tags.length
                  ? `<div class="style-tags">${tags
                      .map((t) => `<span class="style-tag">${escapeHtml(t)}</span>`)
                      .join("")}</div>`
                  : ""
              }
              <div class="item-footer">
                <button type="button" class="card-try-btn" data-try-id="${item.id}">
                  Add to Studio &rarr;
                </button>
                <button
                  type="button"
                  class="card-delete-btn${isConfirming ? " confirming" : ""}"
                  data-delete-id="${item.id}"
                >
                  ${isConfirming ? "Confirm" : "Delete"}
                </button>
              </div>
            </div>
          </article>
        `;
      })
      .join("");
  }

  async function handleDeleteItem(id) {
    if (state.confirmDeleteId !== id) {
      state.confirmDeleteId = id;
      renderWardrobeGrid();
      clearTimeout(state.confirmDeleteTimer);
      state.confirmDeleteTimer = setTimeout(() => {
        state.confirmDeleteId = null;
        renderWardrobeGrid();
      }, 3200);
      return;
    }

    clearTimeout(state.confirmDeleteTimer);
    state.confirmDeleteId = null;

    try {
      await apiFetch(`/api/items/${id}`, { method: "DELETE" });
      showToast("Item removed from closet");
      await loadAllItems();
      await loadSavedOutfits();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function addItemToStudio(itemId) {
    const item = getItem(itemId);
    if (!item) return;
    const slot = CATEGORY_TO_SLOT[item.category];
    if (slot) {
      state.outfit[slot] = item.id;
      state.studioCategory = item.category;
    }
    switchTab("studio");
  }

  // -------------------------------------------------------------------------
  // Add Item Modal
  // -------------------------------------------------------------------------

  function setUploadMode(mode) {
    state.uploadMode = mode;
    document.querySelectorAll(".source-btn[data-source]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.source === mode);
    });
    $("source-upload-panel").classList.toggle("hidden", mode !== "upload");
    $("source-url-panel").classList.toggle("hidden", mode !== "url");
  }

  function resetAddModal() {
    $("add-item-form").reset();
    $("add-form-error").classList.add("hidden");
    $("upload-preview-img").classList.add("hidden");
    $("upload-preview-img").src = "";
    $("upload-placeholder").classList.remove("hidden");
    document.querySelectorAll("#style-quick-chips .quick-chip, #color-quick-chips .quick-chip").forEach((c) => {
      c.classList.remove("active");
    });
    setUploadMode("upload");
  }

  function openAddModal() {
    resetAddModal();
    $("add-modal").classList.remove("hidden");
    setTimeout(() => $("item-name-input").focus(), 40);
  }

  function closeAddModal() {
    $("add-modal").classList.add("hidden");
  }

  function showFilePreview(file) {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (e) => {
      $("upload-preview-img").src = e.target.result;
      $("upload-preview-img").classList.remove("hidden");
      $("upload-placeholder").classList.add("hidden");
    };
    reader.readAsDataURL(file);
  }

  async function handleAddItemSubmit(e) {
    e.preventDefault();
    const errBox = $("add-form-error");
    errBox.classList.add("hidden");

    const name = $("item-name-input").value.trim();
    const category = $("item-category-input").value;
    const color = $("item-color-input").value.trim();
    const styles = $("item-styles-input").value.trim();
    const fileInput = $("item-file-input");
    const urlInput = $("item-url-input");

    const formData = new FormData();
    formData.append("name", name);
    formData.append("category", category);
    formData.append("color", color);
    formData.append("styles", styles);

    if (state.uploadMode === "upload") {
      if (!fileInput.files || !fileInput.files[0]) {
        errBox.textContent = "Please choose an image file or switch to Paste URL.";
        errBox.classList.remove("hidden");
        return;
      }
      formData.append("image_file", fileInput.files[0]);
      formData.append("remove_bg", String($("remove-bg-checkbox").checked));
    } else {
      const urlVal = urlInput.value.trim();
      if (!urlVal) {
        errBox.textContent = "Please paste a valid image URL.";
        errBox.classList.remove("hidden");
        return;
      }
      formData.append("image_url", urlVal);
    }

    const submitBtn = $("submit-item-btn");
    submitBtn.disabled = true;
    submitBtn.textContent = "Saving...";

    try {
      const created = await apiFetch("/api/items", { method: "POST", body: formData });
      closeAddModal();
      showToast(created.notice ? created.notice : `Added "${name}" to your wardrobe`);
      await loadAllItems();
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Save to Wardrobe";
    }
  }

  // -------------------------------------------------------------------------
  // Tab 2: AI Stylist
  // -------------------------------------------------------------------------

  function renderAnchorPicker() {
    const grid = $("anchor-picker-grid");
    const anchorItem = getItem(state.selectedAnchorId);
    $("anchor-summary-name").textContent = anchorItem ? anchorItem.name : "None selected";

    const list =
      state.anchorCategoryFilter === "All"
        ? state.allItems
        : state.allItems.filter((i) => i.category === state.anchorCategoryFilter);

    if (list.length === 0) {
      grid.innerHTML = `<p class="muted-note">No items in this view. Add garments or load the sample wardrobe in My Wardrobe.</p>`;
      return;
    }

    grid.innerHTML = list
      .map((item) => {
        const selected = item.id === state.selectedAnchorId;
        return `
          <button type="button" class="anchor-card${selected ? " selected" : ""}" data-anchor-id="${item.id}">
            <span class="anchor-check" aria-hidden="true">
              <svg width="12" height="12" viewBox="0 0 13 13" fill="none">
                <path d="M2.5 6.8L5.3 9.5L10.5 3.8" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </span>
            <div class="anchor-thumb">
              <img src="${escapeHtml(item.image_url)}" alt="${escapeHtml(item.name)}" />
            </div>
            <div class="anchor-name">${escapeHtml(item.name)}</div>
            <div class="anchor-meta">${escapeHtml(item.category)} &middot; ${escapeHtml(item.color)}</div>
          </button>
        `;
      })
      .join("");
  }

  async function handleSuggestOutfits() {
    const errBox = $("stylist-error");
    errBox.classList.add("hidden");

    if (!state.selectedAnchorId) {
      errBox.textContent = "Select one anchor item above before asking the stylist.";
      errBox.classList.remove("hidden");
      return;
    }

    const occasion = $("occasion-input").value.trim() || "Everyday";
    const btn = $("suggest-btn");
    btn.disabled = true;
    btn.textContent = "Styling...";

    try {
      const data = await apiFetch("/api/stylist/suggest", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          occasion,
          anchor_item_id: state.selectedAnchorId,
        }),
      });

      if (data.notice) {
        $("gemini-notice-text").textContent = data.notice;
        $("gemini-config-notice").classList.remove("hidden");
      } else if (data.engine === "gemini") {
        $("gemini-config-notice").classList.add("hidden");
      }

      renderSuggestions(data);
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    } finally {
      btn.disabled = false;
      btn.textContent = "Suggest 3 Outfits";
    }
  }

  function renderMiniCell(item, label) {
    if (!item) {
      return `
        <div class="outfit-mini-cell">
          <div class="outfit-mini-empty">No ${escapeHtml(label)}</div>
          <span>${escapeHtml(label)}</span>
        </div>
      `;
    }
    return `
      <div class="outfit-mini-cell">
        <img src="${escapeHtml(item.image_url)}" alt="${escapeHtml(item.name)}" />
        <span>${escapeHtml(label)}</span>
      </div>
    `;
  }

  function renderSuggestions(data) {
    const wrap = $("stylist-results-wrap");
    const grid = $("stylist-results-grid");
    const engineText = data.engine === "gemini" ? "Gemini AI" : "Occasion Rule Scorer";
    $("results-subtitle").textContent = `${engineText} · Built around ${data.anchor.name} for "${data.occasion}".`;

    grid.innerHTML = data.suggestions
      .map((s) => {
        const rows = [
          s.top ? `<li><strong>Top</strong> ${escapeHtml(s.top.name)}</li>` : "",
          s.bottom ? `<li><strong>Bottom</strong> ${escapeHtml(s.bottom.name)}</li>` : "",
          s.shoes ? `<li><strong>Shoes</strong> ${escapeHtml(s.shoes.name)}</li>` : "",
          s.accessory ? `<li><strong>Extra</strong> ${escapeHtml(s.accessory.name)}</li>` : "",
        ].join("");

        return `
          <article class="outfit-card">
            <div class="outfit-card-top">
              <span class="outfit-label-chip">${escapeHtml(s.label)}</span>
              <span class="fit-score-pill">${escapeHtml(s.occasion_score)} / 100 fit</span>
            </div>
            <div class="outfit-grid-2x2">
              ${renderMiniCell(s.top, "Top")}
              ${renderMiniCell(s.bottom, "Bottom")}
              ${renderMiniCell(s.shoes, "Shoes")}
              ${renderMiniCell(s.accessory, "Accessory")}
            </div>
            <ul class="outfit-piece-list">${rows}</ul>
            <p class="outfit-explanation">${escapeHtml(s.explanation)}</p>
            <button
              type="button"
              class="btn btn-dark"
              data-open-studio-top="${s.top?.id ?? ""}"
              data-open-studio-bottom="${s.bottom?.id ?? ""}"
              data-open-studio-shoes="${s.shoes?.id ?? ""}"
              data-open-studio-acc="${s.accessory?.id ?? ""}"
              data-open-studio-occasion="${escapeHtml(s.occasion)}"
            >
              Open in Outfit Studio
            </button>
          </article>
        `;
      })
      .join("");

    wrap.classList.remove("hidden");
    wrap.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  // -------------------------------------------------------------------------
  // Tab 3: Outfit Studio (Flat-Lay + Virtual Try-On)
  // -------------------------------------------------------------------------

  function setStudioMode(mode) {
    state.studioMode = mode;
    const isLookbook = mode === "lookbook";
    $("mode-lookbook-btn").classList.toggle("active", isLookbook);
    $("mode-lookbook-btn").setAttribute("aria-selected", String(isLookbook));
    $("mode-tryon-btn").classList.toggle("active", !isLookbook);
    $("mode-tryon-btn").setAttribute("aria-selected", String(!isLookbook));
    $("studio-lookbook-view").classList.toggle("hidden", !isLookbook);
    $("studio-tryon-view").classList.toggle("hidden", isLookbook);
    if (!isLookbook) renderTryOnStrip();
  }

  function renderStudioPicker() {
    document.querySelectorAll(".picker-tab").forEach((tab) => {
      tab.classList.toggle("active", tab.dataset.studioCat === state.studioCategory);
    });
    const list = state.allItems.filter((i) => i.category === state.studioCategory);
    const activeSlot = CATEGORY_TO_SLOT[state.studioCategory];
    const activeId = state.outfit[activeSlot];

    $("studio-picker-list").innerHTML = list.length
      ? list
          .map((item) => {
            const selected = item.id === activeId;
            return `
              <button type="button" class="mini-garment-btn${selected ? " selected" : ""}" data-studio-pick-id="${item.id}">
                <div class="mini-garment-thumb">
                  <img src="${escapeHtml(item.image_url)}" alt="${escapeHtml(item.name)}" />
                </div>
                <div class="mini-garment-info">
                  <div class="mini-garment-name">${escapeHtml(item.name)}</div>
                  <div class="mini-garment-color">${escapeHtml(item.color)}</div>
                </div>
              </button>
            `;
          })
          .join("")
      : `<p class="muted-note">No ${escapeHtml(state.studioCategory)} items yet. Add one in My Wardrobe.</p>`;
  }

  function renderFlatLaySlot(elId, slotKey, kicker) {
    const el = $(elId);
    const item = getItem(state.outfit[slotKey]);
    if (!item) {
      el.classList.add("empty");
      el.innerHTML = `
        <div class="slot-head">
          <span class="slot-kicker">${escapeHtml(kicker)}</span>
        </div>
        <div class="slot-media">
          <p class="slot-empty-msg">Pick ${escapeHtml(kicker.toLowerCase())} from the sidebar</p>
        </div>
      `;
      return;
    }

    el.classList.remove("empty");
    el.innerHTML = `
      <div class="slot-head">
        <span class="slot-kicker">${escapeHtml(kicker)}</span>
        <button type="button" class="slot-remove-btn" data-clear-slot="${slotKey}" title="Remove ${escapeHtml(kicker)}">&times;</button>
      </div>
      <div class="slot-media">
        <img src="${escapeHtml(item.image_url)}" alt="${escapeHtml(item.name)}" />
      </div>
      <div class="slot-footer">
        <span class="slot-name">${escapeHtml(item.name)}</span>
        <span class="slot-color">${escapeHtml(item.color)}</span>
      </div>
    `;
  }

  function renderStudioStage() {
    renderFlatLaySlot("slot-top", "top", "Top Wear");
    renderFlatLaySlot("slot-bottom", "bottom", "Bottom Wear");
    renderFlatLaySlot("slot-shoes", "shoes", "Shoes");
    renderFlatLaySlot("slot-accessory", "accessory", "Accessory");

    const activeCount = Object.values(state.outfit).filter((id) => getItem(id)).length;
    $("stage-piece-count").textContent = `${activeCount} / 4 pieces`;
    $("stage-look-caption").textContent =
      activeCount > 0
        ? "Clean editorial flat-lay — click any item on the left to swap"
        : "Select pieces from the left panel to compose a look";

    if (state.studioMode === "tryon") {
      renderTryOnStrip();
    }
  }

  function renderTryOnStrip() {
    const strip = $("tryon-selected-strip");
    const items = [
      getItem(state.outfit.top),
      getItem(state.outfit.bottom),
      getItem(state.outfit.shoes),
      getItem(state.outfit.accessory),
    ].filter(Boolean);

    strip.innerHTML = items.length
      ? items
          .map(
            (item) => `
              <span class="tryon-chip-thumb">
                <img src="${escapeHtml(item.image_url)}" alt="" />
                ${escapeHtml(item.name)}
              </span>
            `
          )
          .join("")
      : `<span class="muted-note">No items selected yet — add pieces from the left sidebar.</span>`;
  }

  async function handleGenerateTryOn() {
    const statusBox = $("tryon-status-box");
    const btn = $("generate-tryon-btn");
    const resultImg = $("tryon-result-img");
    statusBox.classList.add("hidden");
    resultImg.classList.add("hidden");

    btn.disabled = true;
    btn.textContent = "Preparing Try-On...";

    try {
      const data = await apiFetch("/api/tryon", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          top_id: state.outfit.top,
          bottom_id: state.outfit.bottom,
          shoes_id: state.outfit.shoes,
          accessory_id: state.outfit.accessory,
        }),
      });

      if (data.result_image_url) {
        resultImg.src = data.result_image_url;
        resultImg.classList.remove("hidden");
        $("tryon-placeholder").classList.add("hidden");
      } else {
        statusBox.textContent = data.message;
        statusBox.classList.remove("hidden");
      }
    } catch (err) {
      statusBox.textContent = err.message;
      statusBox.classList.remove("hidden");
    } finally {
      btn.disabled = false;
      btn.textContent = "Generate Realistic Try-On";
    }
  }

  function randomizeOutfit() {
    CATEGORY_ORDER.forEach((cat) => {
      const slot = CATEGORY_TO_SLOT[cat];
      const pool = state.allItems.filter((i) => i.category === cat);
      if (pool.length === 0) {
        state.outfit[slot] = null;
        return;
      }
      const others = pool.length > 1 ? pool.filter((p) => p.id !== state.outfit[slot]) : pool;
      state.outfit[slot] = others[Math.floor(Math.random() * others.length)].id;
    });
    renderStudioPicker();
    renderStudioStage();
  }

  async function handleSaveLookSubmit(e) {
    e.preventDefault();
    const count = Object.values(state.outfit).filter(Boolean).length;
    if (count < 2) {
      showToast("Select at least two pieces before saving a look.", true);
      return;
    }

    try {
      await apiFetch("/api/outfits", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          top_id: state.outfit.top,
          bottom_id: state.outfit.bottom,
          shoes_id: state.outfit.shoes,
          accessory_id: state.outfit.accessory,
          occasion: $("save-occasion").value.trim() || "Everyday",
          note: $("save-note").value.trim(),
        }),
      });
      $("save-look-form").classList.add("hidden");
      $("save-note").value = "";
      showToast("Look saved to your private closet");
      await loadSavedOutfits();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function renderSavedOutfits() {
    const grid = $("saved-looks-grid");
    const empty = $("saved-looks-empty");
    $("saved-looks-count").textContent = state.savedOutfits.length;

    if (state.savedOutfits.length === 0) {
      grid.innerHTML = "";
      empty.classList.remove("hidden");
      return;
    }

    empty.classList.add("hidden");
    grid.innerHTML = state.savedOutfits
      .map((look) => {
        const thumbs = [
          { url: look.top_image_url, label: "Top" },
          { url: look.bottom_image_url, label: "Bottom" },
          { url: look.shoes_image_url, label: "Shoes" },
          { url: look.accessory_image_url, label: "Extra" },
        ]
          .map((t) =>
            t.url
              ? `<img src="${escapeHtml(t.url)}" alt="${t.label}" />`
              : `<div class="saved-thumb-empty">${t.label}</div>`
          )
          .join("");

        const names = [look.top_name, look.bottom_name, look.shoes_name, look.accessory_name]
          .filter(Boolean)
          .join(" · ");

        return `
          <article class="saved-look-card">
            <div class="saved-look-thumbs">${thumbs}</div>
            <div class="saved-look-meta">
              <span class="saved-occasion">${escapeHtml(look.occasion || "Everyday")}</span>
              <div class="saved-look-actions">
                <button
                  type="button"
                  class="link-btn"
                  data-load-look='${escapeHtml(
                    JSON.stringify({
                      top: look.top_id,
                      bottom: look.bottom_id,
                      shoes: look.shoes_id,
                      accessory: look.accessory_id,
                    })
                  )}'
                >
                  Load
                </button>
                <button type="button" class="link-btn danger-link" data-delete-look="${look.id}">
                  Remove
                </button>
              </div>
            </div>
            <p class="saved-look-title">${escapeHtml(names || "Saved Outfit")}</p>
            ${look.note ? `<p class="saved-look-note">${escapeHtml(look.note)}</p>` : ""}
          </article>
        `;
      })
      .join("");
  }

  // -------------------------------------------------------------------------
  // Events
  // -------------------------------------------------------------------------

  function bindEvents() {
    // Auth
    $("auth-tab-login").addEventListener("click", () => switchAuthMode("login"));
    $("auth-tab-register").addEventListener("click", () => switchAuthMode("register"));
    $("login-form").addEventListener("submit", handleLoginSubmit);
    $("register-form").addEventListener("submit", handleRegisterSubmit);
    $("logout-btn").addEventListener("click", handleLogout);

    // Header Tabs
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });
    $("brand-home").addEventListener("click", (e) => {
      e.preventDefault();
      switchTab("wardrobe");
    });

    // Wardrobe Controls
    $("open-add-modal-btn").addEventListener("click", openAddModal);
    $("empty-add-btn").addEventListener("click", openAddModal);
    $("load-samples-btn").addEventListener("click", handleSeedSamples);
    $("empty-seed-btn").addEventListener("click", handleSeedSamples);

    document.querySelectorAll(".filter-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.filterCategory = pill.dataset.category;
        document.querySelectorAll(".filter-pill").forEach((p) => p.classList.remove("active"));
        pill.classList.add("active");
        loadFilteredItems();
      });
    });

    let searchTimer = null;
    $("wardrobe-search").addEventListener("input", (e) => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        state.searchQuery = e.target.value;
        loadFilteredItems();
      }, 150);
    });

    $("clear-filters-btn").addEventListener("click", () => {
      state.filterCategory = "All";
      state.searchQuery = "";
      $("wardrobe-search").value = "";
      document.querySelectorAll(".filter-pill").forEach((p) => {
        p.classList.toggle("active", p.dataset.category === "All");
      });
      loadFilteredItems();
    });

    $("wardrobe-grid").addEventListener("click", (e) => {
      const del = e.target.closest("[data-delete-id]");
      if (del) {
        handleDeleteItem(Number(del.dataset.deleteId));
        return;
      }
      const tryBtn = e.target.closest("[data-try-id]");
      if (tryBtn) addItemToStudio(Number(tryBtn.dataset.tryId));
    });

    // Add Item Modal
    $("close-add-modal-btn").addEventListener("click", closeAddModal);
    $("cancel-add-modal-btn").addEventListener("click", closeAddModal);
    $("add-modal").addEventListener("click", (e) => {
      if (e.target === $("add-modal")) closeAddModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !$("add-modal").classList.contains("hidden")) closeAddModal();
    });

    document.querySelectorAll(".source-btn[data-source]").forEach((btn) => {
      btn.addEventListener("click", () => setUploadMode(btn.dataset.source));
    });

    const fileInput = $("item-file-input");
    const dropzone = $("upload-dropzone");
    fileInput.addEventListener("change", () => {
      if (fileInput.files && fileInput.files[0]) showFilePreview(fileInput.files[0]);
    });
    ["dragenter", "dragover"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.add("dragover");
      });
    });
    ["dragleave", "drop"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.remove("dragover");
      });
    });
    dropzone.addEventListener("drop", (e) => {
      const files = e.dataTransfer?.files;
      if (files && files[0]) {
        fileInput.files = files;
        showFilePreview(files[0]);
      }
    });

    $("color-quick-chips").addEventListener("click", (e) => {
      const chip = e.target.closest("[data-color]");
      if (!chip) return;
      $("item-color-input").value = chip.dataset.color;
      document.querySelectorAll("#color-quick-chips .quick-chip").forEach((c) => {
        c.classList.toggle("active", c === chip);
      });
    });

    $("style-quick-chips").addEventListener("click", (e) => {
      const chip = e.target.closest("[data-style]");
      if (!chip) return;
      const input = $("item-styles-input");
      const tag = chip.dataset.style;
      const current = input.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const exists = current.some((s) => s.toLowerCase() === tag.toLowerCase());
      const next = exists
        ? current.filter((s) => s.toLowerCase() !== tag.toLowerCase())
        : [...current, tag];
      input.value = next.join(", ");
      chip.classList.toggle("active", !exists);
    });

    $("add-item-form").addEventListener("submit", handleAddItemSubmit);

    // AI Stylist
    $("occasion-chips").addEventListener("click", (e) => {
      const chip = e.target.closest("[data-occasion]");
      if (chip) $("occasion-input").value = chip.dataset.occasion;
    });

    $("anchor-cat-filters").addEventListener("click", (e) => {
      const pill = e.target.closest("[data-anchor-cat]");
      if (!pill) return;
      state.anchorCategoryFilter = pill.dataset.anchorCat;
      document.querySelectorAll(".mini-cat-pill").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      renderAnchorPicker();
    });

    $("anchor-picker-grid").addEventListener("click", (e) => {
      const card = e.target.closest("[data-anchor-id]");
      if (!card) return;
      state.selectedAnchorId = Number(card.dataset.anchorId);
      renderAnchorPicker();
    });

    $("suggest-btn").addEventListener("click", handleSuggestOutfits);

    $("stylist-results-grid").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-open-studio-occasion]");
      if (!btn) return;
      state.outfit = {
        top: btn.dataset.openStudioTop ? Number(btn.dataset.openStudioTop) : null,
        bottom: btn.dataset.openStudioBottom ? Number(btn.dataset.openStudioBottom) : null,
        shoes: btn.dataset.openStudioShoes ? Number(btn.dataset.openStudioShoes) : null,
        accessory: btn.dataset.openStudioAcc ? Number(btn.dataset.openStudioAcc) : null,
      };
      $("save-occasion").value = btn.dataset.openStudioOccasion || "Everyday";
      setStudioMode("lookbook");
      switchTab("studio");
      showToast("Complete outfit loaded in Outfit Studio");
    });

    // Outfit Studio
    $("mode-lookbook-btn").addEventListener("click", () => setStudioMode("lookbook"));
    $("mode-tryon-btn").addEventListener("click", () => setStudioMode("tryon"));

    $("studio-picker-tabs").addEventListener("click", (e) => {
      const tab = e.target.closest("[data-studio-cat]");
      if (!tab) return;
      state.studioCategory = tab.dataset.studioCat;
      renderStudioPicker();
    });

    $("studio-picker-list").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-studio-pick-id]");
      if (!btn) return;
      const item = getItem(Number(btn.dataset.studioPickId));
      if (!item) return;
      const slot = CATEGORY_TO_SLOT[item.category];
      state.outfit[slot] = state.outfit[slot] === item.id ? null : item.id;
      renderStudioPicker();
      renderStudioStage();
    });

    $("studio-lookbook-view").addEventListener("click", (e) => {
      const rm = e.target.closest("[data-clear-slot]");
      if (!rm) return;
      const slotKey = rm.dataset.clearSlot;
      state.outfit[slotKey] = null;
      if (SLOT_TO_CATEGORY[slotKey] === state.studioCategory) {
        renderStudioPicker();
      }
      renderStudioStage();
    });

    $("generate-tryon-btn").addEventListener("click", handleGenerateTryOn);

    $("clear-outfit-btn").addEventListener("click", () => {
      state.outfit = { top: null, bottom: null, shoes: null, accessory: null };
      $("save-look-form").classList.add("hidden");
      renderStudioPicker();
      renderStudioStage();
    });

    $("randomize-outfit-btn").addEventListener("click", randomizeOutfit);

    $("save-look-btn").addEventListener("click", () => {
      const count = Object.values(state.outfit).filter(Boolean).length;
      if (count < 2) {
        showToast("Select at least two pieces to save a look.", true);
        return;
      }
      $("save-look-form").classList.toggle("hidden");
      if (!$("save-look-form").classList.contains("hidden")) {
        $("save-occasion").focus();
      }
    });

    $("cancel-save-btn").addEventListener("click", () => {
      $("save-look-form").classList.add("hidden");
    });

    $("save-look-form").addEventListener("submit", handleSaveLookSubmit);

    $("saved-looks-grid").addEventListener("click", async (e) => {
      const loadBtn = e.target.closest("[data-load-look]");
      if (loadBtn) {
        const parsed = JSON.parse(loadBtn.dataset.loadLook);
        state.outfit = {
          top: parsed.top || null,
          bottom: parsed.bottom || null,
          shoes: parsed.shoes || null,
          accessory: parsed.accessory || null,
        };
        setStudioMode("lookbook");
        renderStudioPicker();
        renderStudioStage();
        window.scrollTo({ top: 0, behavior: "smooth" });
        showToast("Saved look loaded in Outfit Studio");
        return;
      }
      const delBtn = e.target.closest("[data-delete-look]");
      if (delBtn) {
        try {
          await apiFetch(`/api/outfits/${delBtn.dataset.deleteLook}`, { method: "DELETE" });
          showToast("Saved look removed");
          await loadSavedOutfits();
        } catch (err) {
          showToast(err.message, true);
        }
      }
    });
  }

  // -------------------------------------------------------------------------
  // Boot
  // -------------------------------------------------------------------------

  async function init() {
    bindEvents();
    try {
      const res = await fetch("/api/auth/me", { credentials: "same-origin" });
      if (res.ok) {
        const data = await res.json();
        await enterApp(data.user, data.status);
      } else {
        showAuthScreen();
      }
    } catch {
      showAuthScreen();
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
