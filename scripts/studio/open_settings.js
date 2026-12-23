async () => {
  // Opens the settings popover of the current Model tab (HD Model: "Geometry & Texture";
  // Smart Mesh: "Topology") and returns its text, then closes it again. Spends nothing.
  // Studio's controls ignore a bare el.click(): `tap` sends the full pointer/mouse sequence.
  const W = (ms) => new Promise((r) => setTimeout(r, ms));
  const vis = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const norm = (t) => (t || '').replace(/\s+/g, ' ').trim();
  const tap = (el) => {
    const r = el.getBoundingClientRect();
    const o = { bubbles: true, cancelable: true, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2, pointerId: 1, isPrimary: true, button: 0 };
    el.dispatchEvent(new PointerEvent('pointerdown', o)); el.dispatchEvent(new MouseEvent('mousedown', o));
    el.dispatchEvent(new PointerEvent('pointerup', o)); el.dispatchEvent(new MouseEvent('mouseup', o));
    el.dispatchEvent(new MouseEvent('click', o));
  };
  const leaf = (t) => [...document.querySelectorAll('body *')]
    .filter((e) => vis(e) && norm(e.innerText) === t)
    .sort((a, b) => b.querySelectorAll('*').length - a.querySelectorAll('*').length).pop();
  const pop = () => [...document.querySelectorAll('body *')].find((e) => vis(e) && e.children.length > 1 &&
    /We'll automatically save your settings/.test(e.innerText || '') && e.getBoundingClientRect().height < 900);

  let opener = null;
  for (const t of ['Geometry & Texture', 'Topology']) { opener = leaf(t); if (opener) break; }
  if (!opener) return { ok: false, error: 'no settings opener (Geometry & Texture / Topology) on this page' };
  tap(opener);
  for (let i = 0; i < 10 && !pop(); i++) await W(200);
  const p = pop();
  const text = p ? norm(p.innerText) : null;
  // Toggle states inside the popover: label text + aria-checked/checked when the switch exposes it.
  const toggles = p ? [...p.querySelectorAll('[role=switch],button[aria-checked],input[type=checkbox]')].map((s) => {
    let row = s; for (let i = 0; i < 4 && row && norm(row.innerText).length < 3; i++) row = row.parentElement;
    return { row: norm(row && row.innerText).slice(0, 60), on: s.getAttribute('aria-checked') ?? (s.checked ?? null) };
  }) : [];
  // Segmented choices (Texture Quality 2K/4K/8K, Topology Quad/Triangle): the chosen one has data-state="on".
  const chosen = p ? [...p.querySelectorAll('button[data-state=on]')].map((b) => norm(b.innerText)).filter(Boolean) : [];
  const inputs = p ? [...p.querySelectorAll('input:not([type=checkbox])')].map((i) => ({ value: i.value, type: i.type })) : [];
  // What Studio will really use: a box can show a typed number that was never taken over (studio-ui.md 3).
  const sliders = p ? [...p.querySelectorAll('[role=slider]')].map((s) => Number(s.getAttribute('aria-valuenow'))) : [];
  tap(opener); await W(300);
  return { ok: !!p, opener: norm(opener.innerText), text, toggles, chosen, inputs, sliders };
}
