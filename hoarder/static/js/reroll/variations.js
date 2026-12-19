/* Groove Templates & Crate-Locked Variations controller for Reroll. */

import { cloneMidi, cloneProgression } from "./midi-utils.js";

export function createVariationsController(deps) {
  const {
    $,
    state,
    api,
    baseType,
    isSerumTrack,
    getBpm,
    getLoopBars,
    snapLoopBars,
    applyLoopBars,
    setStyleValue,
    renderThemePanel,
    isThemeLocked,
    pushUndo,
    getTransportState,
    stopAll,
    playLoop,
    updatePlayButton,
    setStatus,
    syncMuteUi,
    markWaveDirty,
    drawWaveformFrame,
    invalidateSerumStemsForBpmChange,
    scheduleSerumRefreshForNewBpm,
    scheduleSaveUserSettings,
    clearSerumSlotCache,
    refreshMidiEditorIfOpen,
  } = deps;

  const variationState = {
    templates: [],
    items: [],
    activeIndex: -1,
    kept: new Set(),
    keptOnly: false,
  };

  function visibleVariationIndices() {
    const all = variationState.items.map((_, i) => i);
    if (!variationState.keptOnly) return all;
    return all.filter((i) => variationState.kept.has(i));
  }

  function renderVariationStrip() {
    const nav = $("#variations-nav");
    const pills = $("#var-pills");
    const counter = $("#var-counter");
    const summary = $("#var-summary");
    const keepBtn = $("#btn-var-keep");
    const keptOnlyBtn = $("#btn-var-kept-only");
    if (!nav || !pills) return;

    if (!variationState.items.length) {
      nav.hidden = true;
      return;
    }
    nav.hidden = false;

    const idx = variationState.activeIndex;
    const cur = variationState.items[idx];
    const total = variationState.items.length;
    if (counter) counter.textContent = cur ? `Var ${idx + 1} / ${total}` : `0 / ${total}`;
    if (summary) summary.textContent = cur ? cur.summary || "" : "";

    const isKept = variationState.kept.has(idx);
    if (keepBtn) {
      keepBtn.classList.toggle("on", isKept);
      keepBtn.setAttribute("aria-pressed", String(isKept));
      keepBtn.textContent = isKept ? "★ Kept" : "☆ Keep";
    }
    if (keptOnlyBtn) {
      keptOnlyBtn.classList.toggle("on", variationState.keptOnly);
      keptOnlyBtn.setAttribute("aria-pressed", String(variationState.keptOnly));
      keptOnlyBtn.textContent = `Kept (${variationState.kept.size})`;
    }

    pills.innerHTML = "";
    const indices = visibleVariationIndices();
    if (!indices.length) {
      const empty = document.createElement("span");
      empty.className = "variations-summary";
      empty.textContent = "No kept variations yet — click ☆ Keep on any winner.";
      pills.appendChild(empty);
      return;
    }

    for (const i of indices) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "var-pill";
      if (i === idx) btn.classList.add("active");
      if (variationState.kept.has(i)) btn.classList.add("kept");
      btn.textContent = variationState.kept.has(i) ? `★${i + 1}` : String(i + 1);
      btn.title = variationState.items[i]?.summary || `Variation ${i + 1}`;
      btn.addEventListener("click", () => applyVariation(i));
      pills.appendChild(btn);
    }
  }

  async function applyVariation(index, { pushToUndo = true, autoPlay = false } = {}) {
    const v = variationState.items[index];
    if (!v) return;
    if (pushToUndo) pushUndo(`Variation ${index + 1}`);

    const transport = getTransportState();
    const wasPlaying = Boolean(transport.isPlaying || transport.isPlayPending);
    if (wasPlaying) stopAll();

    variationState.activeIndex = index;

    if (v.bars != null) applyLoopBars(snapLoopBars(v.bars, 4));
    if (v.style != null) setStyleValue(v.style);
    if (v.progression) {
      state.progression = cloneProgression(v.progression);
      renderThemePanel();
    }

    const overrides = v.slots || {};
    for (const id of state.trackOrder) {
      const ov = overrides[id];
      const s = state.slots[id];
      if (!ov || !s) continue;
      s.muted = Boolean(ov.muted);
      if (Array.isArray(ov.pattern)) {
        s.pattern = [...ov.pattern];
      }
      if (ov.midi) {
        s.midi = cloneMidi(ov.midi);
        clearSerumSlotCache(id);
        refreshMidiEditorIfOpen(id);
      }
      syncMuteUi(id);
    }

    markWaveDirty();
    drawWaveformFrame();
    renderVariationStrip();
    setStatus(`Var ${index + 1}/${variationState.items.length} · ${v.summary || ""}`);

    if (wasPlaying || autoPlay) {
      transport.setPlayPending(true);
      updatePlayButton();
      playLoop().catch((e) => {
        transport.setPlayPending(false);
        transport.setPlaying(false);
        updatePlayButton();
        setStatus(`Play failed: ${e.message || e}`);
      });
    }
  }

  function applyGrooveTemplateDefaults(templateId) {
    const tpl = variationState.templates.find((t) => t.id === templateId);
    if (!tpl) return;
    const bpmEl = $("#bpm");
    const leadEl = $("#var-lead-mode");
    if (bpmEl && tpl.bpm) bpmEl.value = String(tpl.bpm);
    const bars = snapLoopBars(tpl.bars || 4, 4);
    applyLoopBars(bars);
    if (tpl.style) setStyleValue(tpl.style);
    if (leadEl && tpl.lead_mode) leadEl.value = tpl.lead_mode;
    invalidateSerumStemsForBpmChange();
    if (getTransportState().isPlaying) scheduleSerumRefreshForNewBpm();
    scheduleSaveUserSettings();
    setStatus(`Template: ${tpl.label || tpl.style || templateId} (${tpl.bpm} BPM · ${bars} bars)`);
  }

  async function runGenerateCrateVariations({ countOverride = null, fromTemplate = false } = {}) {
    const btn = $("#btn-crate-variations");
    const templateId = $("#var-template")?.value || "techno";
    const leadMode = $("#var-lead-mode")?.value || "simple";
    const count = countOverride || Number($("#var-count")?.value || 16);

    const filled = state.trackOrder.filter((id) => state.slots[id] && !state.slots[id].empty);
    if (!filled.length) {
      setStatus("Load a Crate/Bundle (or roll tracks) first, then click Crate Variations");
      return;
    }

    if (btn) btn.disabled = true;
    setStatus(fromTemplate ? `Applying ${templateId} template…` : `Generating ${count} crate variations…`);
    try {
      const slotsPayload = {};
      for (const id of filled) {
        const s = state.slots[id];
        slotsPayload[id] = {
          type: s.type || baseType(id),
          role: s.role || baseType(id),
          kind: s.kind || (isSerumTrack(id) ? "serum" : "sample"),
          name: s.name || "",
          path: s.path || "",
          empty: false,
        };
      }

      const targetBars = getLoopBars() === 1 ? 4 : getLoopBars();
      const data = await api("/api/variations/generate", {
        method: "POST",
        body: JSON.stringify({
          slots: slotsPayload,
          track_order: filled,
          template: templateId,
          key: $("#key")?.value || "F minor",
          bpm: getBpm(),
          bars: targetBars,
          count,
          lead_mode: leadMode,
          progression: isThemeLocked() ? state.progression : null,
        }),
      });

      variationState.items = Array.isArray(data.variations) ? data.variations : [];
      variationState.kept.clear();
      variationState.keptOnly = false;
      variationState.activeIndex = -1;

      if (variationState.items.length) {
        await applyVariation(0, { pushToUndo: true, autoPlay: false });
      } else {
        renderVariationStrip();
      }
    } catch (err) {
      const msg = String(err?.message || err || "Unknown error");
      const hint = msg.toLowerCase().includes("not found")
        ? "Variations endpoint not loaded yet — restart Hoardr to activate new backend routes."
        : `Variations failed: ${msg}`;
      setStatus(hint);
      const nav = $("#variations-nav");
      const summary = $("#var-summary");
      if (nav && summary && !variationState.items.length) {
        nav.hidden = false;
        summary.textContent = hint;
      }
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function stepVariation(delta) {
    const list = visibleVariationIndices();
    if (!list.length) return;
    const pos = list.indexOf(variationState.activeIndex);
    const nextPos = pos < 0 ? 0 : (pos + delta + list.length) % list.length;
    applyVariation(list[nextPos]);
  }

  function initVariationsUi() {
    api("/api/templates")
      .then((data) => {
        if (Array.isArray(data?.templates)) {
          variationState.templates = data.templates;
        }
      })
      .catch(() => {});

    $("#var-template")?.addEventListener("change", (e) => {
      applyGrooveTemplateDefaults(e.target.value || "techno");
    });
    $("#btn-crate-variations")?.addEventListener("click", () => {
      runGenerateCrateVariations();
    });
    $("#btn-var-prev")?.addEventListener("click", () => stepVariation(-1));
    $("#btn-var-next")?.addEventListener("click", () => stepVariation(1));
    $("#btn-var-keep")?.addEventListener("click", () => {
      const idx = variationState.activeIndex;
      if (idx < 0) return;
      if (variationState.kept.has(idx)) variationState.kept.delete(idx);
      else variationState.kept.add(idx);
      renderVariationStrip();
    });
    $("#btn-var-kept-only")?.addEventListener("click", () => {
      variationState.keptOnly = !variationState.keptOnly;
      renderVariationStrip();
    });
  }

  return {
    variationState,
    renderVariationStrip,
    applyVariation,
    applyGrooveTemplateDefaults,
    runGenerateCrateVariations,
    stepVariation,
    initVariationsUi,
  };
}
