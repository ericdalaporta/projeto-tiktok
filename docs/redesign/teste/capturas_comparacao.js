// Capturas "antes" e "depois" das mesmas telas, com os mesmos dados SIMULADOS.
// Uso: node capturas_comparacao.js antes  http://127.0.0.1:8790 <pasta>   (código do ramo `original` no servidor simulado)
//      node capturas_comparacao.js depois http://127.0.0.1:8788 <pasta>   (ramo `redesign`)
// Nada é gerado na nuvem; a janela de chave é aberta e fechada sem salvar nada.
const { chromium } = require("playwright");
const [variant, BASE, out] = process.argv.slice(2);
const before = variant === "antes";

const SHOTS = [
  ["01-primeira-abertura", "/studio"],
  ["02-criar-imagem", before ? "/studio?kind=image" : "/studio/create/image"],
  ["03-seletor-de-modelo", before ? "/studio?kind=image" : "/studio/create/image", async (p) => {
    if (before) await p.evaluate(() => { const b = [...document.querySelectorAll("#stModelBtn, .studio-pickbtn")].find((x) => x.offsetParent); b ? b.click() : stToggleDD(); });
    else { await p.waitForSelector("#where .oh-tag"); await p.getByRole("button", { name: "Trocar" }).click(); }
    await p.waitForTimeout(700);
  }],
  ["04-biblioteca", before ? "/studio/assets" : "/studio/library"],
  ["05-ferramentas", before ? "/studio" : "/studio/tools", async (p) => { if (before) { await p.locator("#nav-studios").click(); await p.waitForTimeout(400); } }],
  ["06-video", "/studio?kind=video"],
  ["07-audio-traduzir", "/studio?kind=audio&tab=translate"],
  ["08-shorts-arquivo-ausente", "/shorts-studio", async (p) => {
    await p.getByRole("button", { name: before ? /Começar a gerar|Start generating/ : "Começar a gerar" }).first().click();
    await p.waitForTimeout(500);
    const edit = p.getByText(/Editar meu vídeo|Edit my video/).first();
    if (await edit.count()) { await edit.click(); await p.waitForTimeout(300); }
    for (let i = 0; i < 3; i++) { const c = p.getByRole("button", { name: /^(Continuar|Continue)$/ }).first(); if (await c.count()) { await c.click(); await p.waitForTimeout(400); } }
  }],
  ["09-galeria-de-fluxos", "/studio/apps", async (p) => { await p.evaluate(() => window.scrollTo(0, document.body.scrollHeight)); await p.waitForTimeout(400); }],
  ["10-configuracoes", "/settings"],
  ["11-janela-de-chave", "/settings", async (p) => { await p.evaluate(() => { window.ohAskKey && window.ohAskKey(); }); await p.waitForTimeout(800); }],
];

(async () => {
  const browser = await chromium.launch();
  for (const [W, H, suffix] of [[1536, 960, ""], [390, 844, "-390"]]) {
    const ctx = await browser.newContext({ viewport: { width: W, height: H }, locale: "pt-BR" });
    await ctx.addInitScript(() => { localStorage.setItem("oh_lang", "pt"); localStorage.setItem("llmr-theme", "dark"); });
    const page = await ctx.newPage();
    for (const [name, path, act] of SHOTS) {
      if (suffix && !/01|02|04|06/.test(name)) continue;           // no celular, só as telas principais
      await page.goto(BASE + path, { waitUntil: "load" });
      await page.waitForTimeout(1200);
      if (act) { try { await act(page); } catch (e) { console.log("aviso", name, String(e.message).split("\n")[0]); } }
      await page.screenshot({ path: `${out}/${name}${suffix}.png` });
      console.log(variant, name + suffix);
    }
    await ctx.close();
  }
  // tema claro: tela de imagem
  const ctx = await browser.newContext({ viewport: { width: 1536, height: 960 }, locale: "pt-BR" });
  await ctx.addInitScript(() => { localStorage.setItem("oh_lang", "pt"); localStorage.setItem("llmr-theme", "light"); });
  const page = await ctx.newPage();
  await page.goto(BASE + (before ? "/studio?kind=image" : "/studio/create/image"), { waitUntil: "load" });
  await page.waitForTimeout(1200);
  await page.screenshot({ path: `${out}/12-tema-claro.png` });
  await browser.close();
})();
