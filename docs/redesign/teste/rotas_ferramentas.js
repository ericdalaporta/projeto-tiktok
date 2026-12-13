// Abre cada rota /studio/tools/<ferramenta> (servidas pelo modo completo) e confere: sem erro de JavaScript, cabeçalho novo com
// “Minhas criações”, o grupo da ferramenta marcado como atual, e conteúdo da ferramenta visível. Nenhuma criação é enviada:
// qualquer POST de geração é bloqueado e falha o teste.
// Servidor SIMULADO (servidor_simulado.py, porta 8788). Uso: node rotas_ferramentas.js <pasta-de-capturas>
const { chromium } = require("playwright");
const fs = require("fs");
const BASE = process.env.BASE || "http://127.0.0.1:8788";
// grupo esperado no cabeçalho, igual ao de Ferramentas (ui/catalog.js)
const GRUPO = { "voice-studio": "Áudio", "avatar-video": "Vídeo", act: "Vídeo" };
const TOOLS = ["face-swap", "voice-studio", "video-upscale", "video-enhance", "remix", "photo-enhance", "pet-lip-sync",
  "lip-sync", "extend-video", "edit-video", "avatar-video", "act"];

(async () => {
  const out = process.argv[2] || ".";
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const c = await b.newContext({ viewport: { width: 1536, height: 960 } });
  await c.addInitScript(() => { localStorage.setItem("oh_lang", "pt"); });
  const posts = [];
  await c.route("**/studio/api/generate/**", (r) => {
    if (r.request().method() === "POST") { posts.push(r.request().url()); return r.fulfill({ status: 402, json: { error: { message: "TESTE: bloqueado" } } }); }
    return r.continue();
  });
  const res = [];
  for (const t of TOOLS) {
    const p = await c.newPage(); const errs = [];
    p.on("pageerror", (e) => errs.push(e.message));
    const name = `Ferramenta /studio/tools/${t}: abre sem erro, com cabeçalho novo, “${GRUPO[t] || "Editar"}” marcado e conteúdo visível`;
    try {
      await p.goto(`${BASE}/studio/tools/${t}`, { waitUntil: "networkidle" });
      await p.waitForTimeout(800);
      const info = await p.evaluate(() => {
        const top = document.querySelector("main > .oh-top");
        const mine = top && [...top.querySelectorAll("a")].find((a) => /Minhas criações/.test(a.textContent));
        const r = mine && mine.getBoundingClientRect();
        const cur = top && top.querySelector("[aria-current]");
        const vis = [...document.querySelectorAll("main *")].filter((e) => e.offsetParent && e.getBoundingClientRect().top > 70 && (e.innerText || "").trim().length > 20).length;
        return { top: !!top, mine: !!(r && r.width > 0 && r.top < 80), cur: cur ? cur.textContent.trim() : "", vis, hscroll: document.documentElement.scrollWidth > innerWidth + 1 };
      });
      const ok = info.top && info.mine && info.cur === (GRUPO[t] || "Editar") && info.vis > 3 && !info.hscroll && !errs.length;
      res.push([ok ? "passou" : "falhou", name, JSON.stringify({ ...info, erros: errs })]);
      await p.screenshot({ path: `${out}/ferramenta-${t}.png` });
    } catch (e) { res.push(["falhou", name, e.message]); }
    await p.close();
  }
  res.push([posts.length ? "falhou" : "passou", "Nenhum envio de criação durante a visita às ferramentas", posts.join(", ")]);
  console.log(JSON.stringify({ resultados: res }, null, 1));
  await b.close();
})();
