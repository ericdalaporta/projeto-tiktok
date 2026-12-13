// Estados de custo e de preparo local na tela Criar uma imagem, com o servidor SIMULADO.
// Uso: BASE=http://127.0.0.1:8789 ESTADO=download node estados_custo.js <pasta>
// ESTADO deve ser o mesmo SIM_LOCAL do servidor. Respostas de chave e de preço são SIMULADAS no navegador
// (page.route) e marcadas como tal; nenhuma chamada real a provedor é feita e nada é cobrado.
const { chromium } = require("playwright");
const assert = require("assert");
const BASE = process.env.BASE || "http://127.0.0.1:8789";
const ESTADO = process.env.ESTADO || "download";

(async () => {
  const out = process.argv[2] || ".";
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1536, height: 960 }, locale: "pt-BR" });
  // a escolha salva é apagada só na primeira carga da sessão de teste, para que recarregar teste a persistência
  await ctx.addInitScript(() => { localStorage.setItem("oh_lang", "pt"); if (!sessionStorage.getItem("teste_ini")) { sessionStorage.setItem("teste_ini", "1"); localStorage.removeItem("oh_img_choice"); } });
  const page = await ctx.newPage();
  const errors = [], results = [], posts = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("request", (r) => { if (r.method() === "POST" && /generate|download|install/.test(r.url())) posts.push(r.url()); });
  const step = async (name, fn) => {
    try { await fn(); results.push(["passou", name]); } catch (e) { results.push(["falhou", name + " — " + e.message.split("\n")[0]]); }
  };
  const shot = (n) => page.screenshot({ path: `${out}/${n}.png` });

  await page.goto(BASE + "/studio/create/image", { waitUntil: "networkidle" });
  await page.waitForSelector("#where .oh-tag");

  await step("Recomendação continua local mesmo sem o modelo pronto (sem troca para pago)", async () => {
    const where = await page.locator("#where").innerText();
    assert.match(where, /Z-Image Turbo/);
    assert.doesNotMatch(where, /Pago/);
    assert.match(await page.locator("#summary").innerText(), /Neste computador/);
    await shot("estado-" + ESTADO);
  });
  await step("Explica o que falta com mensagem própria do estado", async () => {
    const expected = { download: /Falta baixar o modelo/, engine: /Falta instalar o motor local/, manual: /instalação manual/ }[ESTADO];
    assert.match(await page.locator("#where").innerText(), expected);
  });
  await step("Criar sem o modelo pronto não envia nada e aponta o próximo passo", async () => {
    await page.locator("#go").click();
    assert.ok(await page.locator("#go-err").isVisible());
    assert.match(await page.locator("#go-err").innerText(), /Ainda não dá para criar neste computador/);
    assert.equal(posts.filter((u) => /generate/.test(u)).length, 0);
    await shot("estado-" + ESTADO + "-tentativa");
  });
  if (ESTADO !== "manual") await step("Download/instalação só começa depois de confirmar; Cancelar não baixa nada", async () => {
    await page.locator("#where [data-prep]").click();
    await page.waitForSelector("#prep[open]");
    assert.match(await page.locator("#prep-body").innerText(), /GB/);
    await shot("estado-" + ESTADO + "-confirmar");
    await page.getByRole("button", { name: "Cancelar" }).click();
    assert.equal(posts.length, 0, "houve envio: " + posts.join(","));
    assert.equal(await page.evaluate(() => document.activeElement.hasAttribute("data-prep")), true, "foco não voltou ao botão");
  });

  // conta SIMULADA conectada e preço SIMULADO, para ver a confirmação de troca e de pagamento
  await page.route("**/studio/api/providers", (r) => r.fulfill({ json: { current: "videorouter", has_key: true, key_hint: "TEST", from_env: false,
    providers: [{ id: "videorouter", name: "VideoRouter", key_url: "", placeholder: "" }] } }));
  await page.route("**/studio/api/estimate**", (r) => r.fulfill({ json: { available: true, total: 0.0064, max_total: 0.0064 } }));
  await page.route("**/studio/api/generate/image", (r) => { posts.push("BLOQUEADO " + r.request().url()); r.fulfill({ status: 500, json: { error: { message: "bloqueado pelo teste" } } }); });
  await page.reload({ waitUntil: "networkidle" });
  await page.waitForSelector("#where .oh-tag");

  await step("Seletor separa o mesmo modelo neste computador e na nuvem paga", async () => {
    await page.getByRole("button", { name: "Trocar" }).click();
    await page.waitForSelector("#picker[open]");
    await page.locator("#pq").fill("z-image-turbo");
    const text = await page.locator("#plist").innerText();
    assert.match(text, /Neste computador/); assert.match(text, /Runware/); assert.match(text, /Pago/);
    assert.match(await page.locator("#pf").innerText(), /opç/);   // contagem de opções, não de créditos
    await shot("seletor-mesmo-modelo");
  });
  await step("Busca sem resultado oferece limpar", async () => {
    await page.locator("#pq").fill("zzzzzz");
    assert.ok(await page.getByText("Nenhuma opção encontrada").isVisible());
    await page.getByRole("button", { name: "Limpar busca e filtro" }).click();
    assert.equal(await page.locator("#pq").inputValue(), "");
  });
  await step("Trocar do computador para a nuvem pede decisão explícita", async () => {
    await page.locator("#pq").fill("z-image-turbo");
    await page.locator("#plist button", { hasText: "Runware" }).click();
    assert.ok(await page.getByText("Trocar deste computador para a nuvem?").isVisible());
    await shot("seletor-confirma-nuvem");
    await page.getByRole("button", { name: "Continuar neste computador" }).click();
    await page.keyboard.press("Escape");
    assert.match(await page.locator("#summary").innerText(), /Neste computador/);
  });
  await step("Escolha paga mostra custo estimado em dólar e atualiza com a quantidade", async () => {
    await page.getByRole("button", { name: "Trocar" }).click();
    await page.locator("#pq").fill("z-image-turbo");
    await page.locator("#plist button", { hasText: "Runware" }).click();
    await page.getByRole("button", { name: "Sim, usar a nuvem" }).click();
    await page.waitForFunction(() => /US\$/.test(document.getElementById("summary").innerText));
    const s1 = await page.locator("#summary").innerText();
    assert.match(s1, /Na nuvem/); assert.match(s1, /Custo estimado/);
    await page.locator("#more summary").click();
    await page.getByText("2", { exact: true }).click();
    await page.waitForFunction(() => /2 imagens|Criar 2/.test(document.getElementById("go").innerText));
    await shot("escolha-paga");
  });
  await step("Criar pago abre confirmação com valor; Voltar sem criar não envia", async () => {
    await page.locator("#go").click();
    await page.waitForSelector("#confirm[open]");
    assert.match(await page.locator("#confirm").innerText(), /Esta criação é paga/);
    assert.match(await page.locator("#confirm-go").innerText(), /pagar/i);
    await shot("confirmar-pago");
    await page.getByRole("button", { name: "Voltar sem criar" }).click();
    assert.equal(posts.filter((u) => /generate/.test(u)).length, 0);
  });
  await step("Depois de recarregar, a escolha da nuvem continua e criar volta a pedir confirmação com valor", async () => {
    await page.reload({ waitUntil: "networkidle" });
    await page.waitForFunction(() => /Na nuvem/.test(document.getElementById("summary").innerText));
    await page.locator("#go").click();
    await page.waitForSelector("#confirm[open]");
    assert.match(await page.locator("#confirm").innerText(), /Esta criação é paga/);
    await page.getByRole("button", { name: "Voltar sem criar" }).click();
    assert.equal(posts.filter((u) => /generate/.test(u)).length, 0);
  });
  await step("Restaurar padrões volta ao local e mantém o texto", async () => {
    const before = await page.locator("#prompt").inputValue();
    if (!(await page.locator("#more").evaluate((e) => e.open))) await page.locator("#more summary").click();
    await page.getByRole("button", { name: /Restaurar padrões/ }).click();
    assert.match(await page.locator("#summary").innerText(), /Neste computador/);
    assert.equal(await page.locator("#prompt").inputValue(), before);
  });
  await step("O destino local fica salvo: depois de recarregar continua neste computador", async () => {
    await page.reload({ waitUntil: "networkidle" });
    await page.waitForSelector("#where .oh-tag");
    assert.match(await page.locator("#summary").innerText(), /Neste computador/);
  });
  if (errors.length) results.push(["falhou", "Erros de JavaScript: " + errors.join(" | ")]);
  console.log(JSON.stringify({ estado: ESTADO, resultados: results }, null, 1));
  await browser.close();
})();
