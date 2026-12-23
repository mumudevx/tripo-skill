async () => {
  // Read-only. Waits (max ~55 s) until the Agent asks for confirmation or finishes; returns why, balance, chat tail, nodes.
  const W = (ms) => new Promise((r) => setTimeout(r, ms)); const norm = (t) => (t || '').replace(/\s+/g, ' ').trim();
  const btn = () => [...document.querySelectorAll('button')].filter((b) => b.getBoundingClientRect().width > 0);
  const name = (b) => b.getAttribute('aria-label') || norm(b.innerText);
  const asks = () => btn().some((b) => /^(Continue|Confirm|Approve)/.test(norm(b.innerText)) && !b.disabled);
  const busy = () => btn().some((b) => /^(Stop|Working|Waiting)/i.test(name(b)));
  const t0 = Date.now(); let idle = 0, why = 'timeout';
  await W(1500);
  while (Date.now() - t0 < 55000) {
    if (asks()) { why = 'confirmation'; break; }
    idle = busy() ? 0 : idle + 1; if (idle >= 6) { why = 'idle'; break; }
    await W(500);
  }
  let e = btn().find((b) => /^(Send|Stop)/.test(name(b))); while (e && e.getBoundingClientRect().height < 600) e = e.parentElement;
  const balance = [...document.querySelectorAll('body *')].filter((x) => !x.children.length && /^\d{1,7}$/.test(norm(x.innerText)) && x.getBoundingClientRect().top < 60 && x.getBoundingClientRect().width > 0).map((x) => +norm(x.innerText)).sort((a, b) => b - a)[0];
  return { why, sec: Math.round((Date.now() - t0) / 1000), balance, chat: norm(e && e.innerText).slice(-900),
    nodes: [...document.querySelectorAll('.vue-flow__node')].filter((n) => norm(n.innerText)).map((n) => norm(n.innerText).slice(0, 60) + (n.querySelector('img') ? ' [ready]' : '')) };
}
