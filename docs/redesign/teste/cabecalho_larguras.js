// Cabeçalho em 5 larguras (1536, 1280, 1024, 800, 390): cada item inteiro dentro da janela e sem rolagem horizontal. Servidor SIMULADO na 8788.
// Uso: node cabecalho_larguras.js <pasta-de-capturas>
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(); const out = process.argv[2];
  const paths = ['/studio', '/studio/create/image', '/studio?kind=video', '/shorts-studio', '/settings'];
  for (const [W, H] of [[1536, 960], [1280, 800], [1024, 768], [800, 900], [390, 844]]) {
    const c = await b.newContext({ viewport: { width: W, height: H } });
    await c.addInitScript(() => localStorage.setItem('oh_lang', 'pt'));
    const p = await c.newPage();
    for (const u of paths) {
      await p.goto('http://127.0.0.1:8788' + u, { waitUntil: 'load' }); await p.waitForTimeout(500);
      const r = await p.evaluate(() => {
        const vw = document.documentElement.clientWidth, res = {};
        document.querySelectorAll('.oh-top [data-oh-nav], .oh-top [data-oh-theme], .oh-top a[href="/settings"], #ohLangPick').forEach(el => {
          const nav = el.closest('.oh-nav'); const box = el.getBoundingClientRect(); const nb = nav ? nav.getBoundingClientRect() : { left: 0, right: vw };
          const vis = box.left >= Math.max(0, nb.left) - 1 && box.right <= Math.min(vw, nb.right) + 1 && box.width > 0;
          res[el.dataset.ohNav || el.id || (el.dataset.ohTheme !== undefined ? 'tema' : 'config')] = vis;
        });
        return { res, h: Math.round(document.querySelector('.oh-top').getBoundingClientRect().height), overflowX: document.documentElement.scrollWidth > vw };
      });
      const hidden = Object.entries(r.res).filter(([, v]) => !v).map(([k]) => k);
      console.log(`${W}x${H} ${u.padEnd(22)} header=${r.h}px  fora da tela: ${hidden.join(', ') || 'nenhum'}${r.overflowX ? '  ROLAGEM HORIZONTAL' : ''}`);
      if (u === '/studio' || u === '/shorts-studio') await p.screenshot({ path: `${out}/header-${u.replace(/\W+/g, '_')}-${W}.png`, clip: { x: 0, y: 0, width: W, height: 140 } });
    }
    await c.close();
  }
  await b.close();
})();
