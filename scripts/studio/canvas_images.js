async () => {
  // Free: opens the preview of every image node and returns the signed full-size URL (thumbnails are 600 px).
  const W = (ms) => new Promise((r) => setTimeout(r, ms)); const out = [];
  const close = () => { const b = [...document.querySelectorAll('[role=dialog] button')].find((b) => (b.getAttribute('aria-label') || b.innerText) === 'Close'); if (b) b.click(); };
  close(); await W(400);
  for (const n of document.querySelectorAll('.vue-flow__node')) {
    if (!n.querySelector('img')) continue;
    const name = n.innerText.replace(/\s+/g, ' ').trim().slice(0, 40);
    n.dispatchEvent(new MouseEvent('click', { bubbles: true })); await W(150);
    let x = null; for (let i = 0; i < 10 && !x; i++) { x = [...n.querySelectorAll('button')].find((b) => /^Preview( image)?$/.test(b.getAttribute('aria-label') || '')); if (!x) { n.dispatchEvent(new MouseEvent('mouseenter', { bubbles: true })); await W(80); } }
    if (!x) { out.push({ node: name, err: 'no preview', b: [...n.querySelectorAll('button')].map((b) => b.getAttribute('aria-label')) }); continue; }
    x.click(); let src = null;
    for (let i = 0; i < 40 && !src; i++) { await W(100); const im = [...document.querySelectorAll('[role=dialog] img')].find((i) => /\/\/tripo-data\.rg1/.test(i.src) && i.naturalWidth); if (im) src = im.src; }
    out.push({ node: name, alt: (n.querySelector('img') || {}).alt, src }); close(); await W(350);
  }
  return out;
}
