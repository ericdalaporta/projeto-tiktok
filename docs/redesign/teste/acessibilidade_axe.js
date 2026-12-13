// Uso: AXE=<caminho do axe.min.js> node acessibilidade_axe.js <saida.json>  (axe-core, WCAG 2.0/2.1/2.2 A e AA, temas escuro e claro)
// O axe-core não faz parte do projeto: instale numa pasta à parte (npm i axe-core) e aponte AXE para node_modules/axe-core/axe.min.js.
const { chromium } = require('playwright');
const fs = require('fs');
const AXE = fs.readFileSync(process.env.AXE || 'axe.min.js', 'utf8');
const BASE = process.env.BASE || 'http://127.0.0.1:8788';
const PAGES = (process.env.PAGES || '/studio,/studio/create/image,/studio/library,/studio/tools,/studio?kind=image,/studio?kind=video,/studio?kind=audio,/studio/agent,/studio/workflows,/studio/apps,/shorts-studio,/settings').split(',');
(async () => {
  const b = await chromium.launch(); const all = [];
  for (const theme of ['dark', 'light']) {
    const c = await b.newContext({ viewport: { width: 1536, height: 960 } });
    await c.addInitScript(t => { localStorage.setItem('oh_lang', 'pt'); localStorage.setItem('llmr-theme', t); }, theme);
    const p = await c.newPage();
    for (const u of PAGES) {
      await p.goto(BASE + u, { waitUntil: 'load' }); await p.waitForTimeout(1200);
      await p.addScriptTag({ content: AXE });
      const r = await p.evaluate(async () => {
        const res = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] }, resultTypes: ['violations'] });
        return res.violations.map(v => ({ id: v.id, impact: v.impact, help: v.help, n: v.nodes.length,
          nodes: v.nodes.slice(0, 4).map(n => ({ t: n.target.join(' '), s: (n.failureSummary || '').split('\n').slice(1, 2).join(' ').slice(0, 160) })) }));
      });
      all.push({ theme, page: u, violations: r });
      console.log(`${theme.padEnd(5)} ${u.padEnd(26)} ${r.length ? r.map(v => `${v.id}(${v.impact},${v.n})`).join(' ') : 'sem violações'}`);
    }
    await c.close();
  }
  fs.writeFileSync(process.argv[2], JSON.stringify(all, null, 1));
  await b.close();
})();
