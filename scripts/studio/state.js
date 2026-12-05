async () => {
  // Read-only snapshot of a Tripo Studio page (studio.tripo3d.ai). Clicks nothing.
  // Use: evaluate_script with sourcePath = this file (or paste it as `function`).
  // Returns the credit balance, the model id in the URL, the open left tool, the HD/Smart Mesh
  // tab, the generate button's price, any open popover, and the left panel's text.
  const vis = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const norm = (t) => (t || '').replace(/\s+/g, ' ').trim();
  const all = [...document.querySelectorAll('body *')].filter(vis);

  // Balance: the number in the header pill next to "Upgrade".
  let balance = null;
  const up = all.find((e) => norm(e.innerText) === 'Upgrade');
  if (up) {
    let box = up;
    for (let i = 0; i < 4 && box; i++) {
      const m = norm(box.innerText).match(/(\d[\d,.]*)\s*(Black Friday\s*)?Upgrade/);
      if (m) { balance = Number(m[1].replace(/[,.]/g, '')); break; }
      box = box.parentElement;
    }
  }
  if (balance === null) {
    const head = all.filter((e) => e.getBoundingClientRect().top < 120 && /^\d{1,7}$/.test(norm(e.innerText)));
    const nums = head.map((e) => Number(norm(e.innerText))).filter((n) => n !== 99);
    balance = nums.length ? Math.max(...nums) : null;
  }

  const m = location.pathname.match(/workspace\/([a-z-]+)(?:\/([0-9a-f-]{36}))?/);
  const leafTexts = all.filter((e) => e.children.length === 0).map((e) => norm(e.innerText)).filter(Boolean);

  // The left panel = the box that holds the yellow Generate button (or the widest panel left of the viewport).
  const genBtn = all.filter((e) => e.tagName === 'BUTTON' && /^(Generate|Generate Texture|Auto Rig|Retry Selection|Unwrap UV)\b/.test(norm(e.innerText)));
  const price = genBtn.map((b) => ({ label: norm(b.innerText), disabled: b.disabled }));
  let panel = genBtn[0] || null;
  for (let i = 0; i < 10 && panel && !/HD Model|Smart UV|Retopology|Rig\b/.test(norm(panel.innerText).slice(0, 80)); i++) panel = panel.parentElement;
  // Active HD Model / Smart Mesh tab: the selected pill has dark text on a light background.
  const tabBtn = all.filter((e) => e.tagName === 'BUTTON' && /^(HD Model|Smart Mesh)$/.test(norm(e.innerText)));
  const dark = (c) => /^oklab\(0 |^rgb\(0, 0, 0\)|^rgba\(0, 0, 0, 1\)/.test(c);
  const activeTab = tabBtn.find((b) => dark(getComputedStyle(b).color));

  // Switches outside the popover (Generate in Parts, 8K Texture, ...) and the privacy choice.
  const switches = [...document.querySelectorAll('[role=switch],button[aria-checked]')].filter(vis).map((sw) => {
    let row = sw; for (let i = 0; i < 4 && row && norm(row.innerText).length < 3; i++) row = row.parentElement;
    return { row: norm(row && row.innerText).slice(0, 40), on: sw.getAttribute('aria-checked') === 'true' };
  });
  const privacy = (all.find((e) => e.children.length < 3 && /^(Sharing Only|Private|Public)$/.test(norm(e.innerText))) || {}).innerText || null;
  const chosen = all.filter((e) => e.tagName === 'BUTTON' && e.getAttribute('data-state') === 'on').map((b) => norm(b.innerText)).filter((t) => t && t.length < 30);

  const popover = all.find((e) => /We'll automatically save your settings/.test(e.innerText || '') &&
    e.getBoundingClientRect().height < 900 && e.children.length > 1);

  return {
    url: location.href,
    page: m ? m[1] : null,
    model_id: m && m[2] ? m[2] : null,
    balance,
    tab: activeTab ? norm(activeTab.innerText) : null,
    buttons: price,
    switches,
    privacy: privacy ? norm(privacy) : null,
    chosen,
    popover: popover ? norm(popover.innerText).slice(0, 1200) : null,
    panel: panel ? norm(panel.innerText).slice(0, 2500) : null,
    toasts: leafTexts.filter((t) => /fail|error|insufficient|success|completed|queue/i.test(t)).slice(0, 10),
  };
}
