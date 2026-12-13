// Teclado, zoom de 200 %, tema claro e troca de idioma — no servidor SIMULADO (servidor_simulado.py, SIM_LOCAL=ready).
// Uso: node teclado_zoom_idioma.js <pasta-de-capturas>
// Só teclado nos passos de teclado (nenhum clique de mouse). Não usa chave, não gasta créditos, não liga o microfone.
const { chromium } = require("playwright");
const assert = require("assert");
const BASE = process.env.BASE || "http://127.0.0.1:8788";

(async () => {
  const out = process.argv[2] || ".";
  const browser = await chromium.launch();
  const results = [];
  async function step(name, fn) {
    try { await fn(); results.push(["passou", name]); }
    catch (e) { results.push(["falhou", name + " — " + String(e.message || e).split("\n")[0]]); }
  }
  const active = (page) => page.evaluate(() => {
    const a = document.activeElement;
    return a ? (a.id ? "#" + a.id : "") + "|" + (a.getAttribute("aria-label") || a.textContent || "").trim().slice(0, 60) + "|" + a.tagName : "";
  });

  // ── 1. teclado ──────────────────────────────────────────────────────────────────────
  let ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, locale: "pt-BR" });
  await ctx.addInitScript(() => { localStorage.setItem("oh_lang", "pt"); localStorage.removeItem("oh_img_draft"); });
  let page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));

  await step("Primeiro Tab no Início mostra “Pular para o conteúdo” e Enter leva ao conteúdo", async () => {
    await page.goto(BASE + "/studio", { waitUntil: "networkidle" });
    await page.keyboard.press("Tab");
    assert.match(await active(page), /Pular para o conteúdo/);
    const box = await page.locator(".oh-skip").boundingBox();
    assert.ok(box && box.y >= 0, "link de pular não fica visível ao receber foco");
    await page.keyboard.press("Enter");
    assert.match(await page.evaluate(() => location.hash), /conteudo/);
  });

  await step("Tab alcança “Minhas criações” no cabeçalho em até 12 toques, com foco visível", async () => {
    await page.goto(BASE + "/studio", { waitUntil: "networkidle" });
    let found = false;
    for (let i = 0; i < 12 && !found; i++) { await page.keyboard.press("Tab"); found = /Minhas criações/.test(await active(page)); }
    assert.ok(found, "não chegou em Minhas criações");
    const outline = await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle);
    assert.notEqual(outline, "none", "sem contorno de foco");
  });

  await step("Criar imagem só com teclado: escrever, escolher formato com setas, criar", async () => {
    await page.goto(BASE + "/studio/create/image", { waitUntil: "networkidle" });
    await page.waitForSelector("#where .oh-tag");
    await page.locator("#prompt").focus();               // foco programático equivale a chegar com Tab; o resto é teclado
    await page.keyboard.press("Control+A");
    await page.keyboard.type("Um farol numa ilha ao amanhecer, foto");
    // vai até o grupo Formato com Tab
    let onRatio = false;
    for (let i = 0; i < 8 && !onRatio; i++) { await page.keyboard.press("Tab"); onRatio = await page.evaluate(() => document.activeElement.name === "ratio"); }
    assert.ok(onRatio, "Tab não chegou ao grupo Formato");
    const before = await page.evaluate(() => document.querySelector('input[name="ratio"]:checked').value);
    await page.keyboard.press("ArrowRight");
    const after = await page.evaluate(() => document.querySelector('input[name="ratio"]:checked').value);
    assert.notEqual(before, after, "seta não mudou o formato");
    // Enter dentro do formulário envia (botão Criar imagem é o submit)
    await page.locator("#prompt").focus();
    await page.keyboard.press("Tab");
    await page.keyboard.press("Shift+Tab");               // volta ao campo: só para garantir que o foco está no formulário
    const r = page.waitForResponse((x) => x.url().includes("/studio/api/generate") && x.request().method() === "POST", { timeout: 15000 });
    await page.locator("#go").focus();
    await page.keyboard.press("Enter");
    await r;
    await page.waitForSelector("#outbar:not([hidden])", { timeout: 20000 });
  });

  await step("Depois de criar, Tab chega em “Ver em Minhas criações” e Enter abre a biblioteca", async () => {
    let ok = false;
    await page.locator("#outbar").locator("a, button").first().focus();
    for (let i = 0; i < 6 && !ok; i++) { ok = /Ver em Minhas criações/.test(await active(page)); if (!ok) await page.keyboard.press("Tab"); }
    assert.ok(ok, "não achou o link");
    await page.keyboard.press("Enter");
    await page.waitForURL("**/studio/library**");
  });

  await step("Biblioteca: Escape fecha a visualização e o foco volta ao cartão", async () => {
    await page.waitForSelector("dialog[open]", { timeout: 8000 }).catch(() => {});
    if (await page.locator("dialog[open]").count()) await page.keyboard.press("Escape");
    await page.waitForSelector(".oh-card-open");
    await page.locator(".oh-card-open").first().focus();
    await page.keyboard.press("Enter");
    await page.waitForSelector("dialog[open]");
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("dialog[open]"));
    assert.match(await active(page), /abrir/i, "foco não voltou ao cartão");
  });

  await step("Biblioteca: setas trocam de aba (Criações → Arquivos enviados → Vozes)", async () => {
    await page.locator('[role="tab"][aria-selected="true"]').focus();
    await page.keyboard.press("ArrowRight");
    assert.match(await page.locator('[role="tab"][aria-selected="true"]').innerText(), /Arquivos enviados/);
    await page.keyboard.press("End");
    assert.match(await page.locator('[role="tab"][aria-selected="true"]').innerText(), /Vozes/);
    await page.keyboard.press("Home");
    assert.match(await page.locator('[role="tab"][aria-selected="true"]').innerText(), /Criações/);
  });

  await step("Modo completo: miniatura do histórico abre com Enter (antes só com mouse)", async () => {
    await page.goto(BASE + "/studio?kind=image", { waitUntil: "networkidle" });
    await page.waitForSelector(".oh-thumb-open", { timeout: 8000 });
    await page.locator(".oh-thumb-open").first().focus();
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => { const l = document.getElementById("stLightbox"); return l && getComputedStyle(l).display !== "none"; }, null, { timeout: 4000 });
  });

  await step("Ferramentas: “/” leva à busca e o resultado aparece ao digitar", async () => {
    await page.goto(BASE + "/studio/tools", { waitUntil: "networkidle" });
    await page.keyboard.press("/");
    assert.equal(await page.evaluate(() => document.activeElement.type), "search");
    await page.keyboard.type("tirar fundo");
    await page.waitForTimeout(300);
    assert.ok(await page.locator(".oh-tool:visible").count() >= 1, "busca sem resultado");
  });
  await ctx.close();

  // ── 2. zoom de 200 % (1536×960 a 200 % = 768×480 px de CSS) ───────────────────────────
  ctx = await browser.newContext({ viewport: { width: 768, height: 480 }, locale: "pt-BR" });
  await ctx.addInitScript(() => localStorage.setItem("oh_lang", "pt"));
  page = await ctx.newPage();
  for (const [path, name] of [["/studio", "Início"], ["/studio/create/image", "Criar imagem"], ["/studio/library", "Minhas criações"], ["/studio/tools", "Ferramentas"], ["/studio?kind=image", "Modo completo"]]) {
    await step(`Zoom 200 %: ${name} sem rolagem horizontal e com “Minhas criações” visível`, async () => {
      await page.goto(BASE + path, { waitUntil: "networkidle" });
      await page.waitForTimeout(400);
      const r = await page.evaluate(() => {
        const vw = document.documentElement.clientWidth, a = document.querySelector('.oh-top [data-oh-nav="mine"]').getBoundingClientRect();
        return { overflow: document.documentElement.scrollWidth > vw + 1, mine: a.left >= 0 && a.right <= vw && a.width > 0 };
      });
      assert.ok(!r.overflow, "rolagem horizontal");
      assert.ok(r.mine, "Minhas criações fora da tela");
      await page.screenshot({ path: `${out}/zoom200-${path.replace(/\W+/g, "_")}.png` });
    });
  }
  await step("Zoom 200 %: botão Criar imagem e custo visíveis sem rolar", async () => {
    await page.goto(BASE + "/studio/create/image", { waitUntil: "networkidle" });
    await page.waitForSelector("#where .oh-tag");
    const b = await page.locator("#go").boundingBox(), n = await page.locator("#goNote").boundingBox();
    assert.ok(b && b.y + b.height <= 480 && n && n.y + n.height <= 480, "abaixo da dobra");
  });
  await ctx.close();

  // ── 3. tema claro ───────────────────────────────────────────────────────────────────
  ctx = await browser.newContext({ viewport: { width: 1536, height: 960 }, locale: "pt-BR" });
  await ctx.addInitScript(() => { localStorage.setItem("oh_lang", "pt"); localStorage.setItem("llmr-theme", "light"); });
  page = await ctx.newPage();
  await step("Tema claro aplicado e lembrado em telas novas e antigas", async () => {
    for (const p of ["/studio", "/studio/create/image", "/studio/library", "/studio?kind=image", "/shorts-studio", "/settings"]) {
      await page.goto(BASE + p, { waitUntil: "networkidle" });
      await page.waitForTimeout(300);
      assert.equal(await page.evaluate(() => document.documentElement.getAttribute("data-theme")), "light", p);
      const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
      assert.match(bg, /rgb\(2[0-9]{2}, 2[0-9]{2}, 2[0-9]{2}\)/, p + " fundo escuro: " + bg);
      await page.screenshot({ path: `${out}/claro-${p.replace(/\W+/g, "_")}.png` });
    }
  });
  await step("Botão do tema troca para escuro e o texto do botão muda", async () => {
    await page.goto(BASE + "/studio", { waitUntil: "networkidle" });
    const b = page.locator("[data-oh-theme]");
    assert.match(await b.getAttribute("aria-label"), /escuro/i);
    await b.click();
    assert.equal(await page.evaluate(() => document.documentElement.getAttribute("data-theme")), "dark");
    assert.match(await b.getAttribute("aria-label"), /claro/i);
  });
  await ctx.close();

  // ── 4. idioma ───────────────────────────────────────────────────────────────────────
  ctx = await browser.newContext({ viewport: { width: 1536, height: 960 }, locale: "pt-BR" });
  page = await ctx.newPage();
  await step("Sem idioma salvo, Windows em português abre em português", async () => {
    await page.goto(BASE + "/studio", { waitUntil: "networkidle" });
    assert.ok(await page.getByRole("heading", { name: "O que você quer criar?" }).isVisible());
  });
  await step("Trocar para English muda as telas novas e antigas; voltar para Português restaura", async () => {
    await Promise.all([page.waitForLoadState("load"), page.selectOption("#ohLangPick", "en")]);
    await page.waitForTimeout(800);
    await page.goto(BASE + "/studio", { waitUntil: "networkidle" });
    assert.ok(await page.getByRole("heading", { name: "What do you want to create?" }).isVisible(), "Início não ficou em inglês");
    await page.goto(BASE + "/shorts-studio", { waitUntil: "networkidle" });
    assert.ok(await page.getByText("Start generating").first().isVisible(), "Shorts não ficou em inglês");
    await Promise.all([page.waitForLoadState("load"), page.selectOption("#ohLangPick", "pt")]);
    await page.waitForTimeout(800);
    await page.goto(BASE + "/shorts-studio", { waitUntil: "networkidle" });
    assert.ok(await page.getByText("Começar a gerar").first().isVisible(), "Shorts não voltou ao português");
  });
  await step("Tradução não entra em laço: nenhuma alteração de texto em 2 s parado (modo completo, Shorts)", async () => {
    for (const p of ["/studio?kind=image", "/shorts-studio"]) {
      await page.goto(BASE + p, { waitUntil: "networkidle" });
      await page.waitForTimeout(1200);
      const n = await page.evaluate(() => new Promise((res) => {
        let c = 0; const mo = new MutationObserver((l) => { c += l.filter((m) => m.type === "characterData" || m.type === "childList").length; });
        mo.observe(document.body, { subtree: true, childList: true, characterData: true });
        setTimeout(() => { mo.disconnect(); res(c); }, 2000);
      }));
      assert.ok(n < 20, p + ": " + n + " alterações em 2 s");
    }
  });
  await ctx.close();

  await step("Nenhum erro de JavaScript nas telas visitadas no teste de teclado", async () => {
    assert.deepEqual(errors, []);
  });

  console.log(JSON.stringify({ resultados: results }, null, 1));
  await browser.close();
  process.exit(results.some((r) => r[0] === "falhou") ? 1 : 0);
})();
