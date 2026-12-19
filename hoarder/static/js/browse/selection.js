/* Multi-select row state and batch Bundle/Tag actions for Browse. */

import { GENRE_GROUPS, ROLE_GROUPS } from "./constants.js";

export function createSelectionController(deps) {
  const {
    $,
    getPageItems,
    ensureActiveCrate,
    loadCrates,
    setCrateSidebarOpen,
    paintRowTags,
    refreshList,
    setStatusNote,
  } = deps;

  const selectedIds = new Set();
  let lastIndex = -1;

  function idsArray() {
    return Array.from(selectedIds);
  }

  function isSelected(id) {
    return selectedIds.has(Number(id));
  }

  function syncRowDom() {
    const hits = $("hits");
    if (!hits) return;
    for (const row of hits.querySelectorAll(".hit[data-id]")) {
      const id = Number(row.dataset.id);
      const on = selectedIds.has(id);
      row.classList.toggle("selected", on);
      const cb = row.querySelector(".hit-check");
      if (cb && cb.checked !== on) cb.checked = on;
    }
    renderBar();
  }

  function renderBar() {
    const bar = $("batch-bar");
    const countEl = $("batch-count");
    const headAll = $("hit-select-all");
    const items = getPageItems();
    if (headAll) {
      const n = selectedIds.size;
      headAll.checked = items.length > 0 && n === items.length;
      headAll.indeterminate = n > 0 && n < items.length;
    }
    if (!bar || !countEl) return;
    const n = selectedIds.size;
    bar.hidden = n === 0;
    if (n === 0) {
      closeBatchTagPopover();
      return;
    }
    countEl.textContent = n === 1 ? "1 selected" : `${n} selected`;
  }

  function clearSelection() {
    selectedIds.clear();
    lastIndex = -1;
    syncRowDom();
  }

  function selectAllVisible() {
    const items = getPageItems();
    for (const item of items) selectedIds.add(Number(item.id));
    lastIndex = items.length ? items.length - 1 : -1;
    syncRowDom();
  }

  function toggleSample(sampleId, { shiftKey = false } = {}) {
    const id = Number(sampleId);
    const items = getPageItems();
    const idx = items.findIndex((it) => Number(it.id) === id);
    if (shiftKey && lastIndex >= 0 && idx >= 0) {
      const lo = Math.min(lastIndex, idx);
      const hi = Math.max(lastIndex, idx);
      for (let i = lo; i <= hi; i++) {
        selectedIds.add(Number(items[i].id));
      }
    } else {
      if (selectedIds.has(id)) selectedIds.delete(id);
      else selectedIds.add(id);
      if (idx >= 0) lastIndex = idx;
    }
    syncRowDom();
  }

  function pruneToExisting(items) {
    const valid = new Set(items.map((it) => Number(it.id)));
    for (const id of Array.from(selectedIds)) {
      if (!valid.has(id)) selectedIds.delete(id);
    }
    lastIndex = -1;
    renderBar();
  }

  async function addSelectedToBundle() {
    const ids = idsArray();
    if (!ids.length) return;
    const crateId = await ensureActiveCrate();
    if (!crateId) return;
    const res = await fetch(`/api/crates/${crateId}/items/batch`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sample_ids: ids }),
    });
    if (!res.ok) {
      setStatusNote("Could not add selected items to bundle.");
      return;
    }
    const data = await res.json();
    setCrateSidebarOpen(true);
    await loadCrates();
    const n = ids.length;
    const added = Number(data.added || 0);
    setStatusNote(
      added === n
        ? `Added ${added} ${added === 1 ? "item" : "items"} to bundle.`
        : `Added ${added} new ${added === 1 ? "item" : "items"} to bundle (${n - added} already present).`
    );
  }

  // ── Batch Tag Popover ─────────────────────────────────────────────────────
  function fillBatchTagEditor() {
    const rolesEl = $("batch-tag-roles");
    const genresEl = $("batch-tag-genres");
    if (!rolesEl || !genresEl || rolesEl.childElementCount > 0) return;

    const makeOption = (id, label, kind) => {
      const row = document.createElement("label");
      row.className = "tag-opt";
      const box = document.createElement("input");
      box.type = "checkbox";
      box.value = id;
      box.dataset.kind = kind;
      row.append(box, document.createTextNode(label));
      return row;
    };

    for (const group of ROLE_GROUPS) {
      for (const [id, label] of group) rolesEl.append(makeOption(id, label, "role"));
    }
    for (const group of GENRE_GROUPS) {
      for (const [id, label] of group) genresEl.append(makeOption(id, label, "genre"));
    }
  }

  function closeBatchTagPopover() {
    const pop = $("batch-tag-editor");
    if (pop) pop.hidden = true;
  }

  function openBatchTagPopover(anchor) {
    const pop = $("batch-tag-editor");
    if (!pop || !selectedIds.size) return;
    fillBatchTagEditor();
    for (const cb of pop.querySelectorAll('input[type="checkbox"]')) {
      cb.checked = false;
    }
    const modeSel = $("batch-tag-mode");
    if (modeSel) modeSel.value = "add";
    const title = $("batch-tag-title");
    if (title) title.textContent = `Bulk tag (${selectedIds.size} selected)`;
    pop.hidden = false;
    if (anchor) {
      const rect = anchor.getBoundingClientRect();
      const left = Math.max(8, Math.min(rect.left, window.innerWidth - pop.offsetWidth - 12));
      const top = Math.min(rect.bottom + 6, window.innerHeight - pop.offsetHeight - 12);
      pop.style.left = `${left}px`;
      pop.style.top = `${Math.max(8, top)}px`;
    }
  }

  async function applyBatchTags() {
    const pop = $("batch-tag-editor");
    const ids = idsArray();
    if (!pop || !ids.length) return;
    const mode = $("batch-tag-mode")?.value || "add";
    const roles = Array.from(pop.querySelectorAll('input[data-kind="role"]:checked')).map((el) => el.value);
    const genres = Array.from(pop.querySelectorAll('input[data-kind="genre"]:checked')).map((el) => el.value);
    if (!roles.length && !genres.length) {
      closeBatchTagPopover();
      return;
    }
    const payload = {
      sample_ids: ids,
      add_roles: mode === "add" ? roles : [],
      remove_roles: mode === "remove" ? roles : [],
      add_genres: mode === "add" ? genres : [],
      remove_genres: mode === "remove" ? genres : [],
    };
    const res = await fetch("/api/samples/batch-tags", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      setStatusNote("Could not apply bulk tags.");
      return;
    }
    const data = await res.json();
    const items = getPageItems();
    const byId = new Map(items.map((it) => [Number(it.id), it]));
    for (const [sidStr, tags] of Object.entries(data.updated || {})) {
      const item = byId.get(Number(sidStr));
      if (item) {
        item.roles = tags.roles || [];
        item.genres = tags.genres || [];
        paintRowTags(item);
      }
    }
    closeBatchTagPopover();
    setStatusNote(
      `${mode === "add" ? "Added" : "Removed"} tags on ${data.count} ${data.count === 1 ? "sample" : "samples"}.`
    );
    refreshList();
  }

  function bindUi() {
    $("batch-select-all")?.addEventListener("click", selectAllVisible);
    $("batch-clear")?.addEventListener("click", clearSelection);
    $("batch-add-bundle")?.addEventListener("click", () => {
      addSelectedToBundle().catch(() => {});
    });
    $("batch-tag-btn")?.addEventListener("click", (event) => {
      event.stopPropagation();
      const pop = $("batch-tag-editor");
      if (pop && !pop.hidden) closeBatchTagPopover();
      else openBatchTagPopover(event.currentTarget);
    });
    $("batch-tag-apply")?.addEventListener("click", () => {
      applyBatchTags().catch(() => {});
    });
    $("batch-tag-cancel")?.addEventListener("click", closeBatchTagPopover);
  }

  return {
    selectedIds,
    isSelected,
    toggleSample,
    clearSelection,
    selectAllVisible,
    pruneToExisting,
    closeBatchTagPopover,
    bindUi,
  };
}
