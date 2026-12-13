// Modo completo (compositor antigo de imagem e vídeo): criar fora deste computador pede confirmação com onde e quanto.
// Servidor SIMULADO (servidor_simulado.py, porta 8788). A conta conectada é SIMULADA no navegador (chave falsa "TEST") e todo
// envio de criação é interceptado e devolve erro identificado: nada chega a um provedor e nada é cobrado.
// Uso: node confirmacao_modo_completo.js <pasta-de-capturas>
const { chromium } = require("playwright");
const assert = require("assert");
const BASE = process.env.BASE || "http://127.0.0.1:8788";

(async () => {
  const out = process.argv[2] || ".";
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1536, height: 960 }, locale: "pt-BR" });
  await ctx.addInitScript(() => { localStorage.setItem("oh_lang", "pt"); });
  const posts = [];
  await ctx.route("**/studio/api/providers", (r) => r.fulfill({ json: { current: "videorouter", has_key: true, key_hint: "TEST", from_env: false,
    providers: [{ id: "videorouter", name: "VideoRouter", key_url: "", placeholder: "" }] } }));
  await ctx.route("**/studio/api/generate/**", (r) => {
    if (r.request().method() !== "POST") return r.continue();
    posts.push(r.request().url());
    return r.fulfill({ status: 402, json: { error: { message: "TESTE: envio bloqueado pelo teste, nada foi cobrado" } } });
  });
  const page = await ctx.newPage();
  const errors = [], results = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  const step = async (name, fn) => {
    try { await fn(); results.push(["passou", name]); } catch (e) { results.push(["falhou", name + " — " + e.message.split("\n")[0]]); }
  };
  const gen = () => page.evaluate(() => document.getElementById("stGenBtn").click());
  // o app já pergunta (em outra janela) antes de repetir um envio idêntico; para testar só a confirmação de custo,
  // cada envio usa uma descrição diferente
  let nTexto = 0;
  const novoTexto = () => page.locator("#stPromptRich").fill("TESTE: um farol ao entardecer, versão " + (++nTexto));

  for (const kind of ["image", "video"]) {
    const label = kind === "image" ? "Imagem" : "Vídeo";
    await page.goto(`${BASE}/studio?kind=${kind}`, { waitUntil: "networkidle" });
    await page.evaluate(() => sessionStorage.clear());
    await page.waitForFunction(() => window.ST && ST.provider);
    // o campo visível é o editor #stPromptRich, que espelha o #stPrompt usado no envio
    await page.locator("#stPromptRich").fill("TESTE: um farol ao entardecer");
    const costKind = await page.evaluate(() => OH.costKind(ST.provider));

    await step(`${label}: modelo inicial fora do computador (${costKind}) — Gerar abre a confirmação e não envia`, async () => {
      assert.notEqual(costKind, "local");
      await gen();
      await page.waitForSelector("#ohGenConfirm[open]");
      const t = await page.locator("#ohGenConfirm").innerText();
      assert.match(t, costKind === "paid" ? /Esta criação é paga/ : /Confirme antes de criar/);
      assert.match(t, /Na nuvem, por/); assert.match(t, /Custo/); assert.match(t, /enviad[ao]s? para/);
      assert.equal(posts.length, 0, "enviou antes de confirmar");
      assert.match(await page.evaluate(() => document.activeElement.textContent), /Voltar sem criar/, "o foco inicial não está em Voltar");
      await page.screenshot({ path: `${out}/modo-completo-confirmar-${kind}.png` });
    });
    await step(`${label}: “Voltar sem criar” fecha, não envia, mantém o texto e devolve o foco a Gerar`, async () => {
      await page.getByRole("button", { name: "Voltar sem criar" }).click();
      assert.equal(await page.locator("#ohGenConfirm[open]").count(), 0);
      assert.equal(posts.length, 0);
      assert.equal(await page.locator("#stPrompt").inputValue(), "TESTE: um farol ao entardecer");
      assert.equal(await page.evaluate(() => document.activeElement.id), "stGenBtn");
    });
    await step(`${label}: Escape também cancela sem enviar`, async () => {
      await gen();
      await page.waitForSelector("#ohGenConfirm[open]");
      await page.keyboard.press("Escape");
      assert.equal(await page.locator("#ohGenConfirm[open]").count(), 0);
      assert.equal(posts.length, 0);
    });
    await step(`${label}: confirmar envia uma única vez`, async () => {
      await gen();
      await page.waitForSelector("#ohGenConfirm[open]");
      await page.locator("#ohGenConfirmGo").click();
      await page.waitForTimeout(800);
      assert.equal(posts.length, 1, "envios: " + posts.length);
    });
    await step(`${label}: sem marcar “não perguntar de novo”, o próximo Gerar pergunta outra vez`, async () => {
      await page.waitForTimeout(500);
      await gen();
      await page.waitForSelector("#ohGenConfirm[open]");
      await page.getByRole("button", { name: "Voltar sem criar" }).click();
      assert.equal(posts.length, 1);
    });
    await step(`${label}: “não perguntar de novo” vale só para este modelo e só até fechar o app`, async () => {
      await novoTexto();
      await gen();
      await page.waitForSelector("#ohGenConfirm[open]");
      await page.locator("#ohGenConfirmRemember").check();
      await page.locator("#ohGenConfirmGo").click();
      await page.waitForTimeout(800);
      assert.equal(posts.length, 2);
      await page.waitForTimeout(500);
      await novoTexto();
      await gen();
      await page.waitForTimeout(800);
      assert.equal(await page.locator("#ohGenConfirm[open]").count(), 0, "perguntou de novo");
      assert.equal(posts.length, 3);
      // nova sessão (app fechado e aberto): volta a perguntar
      await page.evaluate(() => sessionStorage.clear());
      await page.waitForTimeout(500);
      await gen();
      await page.waitForSelector("#ohGenConfirm[open]");
      await page.getByRole("button", { name: "Voltar sem criar" }).click();
      assert.equal(posts.length, 3);
    });
    posts.length = 0;
  }

  await step("Imagem neste computador (Z-Image Turbo local) cria sem perguntar", async () => {
    await page.goto(`${BASE}/studio?kind=image`, { waitUntil: "networkidle" });
    await page.evaluate(() => sessionStorage.clear());
    await page.waitForFunction(() => window.ST && ST.provider);
    const ok = await page.evaluate(() => {
      const list = modelsForMode();
      const g = list.find((x) => x && x.providers && x.providers.some((p) => String(p.slug).indexOf("local/") === 0));
      if (!g) return false;
      stSelectModel(g, g.providers.find((p) => String(p.slug).indexOf("local/") === 0));
      return OH.costKind(ST.provider) === "local";
    });
    assert.ok(ok, "não achei o modelo local na lista do modo completo");
    await page.locator("#stPromptRich").fill("TESTE: um farol ao entardecer");
    await gen();
    await page.waitForTimeout(800);
    assert.equal(await page.locator("#ohGenConfirm[open]").count(), 0, "perguntou para o local");
    assert.equal(posts.length, 1, "o local deveria ter enviado direto (o teste intercepta o envio): " + posts.length);
  });

  if (errors.length) results.push(["falhou", "Erros de JavaScript: " + errors.join(" | ")]);
  console.log(JSON.stringify({ resultados: results }, null, 1));
  await b.close();
})();
