async () => {
  // Spends nothing: selects every canvas node in turn and returns its settings and prices. Clicking a
  // node also attaches it to the Agent chat box: remove those chips before sending a message.
  const W = (ms) => new Promise((r) => setTimeout(r, ms));
  const norm = (t) => (t || '').replace(/\s+/g, ' ').trim();
  const out = [];
  for (const n of document.querySelectorAll('.vue-flow__node')) {
    n.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
    await W(120);
    const struck = [...n.querySelectorAll('*')].filter((e) => !e.children.length && getComputedStyle(e).textDecorationLine.includes('line-through')).map((e) => norm(e.innerText));
    const f = [...n.querySelectorAll('textarea,input,[contenteditable=true]')].map((e) => /checkbox|radio/.test(e.type) ? `${e.value}:${e.checked}` : norm(e.value || e.innerText));
    const on = [...n.querySelectorAll('[data-state=on],[data-state=checked],[aria-checked],[aria-pressed=true],[aria-selected=true]')].map((e) => (norm(e.innerText) || e.getAttribute('aria-label') || 'switch') + (e.getAttribute('aria-checked') ? '=' + e.getAttribute('aria-checked') : ''));
    out.push({ id: n.dataset.id.slice(-12), text: norm(n.innerText).slice(0, 300), fields: f, on, struck });
  }
  return { url: location.href, nodes: out };
}
