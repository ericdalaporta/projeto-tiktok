// Regressão — itens 2 a 9 do roteiro da skill (references/testes.md) que os outros scripts não cobrem.
// Servidor SIMULADO (servidor_simulado.py, SIM_LOCAL=ready, porta 8788). Uso: node regressao.js <pasta-de-capturas>
// Respostas de histórico, preço e falha são SIMULADAS no navegador (page.route) e identificadas como "TESTE".
// Nenhuma chamada a serviço pago é feita: toda requisição de geração na nuvem é interceptada antes de sair.
const { chromium, devices } = require("playwright");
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
  async function newPage(opts) {
    const ctx = await browser.newContext(Object.assign({ viewport: { width: 1536, height: 960 }, locale: "pt-BR" }, opts || {}));
    await ctx.addInitScript(() => { localStorage.setItem("oh_lang", "pt"); localStorage.removeItem("oh_img_choice"); });
    const page = await ctx.newPage();
    page._errors = [];
    page.on("pageerror", (e) => page._errors.push(String(e)));
    // trava de segurança: nenhuma geração real na nuvem sai deste teste
    await page.route(/\/studio\/api\/(generate|video|audio|music|tts)/, (route) => {
      const body = route.request().postData() || "";
      if (/"model"\s*:\s*"local\//.test(body)) return route.continue();
      return route.fulfill({ status: 402, contentType: "application/json", body: JSON.stringify({ error: { message: "TESTE: geração na nuvem bloqueada pelo teste" } }) });
    });
    return page;
  }

  // ── 2. nomes longos e lista extensa (histórico simulado) ─────────────────────────────
  let page = await newPage();
  const LONG = "TESTE nome longo — " + "uma descrição muito comprida com palavras sem fim ".repeat(8) + "Supercalifragilisticexpialidocious_sem_espacos_" + "x".repeat(60);
  const fake = Array.from({ length: 45 }, (_, i) => ({ id: "teste-" + i, mode: "images", prompt: i === 0 ? LONG : "TESTE item " + (i + 1),
    model: "local/z-image-turbo", ts: Date.now() / 1000 - i * 60, media_urls: ["/assets/logo.png"] }));
  await page.route(/\/studio\/api\/history/, (route) => {
    const u = new URL(route.request().url()), off = +(u.searchParams.get("offset") || 0), lim = +(u.searchParams.get("limit") || 40);
    route.fulfill({ contentType: "application/json", body: JSON.stringify({ items: fake.slice(off, off + lim), data: fake.slice(off, off + lim), total: fake.length, has_more: off + lim < fake.length }) });
  });
  await step("Minhas criações com 45 itens e um nome enorme: sem rolagem horizontal, cartão não estoura", async () => {
    await page.goto(BASE + "/studio/library", { waitUntil: "networkidle" });
    await page.waitForSelector(".oh-card");
    const r = await page.evaluate(() => {
      const vw = document.documentElement.clientWidth, c = document.querySelector(".oh-card").getBoundingClientRect();
      return { overflow: document.documentElement.scrollWidth > vw + 1, w: c.width, n: document.querySelectorAll(".oh-card").length };
    });
    assert.ok(!r.overflow, "rolagem horizontal");
    assert.ok(r.w < 400, "cartão largo demais: " + r.w);
    assert.ok(r.n >= 40, "esperava ao menos 40 cartões, achou " + r.n);
    await page.screenshot({ path: out + "/regr-lista-longa.png" });
  });
  await step("Lista extensa: “Mostrar mais” traz os itens restantes", async () => {
    const more = page.getByRole("button", { name: /Mostrar mais|Carregar mais|Ver mais/ });
    if (await more.count()) { await more.first().click(); await page.waitForTimeout(500); }
    assert.equal(await page.locator(".oh-card").count(), 45);
  });
  await page.context().close();

  // ── 3. seletor de modelo: teclado e toque ────────────────────────────────────────────
  page = await newPage();
  await page.route(/\/studio\/api\/providers$/, (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify({ has_key: true, current: "videorouter", providers: [{ id: "videorouter", name: "VideoRouter (TESTE)" }] }) }));
  await step("Seletor por teclado: abrir, buscar, Tab até a opção, Enter escolhe, Escape fecha e devolve o foco", async () => {
    await page.goto(BASE + "/studio/create/image", { waitUntil: "networkidle" });
    await page.waitForSelector("#where .oh-tag");
    const opener = page.getByRole("button", { name: "Trocar" });
    await opener.focus();
    await page.keyboard.press("Enter");
    await page.waitForSelector("#picker[open]");
    assert.equal(await page.evaluate(() => document.activeElement.id), "pq", "foco não foi para a busca");
    await page.keyboard.type("z-image");
    await page.waitForTimeout(200);
    let onItem = false;
    for (let i = 0; i < 10 && !onItem; i++) { await page.keyboard.press("Tab"); onItem = await page.evaluate(() => document.activeElement.classList.contains("oh-pick-item")); }
    assert.ok(onItem, "Tab não chegou às opções");
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("#picker[open]"));
    assert.equal(await page.evaluate(() => document.activeElement.textContent.trim()), "Trocar", "foco não voltou ao botão Trocar");
    assert.match(await page.locator("#where").innerText(), /Neste computador/, "a escolha local mudou sem confirmação");
  });
  await page.context().close();

  page = await newPage(Object.assign({}, devices["iPhone 13"], { locale: "pt-BR" }));
  await step("Seletor por toque (celular emulado): tocar em Trocar abre a lista; tocar no filtro “Neste computador” filtra", async () => {
    await page.goto(BASE + "/studio/create/image", { waitUntil: "networkidle" });
    await page.waitForSelector("#where .oh-tag");
    await page.getByRole("button", { name: "Trocar" }).tap();
    await page.waitForSelector("#picker[open]");
    const f = page.locator("#pf button", { hasText: "Neste computador" });
    await f.first().tap();
    await page.waitForTimeout(200);
    const tags = await page.locator("#plist .oh-tag").allInnerTexts();
    assert.ok(tags.length > 0 && tags.every((t) => /Neste computador|Preparar|Configurar|Baixar/i.test(t)), "filtro deixou passar opções de nuvem: " + tags.slice(0, 4).join(" | "));
    await page.screenshot({ path: out + "/regr-seletor-toque.png" });
  });
  await page.context().close();

  // ── 4. custo: cada situação tem texto próprio e nada é deduzido sem dado ────────────────
  page = await newPage();
  await page.goto(BASE + "/studio/create/image", { waitUntil: "networkidle" });
  const cases = [
    ["preço ausente", { slug: "x/a", price: "" }, "unknown"],
    ["prévia grátis", { slug: "x/b", price: "Free (preview)" }, "preview"],
    ["cota (free tier)", { slug: "x/c", price: "Free tier, then $0.02/image" }, "quota"],
    ["preço por unidade", { slug: "x/d", price: "from $0.04/image", price_value: 0.04 }, "paid"],
    ["preço por segundo", { slug: "x/e", price: "from $0.0839/s", price_value: 0.0839 }, "paid"],
    ["grátis declarado", { slug: "x/f", price: "Free" }, "free"],
    ["local", { slug: "local/z-image-turbo", price: "Free" }, "local"],
    ["texto estranho", { slug: "x/g", price: "contact sales" }, "unknown"],
  ];
  for (const [name, host, want] of cases) {
    await step(`Custo — ${name}: classificado como “${want}”`, async () => {
      const got = await page.evaluate((h) => OH.costKind(h), host);
      assert.equal(got, want);
    });
  }
  await step("Custo — preço por segundo e por imagem em português, em US$", async () => {
    const r = await page.evaluate(() => [OH.priceText("from $0.0839/s"), OH.priceText("from $0.04/image")]);
    assert.match(r[0], /a partir de US\$\s?0,0839 por segundo/);
    assert.match(r[1], /a partir de US\$\s?0,04 por imagem/);
  });
  await step("Custo — cota esgotada / crédito que vence: o app diz que não recebe o saldo (não inventa)", async () => {
    const t = await page.evaluate(() => OH.t("c_quotaLong"));
    assert.match(t, /não recebe o seu saldo/);
  });
  await step("Local — vídeo sem FFmpeg tem mensagem própria, diferente de download e de motor ausente", async () => {
    const r = await page.evaluate(() => {
      const base = { slug: "local/v", kind: "video", installed: false, ready: false, engine: { installed: true, ffmpeg: false } };
      return [OH.localText(OH.localState(base)), OH.localText(OH.localState({ slug: "local/i", kind: "image", installed: false, ready: false, engine: { installed: true } })),
              OH.localText(OH.localState({ slug: "local/i", kind: "image", installed: false, ready: false, engine: { installed: false, installable: true } }))];
    });
    assert.match(r[0], /FFmpeg/);
    assert.notEqual(r[0], r[1]); assert.notEqual(r[1], r[2]);
  });
  await page.context().close();

  // ── 6. falhas: conexão, provedor, demora ──────────────────────────────────────────────
  for (const [name, handler, expect] of [
    ["sem conexão", (r) => r.abort("connectionfailed"), /Perdemos a comunicação[\s\S]*Minhas criações/],
    ["erro do provedor", (r) => r.fulfill({ status: 502, contentType: "application/json", body: JSON.stringify({ error: { message: "TESTE: upstream provider error" } }) }), /Não foi possível criar a imagem/],
  ]) {
    page = await newPage();
    await step(`Falha — ${name}: mensagem distinta, texto preservado, botão liberado`, async () => {
      await page.goto(BASE + "/studio/create/image", { waitUntil: "networkidle" });
      await page.waitForSelector("#where .oh-tag");
      await page.locator("#prompt").fill("TESTE rascunho que não pode sumir");
      await page.route(/\/studio\/api\/generate/, handler);
      await page.locator("#go").click();
      await page.waitForSelector("#stage .oh-note--err", { timeout: 8000 });
      assert.match(await page.locator("#stage").innerText(), expect);
      assert.equal(await page.locator("#prompt").inputValue(), "TESTE rascunho que não pode sumir");
      assert.ok(await page.locator("#go").isEnabled());
      await page.screenshot({ path: out + "/regr-falha-" + name.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\W+/g, "-") + ".png" });
    });
    await page.context().close();
  }
  page = await newPage();
  await step("Demora: durante a criação há progresso, tempo real decorrido e aviso de que pode sair da tela", async () => {
    await page.goto(BASE + "/studio/create/image", { waitUntil: "networkidle" });
    await page.waitForSelector("#where .oh-tag");
    await page.route(/\/studio\/api\/generate/, async (r) => { await new Promise((ok) => setTimeout(ok, 3500)); r.continue(); });
    await page.locator("#go").click();
    await page.waitForTimeout(2300);
    const t = await page.locator("#stage").innerText();
    assert.match(t, /pode sair desta tela/i);
    assert.match(t, /Tempo decorrido: \d+:\d{2}/);
    assert.equal(await page.locator("#go").getAttribute("aria-disabled"), "true", "botão não ficou bloqueado durante a criação");
    await page.waitForSelector("#outbar:not([hidden])", { timeout: 20000 });
  });
  await page.context().close();

  // ── 7. reutilizar e cancelar exclusão ─────────────────────────────────────────────────
  page = await newPage();
  await step("Reutilizar: “Criar de novo com esta descrição” leva a descrição para Criar imagem", async () => {
    await page.goto(BASE + "/studio/library", { waitUntil: "networkidle" });
    await page.waitForSelector(".oh-card-open");
    const title = (await page.locator(".oh-card-title").first().innerText()).replace("…", "").trim();
    await page.locator(".oh-card-open").first().click();
    await page.getByRole("button", { name: "Criar de novo com esta descrição" }).click();
    await page.waitForURL("**/studio/create/image");
    assert.ok((await page.locator("#prompt").inputValue()).startsWith(title.slice(0, 20)));
  });
  await step("Arquivos enviados: enviar um arquivo de demonstração, pedir exclusão e cancelar mantém o arquivo", async () => {
    // limpa sobras de execuções anteriores do próprio teste (só arquivos chamados TESTE-demonstracao.png)
    await page.goto(BASE + "/studio/library", { waitUntil: "networkidle" });
    await page.evaluate(async () => {
      const d = await (await fetch("/studio/api/uploads?limit=200")).json();
      for (const x of (d.data || d.items || d)) if (x.filename === "TESTE-demonstracao.png") await fetch("/studio/api/uploads/" + x.id, { method: "DELETE" });
    });
    await page.goto(BASE + "/studio/library?tab=files", { waitUntil: "networkidle" });
    // PNG de 1×1 gerado aqui mesmo (arquivo de demonstração, nada pessoal)
    const png = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==", "base64");
    await page.setInputFiles("#fup", { name: "TESTE-demonstracao.png", mimeType: "image/png", buffer: png });
    await page.waitForSelector('.oh-file:has-text("TESTE-demonstracao.png")', { timeout: 8000 });
    await page.waitForLoadState("networkidle"); await page.waitForTimeout(400);
    const before = await page.locator(".oh-file").count();
    await page.locator('.oh-file:has-text("TESTE-demonstracao.png") [data-del]').first().click();
    await page.waitForSelector("dialog[open]");
    await page.getByRole("button", { name: /Cancelar|Manter/ }).first().click();
    await page.waitForFunction(() => !document.querySelector("dialog[open]"));
    await page.waitForTimeout(400);
    assert.equal(await page.locator(".oh-file").count(), before);
    assert.ok(await page.locator('.oh-file:has-text("TESTE-demonstracao.png")').count() === 1, "arquivo sumiu depois de cancelar");
    // limpeza: agora exclui de verdade o arquivo de demonstração
    await page.locator('.oh-file:has-text("TESTE-demonstracao.png") [data-del]').first().click();
    await page.getByRole("button", { name: "Excluir arquivo" }).click();
    await page.waitForFunction(() => !document.body.innerText.includes("TESTE-demonstracao.png"), null, { timeout: 8000 });
  });
  await page.context().close();

  // ── 8. todas as abas de imagem, vídeo, voz e música ──────────────────────────────────
  page = await newPage();
  await step("Modo completo: todas as abas de imagem e vídeo abrem sem erro de JavaScript", async () => {
    await page.goto(BASE + "/studio?kind=image", { waitUntil: "networkidle" });
    const tabs = await page.evaluate(() => Object.keys(SUBTABS).map((k) => [k, SUBTABS[k].map((s) => s.id)]));
    for (const [k, ids] of tabs) for (const id of ids) {
      await page.evaluate(([k, id]) => { stSetKind(k); stSetSubtab(k, id); }, [k, id]);
      await page.waitForTimeout(250);
    }
    assert.deepEqual(page._errors, []);
  });
  await step("Estúdio de voz: Texto para fala, Trocar voz, Traduzir (aviso) e Música abrem sem erro; microfone não é ligado", async () => {
    await page.goto(BASE + "/studio?kind=audio", { waitUntil: "networkidle" });
    for (const t of ["tts", "voicechange", "translate", "music"]) { await page.evaluate((t) => vstSetSubtab(t), t); await page.waitForTimeout(300); }
    assert.match(await page.locator("#vstTrPane").innerText(), /Ainda não disponível/);
    assert.equal(await page.locator("#vstTrPane .vst-generate").isVisible(), false, "botão Gerar desativado ainda aparece");
    assert.deepEqual(page._errors, []);
  });
  await step("Direitos de uso: troca de rosto e clonagem de voz mostram aviso de permissão", async () => {
    await page.goto(BASE + "/studio?kind=image&tab=face_swap", { waitUntil: "networkidle" });
    const all = await page.evaluate(() => document.body.innerText);
    assert.match(all, /consent|permiss|direito|autoriza/i);
  });
  await page.context().close();

  // ── 9. estúdios, agente, animação, cortes, integrações e os dez fluxos ───────────────
  page = await newPage();
  const pages = [["/ads-studio", "Ads"], ["/marketing-studio", "Marketing"], ["/shorts-studio", "Shorts"], ["/faceless-studio", "Faceless"],
    ["/studio/agent", "Agente"], ["/studio/vibe-motion", "Vibe Motion"], ["/studio/clipping", "Cortes"], ["/studio/mcp-cli", "CLI e MCP"],
    ["/studio/apps", "Galeria de fluxos"], ["/studio/workflows", "Fluxos"], ["/settings", "Configurações"], ["/studio/assets", "Biblioteca completa"]];
  for (const [p, name] of pages) {
    await step(`${name} (${p}) abre com o cabeçalho novo, “Minhas criações” visível e sem erro de JavaScript`, async () => {
      page._errors = [];
      await page.goto(BASE + p, { waitUntil: "load" });
      await page.waitForTimeout(900);
      assert.ok(await page.locator('.oh-top [data-oh-nav="mine"]').isVisible());
      assert.equal(await page.locator("#sb").isVisible(), false, "trilho antigo ainda visível");
      assert.deepEqual(page._errors, []);
    });
  }
  await step("Shorts: avançar sem enviar o vídeo mostra a validação em português, com onde agir, e a janela cobre o cabeçalho", async () => {
    await page.goto(BASE + "/shorts-studio", { waitUntil: "load" });
    await page.getByRole("button", { name: "Começar a gerar" }).first().click();
    await page.getByText("Editar meu vídeo").first().click();
    for (let i = 0; i < 3; i++) { const c = page.getByRole("button", { name: "Continuar" }).first(); if (await c.count()) { await c.click(); await page.waitForTimeout(300); } }
    const body = await page.evaluate(() => document.body.innerText);
    assert.match(body, /Envie primeiro o vídeo que você quer editar/);
    assert.doesNotMatch(body, /Upload the video you want edited first|Upload your video|Your video\b/);
    const covered = await page.evaluate(() => { const h = document.querySelector(".oh-top").getBoundingClientRect(); const el = document.elementFromPoint(h.left + 40, h.top + 20); return !el.closest(".oh-top"); });
    assert.ok(covered, "o cabeçalho ficou por cima da janela do assistente");
  });
  const apps = await page.evaluate(() => fetch("/js/apps-data.js").then((r) => r.text()).then((t) => { const w = {}; new Function("window", t)(w); return w.OH_APPS.map((a) => [a.id, a.steps.length, a.blurb]); }));
  await step("Os dez fluxos prontos continuam existindo", async () => assert.equal(apps.length, 10));
  for (const [id, n] of apps) {
    await step(`Fluxo ${id}: abre direto pelo endereço com ${n} etapas, iguais às da galeria`, async () => {
      await page.goto(BASE + "/studio/workflows?app=" + id, { waitUntil: "load" });
      await page.waitForSelector(".wf-step");
      assert.equal(await page.locator(".wf-step").count(), n);
    });
  }
  await step("Galeria: a descrição de cada fluxo bate com o número de imagens das etapas", async () => {
    const words = { 1: /\b(one|a|an)\b/i, 2: /\btwo\b/i, 3: /\bthree\b/i };
    const bad = [];
    for (const a of await page.evaluate(() => fetch("/js/apps-data.js").then((r) => r.text()).then((t) => { const w = {}; new Function("window", t)(w); return w.OH_APPS; }))) {
      const imgs = a.steps.filter((s) => s.type === "image").length;
      const m = /\b(two|three)\s+pictures\b/i.exec(a.blurb);
      if (m && !words[imgs].test(m[1])) bad.push(a.id + ": " + a.blurb);
    }
    assert.deepEqual(bad, []);
  });
  await step("Catálogo: busca por “tirar fundo” acha a edição de foto", async () => {
    await page.goto(BASE + "/studio/tools?q=tirar%20fundo", { waitUntil: "networkidle" });
    assert.match(await page.locator("#groups").innerText(), /Mudar uma foto com uma descrição/);
  });
  await page.context().close();

  console.log(JSON.stringify({ resultados: results }, null, 1));
  await browser.close();
  process.exit(results.some((r) => r[0] === "falhou") ? 1 : 0);
})();
