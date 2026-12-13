// Percurso "criar e reencontrar uma imagem" no servidor SIMULADO (servidor_simulado.py, porta 8788).
// Uso: node percurso_imagem.js <pasta-de-capturas> [largura] [altura]
// Não usa chave, não gasta créditos, não liga o microfone e não envia nada para fora do computador.
const { chromium } = require("playwright");
const assert = require("assert");
const BASE = process.env.BASE || "http://127.0.0.1:8788";

(async () => {
  const out = process.argv[2] || ".";
  const W = +(process.argv[3] || 1536), H = +(process.argv[4] || 960);
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: W, height: H }, acceptDownloads: true, locale: "pt-BR" });
  await ctx.addInitScript(() => { if (!localStorage.getItem("oh_lang")) localStorage.setItem("oh_lang", "pt"); });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  const results = [];
  const step = async (name, fn) => {
    try { await fn(); results.push(["passou", name]); }
    catch (e) { results.push(["falhou", name + " — " + e.message.split("\n")[0]]); }
  };
  const shot = (n) => page.screenshot({ path: `${out}/${n}-${W}x${H}.png` });

  await step("Início abre com a pergunta principal", async () => {
    await page.goto(BASE + "/studio", { waitUntil: "networkidle" });
    assert.ok(await page.getByRole("heading", { name: "O que você quer criar?" }).isVisible());
    await shot("01-inicio");
  });
  await step("Primeiro clique em Criar uma imagem leva à tela de criação", async () => {
    await page.getByRole("link", { name: "Criar uma imagem" }).first().click();
    await page.waitForURL("**/studio/create/image");
    await page.waitForSelector("#where .oh-tag");
  });
  await step("Exemplo editável, processamento, custo e botão visíveis sem rolar", async () => {
    const box = await page.locator("#go").boundingBox();
    assert.ok(box && box.y + box.height <= H, "botão Criar imagem abaixo da dobra (y=" + (box && box.y) + ")");
    const note = await page.locator("#goNote").boundingBox();
    assert.ok(note && note.y + note.height <= H, "linha de custo junto ao botão fora da janela");
    assert.match(await page.locator("#goNote").innerText(), /Neste computador · sem cobrança/);
    assert.match(await page.locator("#prompt").inputValue(), /praia/i);
    assert.match(await page.locator("#where").innerText(), /Neste computador • sem cobrança por geração/);
    assert.match(await page.locator("#summary").innerText(), /Sem cobrança por geração/);
    await shot("02-criar-imagem");
  });
  await step("Formato Vertical identificado sem a razão 9:16", async () => {
    await page.getByText("Vertical", { exact: true }).click();
    assert.equal(await page.locator('input[name="ratio"]:checked').inputValue(), "9:16");
  });
  await step("Campo vazio mostra erro junto ao campo e não envia", async () => {
    await page.locator("#prompt").fill("");
    await page.locator("#go").click();
    assert.ok(await page.locator("#f-prompt.is-invalid").isVisible());
    assert.equal(await page.locator("#prompt").evaluate((e) => document.activeElement === e), true);
    await shot("03-erro-campo");
    await page.locator("#prompt").fill("Uma praia tranquila ao entardecer, com coqueiros");
  });
  await step("Clique duplo em Criar gera uma única criação", async () => {
    const count = () => page.evaluate(() => fetch("/studio/api/history?limit=200").then((r) => r.json()).then((d) => d.items.length));
    const before = await count();
    await page.locator("#go").dblclick();
    await page.waitForSelector(".oh-wait");
    await shot("04-criando");
    await page.waitForSelector(".oh-out-images img", { timeout: 30000 });
    await shot("05-pronta");
    const added = (await count()) - before;
    assert.equal(added, 1, "esperava 1 criação nova, achou " + added);
  });
  await step("Resultado oferece Baixar, Criar outra e Ver em Minhas criações", async () => {
    for (const n of ["Baixar", "Criar outra", "Ver em Minhas criações"]) assert.ok(await page.getByText(n, { exact: true }).first().isVisible(), n);
    const [dl] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Baixar" }).first().click()]);
    assert.match(dl.suggestedFilename(), /\.png$/);
  });
  await step("Criar outra mantém a descrição e devolve o foco ao campo", async () => {
    await page.getByRole("button", { name: "Criar outra" }).click();
    assert.equal(await page.locator("#prompt").evaluate((e) => document.activeElement === e), true);
    assert.match(await page.locator("#prompt").inputValue(), /coqueiros/);
  });
  await step("Ver em Minhas criações abre a imagem ampliada", async () => {
    await page.getByRole("link", { name: "Ver em Minhas criações" }).click();
    await page.waitForURL("**/studio/library**");
    await page.waitForSelector("#viewer[open] img");
    await shot("06-biblioteca-visualizacao");
  });
  await step("Escape fecha a visualização e a lista aparece", async () => {
    await page.keyboard.press("Escape");
    assert.equal(await page.locator("#viewer").evaluate((d) => d.open), false);
    assert.ok((await page.locator(".oh-card").count()) >= 1);
    await shot("07-biblioteca");
  });
  await step("Filtro Vídeos mostra estado vazio com saída", async () => {
    await page.getByText("Vídeos", { exact: true }).click();
    await page.waitForSelector("text=Nada encontrado com esse filtro");
    await page.getByRole("button", { name: "Limpar filtro e busca" }).click();
    await page.waitForSelector(".oh-card");
  });
  await step("Rascunho preservado ao voltar para Criar imagem", async () => {
    await page.goto(BASE + "/studio/create/image", { waitUntil: "networkidle" });
    assert.match(await page.locator("#prompt").inputValue(), /coqueiros/);
    assert.equal(await page.locator('input[name="ratio"]:checked').inputValue(), "9:16");
  });
  if (errors.length) results.push(["falhou", "Erros de JavaScript: " + errors.join(" | ")]);
  console.log(JSON.stringify({ largura: W, altura: H, resultados: results }, null, 1));
  await browser.close();
})();
