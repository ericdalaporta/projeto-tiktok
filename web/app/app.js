/* TikTok Shop Studio — interface simples: Criar vídeo, Meus vídeos, Inteligências artificiais, Configurações. */
"use strict";

const tela = document.getElementById("tela");
// no app local o estúdio técnico mora dentro do laboratório (/laboratorio/estudio); no site, na raiz
const BASE = /^\/laboratorio\/estudio(\/|$)/.test(location.pathname) ? "/laboratorio/estudio" : "";
const rotaDe = (c) => (BASE && c.startsWith("/") && c !== BASE && !c.startsWith(BASE + "/")) ? BASE + c : c;
const caminhoAtual = () => location.pathname.slice(BASE.length) || "/";
const S = { estado: null, video: null, timer: null, estilo: "auto", duracao: 15, modo: null, print: null, info: "", editar: false };

// ── utilidades ──────────────────────────────────────────────────────────────────────────
function h(tag, attrs, ...filhos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "html") el.innerHTML = v;
    else el.setAttribute(k, v === true ? "" : (k === "href" && attrs["data-link"]) ? rotaDe(v) : v);
  }
  for (const f of filhos.flat(Infinity)) if (f !== null && f !== undefined && f !== false) el.append(f.nodeType ? f : String(f));
  return el;
}
const usd = (x, casas = 2) => "US$ " + Number(x || 0).toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: Math.max(casas, 2) });
const brl = (x) => "R$ " + Number(x || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const cred = (n) => `${Number(n || 0).toLocaleString("pt-BR")} crédito${n === 1 ? "" : "s"}`;
const DESCRICAO_MODO = { gratuito: "Para testar sem gastar: só cotas gratuitas e bônus promocionais comprovados. Nunca troca por um modelo pago.",
  economico: "Cenas curtas de IA a partir da foto original e fotos do produto em movimento. O menor custo.",
  equilibrado: "Mais cenas de IA, em 720p, e voz mais natural.",
  premium: "Os modelos mais caros (Kling, Veo, ElevenLabs). Para vídeos especiais." };
const modoAtual = (v) => (v && v.modo) || S.modo || S.estado.config.modo;
// preço estimado de um modo: créditos do app (com o valor em reais), bônus promocional ou créditos da conta de um
// provedor, que não são reais e são descontados lá; "sem custo" só quando nada disso existe
function precoModo(m, c) {
  const partes = [];
  if (c.creditos > 0) partes.push(m === "gratuito" ? `usa ${cred(c.creditos)} (bônus promocional)` : `≈ ${brl(c.brl)} · ${cred(c.creditos)}`);
  if (c.externo > 0) partes.push(`≈ ${c.externo} ${c.externo_unidade} da sua conta`);
  return partes.join(" + ") || "sem custo";
}

function saldoTexto() {
  return S.estado.web ? `Seu saldo: ${cred(S.estado.saldo.disponivel)}` : "";
}
// escolha da qualidade (modo), com o custo estimado para a duração escolhida
function seletorQualidade(atual, duracao, aoMudar) {
  const modos = S.estado.modos;
  return h("div", {}, h("div", { class: "grupo-titulo" }, "Qualidade"),
    h("div", { class: "escolhas qualidade", role: "radiogroup", "aria-label": "Qualidade" }, Object.entries(modos).map(([m, x]) => {
      const c = x.custo[duracao] || x.custo[15];
      const preco = !x.disponivel ? "indisponível agora" : precoModo(m, c);
      const extra = !x.disponivel ? "" : x.so_fotos ? " · somente fotos, sem cenas de IA" : x.uso_pessoal ? " · só uso pessoal" : "";
      return h("label", { title: DESCRICAO_MODO[m] || "" }, h("input", { type: "radio", name: "modo", value: m, checked: m === atual, disabled: !x.disponivel,
        onchange: () => aoMudar(m) }), h("span", {}, h("strong", {}, x.nome), " · ", h("small", { class: "custo" }, preco + extra)));
    })),
    h("p", { class: "custo", style: "margin:6px 0 0" }, DESCRICAO_MODO[atual] || ""),
    !modos[atual]?.disponivel ? h("p", { class: "msg" }, "Criação automática indisponível neste modo. Tente mais tarde.") :
      !modos[atual].modelos.voz ? h("p", { class: "msg" }, "Por enquanto, você pode criar e revisar o roteiro. A narração está indisponível.") :
      modos[atual].so_fotos ? h("p", { class: "msg" }, "Sem novas cenas de IA agora. Você ainda pode montar a foto em movimento com narração e legendas.") : "",
    modos[atual] && modos[atual].uso_pessoal ? h("p", { class: "msg erro", style: "margin:6px 0 0" }, "Teste pessoal: os clipes gratuitos da Magic Hour não podem ser usados em anúncios nem publicações comerciais.") : "");
}
const TRADUZ = [
  [/^(.*) did not accept this key.*$/i, "$1 não aceitou esta chave."],
  [/^Could not reach (.*)$/i, "Não foi possível falar com $1. Confira a internet."],
  [/says you reached a rate or usage limit/i, "O provedor disse que o limite de uso foi atingido. Espere um pouco ou confira seu plano."],
  [/balance is too low/i, "O saldo na conta do provedor é insuficiente para isto."],
  [/^Paste the whole API key\.?$/i, "Cole a chave inteira."],
  [/^The provider refused this key\.?$/i, "O provedor recusou esta chave."],
];
function traduz(msg) {
  for (const [re, pt] of TRADUZ) if (re.test(msg)) return msg.replace(re, pt);
  return msg;
}
async function api(caminho, opcoes = {}) {
  const init = { method: opcoes.method || "GET", headers: {} };
  if (opcoes.body !== undefined) { init.body = JSON.stringify(opcoes.body); init.headers["Content-Type"] = "application/json"; }
  let r;
  try { r = await fetch(caminho, init); }
  catch (_) { throw Object.assign(new Error("Sem conexão com o app. Confira se ele continua aberto e tente de novo."), { status: 0 }); }
  let data = {};
  try { data = await r.json(); } catch (_) { /* sem corpo */ }
  if (!r.ok) {
    const e = new Error(traduz((data.error && data.error.message) || `Erro ${r.status}`));
    e.status = r.status; e.code = data.error && data.error.code;
    throw e;
  }
  return data;
}
function avisar(texto) {
  const a = document.getElementById("aviso");
  a.textContent = texto; a.hidden = false;
  clearTimeout(avisar.t); avisar.t = setTimeout(() => { a.hidden = true; }, 3500);
}
async function enviarArquivo(arquivo) {
  const f = new FormData();
  f.append("file", arquivo, arquivo.name || "print.png");
  const r = await fetch("/api/v/upload", { method: "POST", body: f });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error((data.error && data.error.message) || "Não foi possível enviar o arquivo.");
  return data.url;
}
function escolherArquivo(aceita) {
  return new Promise((ok) => {
    const i = h("input", { type: "file", accept: aceita, hidden: true });
    i.addEventListener("change", () => { ok(i.files[0] || null); i.remove(); });
    document.body.append(i); i.click();
  });
}
async function baixar(url, nome) {
  if (window.pywebview && window.pywebview.api && window.pywebview.api.salvar) {
    const r = await window.pywebview.api.salvar(url, nome);
    if (r && r.ok) avisar("Salvo em " + r.caminho);
    else if (r && r.erro) avisar(r.erro);
    return;
  }
  const a = h("a", { href: url, download: nome, hidden: true });
  document.body.append(a); a.click(); a.remove();
}
function janela(...conteudo) {
  const d = h("dialog", {}, h("div", { class: "dentro" }, ...conteudo));
  document.body.append(d);
  d.addEventListener("close", () => d.remove());
  d.showModal();
  return d;
}
function estrelas(q) {
  const n = Math.round(q || 0);
  return h("span", { class: "estrelas", "aria-label": `Qualidade ${n} de 5` }, "★".repeat(n) + "☆".repeat(5 - n));
}
const TIPOS = { gratis: ["Gratuita", "gratis"], cota: ["Cota gratuita", "cota"], pago: ["Paga", "pago"], local: ["Neste computador", "gratis"] };
const etiquetaTipo = (t) => h("span", { class: "etiqueta " + (TIPOS[t] || TIPOS.pago)[1] }, (TIPOS[t] || TIPOS.pago)[0]);

// ── navegação ───────────────────────────────────────────────────────────────────────────
function ir(caminho, substituir) {
  caminho = rotaDe(caminho);
  if (substituir) history.replaceState({}, "", caminho); else history.pushState({}, "", caminho);
  mostrar();
}
document.addEventListener("click", (e) => {
  const a = e.target.closest("a[data-link]");
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault();
  ir(a.getAttribute("href"));
});
window.addEventListener("popstate", mostrar);

async function mostrar() {
  clearTimeout(S.timer);
  const p = caminhoAtual();
  const rota = p.startsWith("/videos") ? "videos" : p.startsWith("/ias") ? "ias" : p.startsWith("/configuracoes") ? "configuracoes" : "criar";
  document.querySelectorAll(".menu a").forEach((a) => {
    if (a.dataset.rota === rota) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  try {
    if (!S.estado || rota === "ias" || rota === "configuracoes") S.estado = await api("/api/v/estado");
    const visitante = S.estado.web && !S.estado.web.admin;
    document.querySelector('.menu [data-rota="ias"]').hidden = !!visitante;
    document.querySelector('.menu [data-rota="configuracoes"]').hidden = !!(visitante && !S.estado.web.tem_admin);
    if (rota === "videos") return telaVideos();
    if (rota === "ias") return telaIAs();
    if (rota === "configuracoes") return telaConfig();
    const m = p.match(/^\/video\/([0-9a-f]{32})/);
    if (m && (!S.video || S.video.id !== m[1])) { S.video = await api("/api/v/videos/" + m[1]); S.editar = false; }
    if (!m) { S.video = null; S.editar = false; S.salvando = null; }
    telaCriar();
  } catch (e) {
    tela.replaceChildren(h("div", { class: "msg erro" }, e.message));
  }
}

// ── Criar vídeo ─────────────────────────────────────────────────────────────────────────
// Etapas: 1 Produto (print + informações) → 2 Roteiro (a IA sugere; editar ou gerar outro) → 3 Narração (ouvir e aprovar)
// → 4 Vídeo (cenas e montagem) → resultado.
// seis passos: o que a pessoa faz, na ordem (Ajustes e Publicar ficam na mesma tela, no resultado)
const PASSOS = ["Produto", "Roteiro", "Narração", "Cenas", "Ajustes", "Publicar"];
const FRASES = { analise: "Entendendo seu produto...", roteiro: "Criando o conceito e o roteiro...", narracao: "Gravando a narração...",
  cenas: "Produzindo as cenas...", montagem: "Finalizando seu vídeo..." };

function passos(atual) {
  return h("ol", { class: "etapas", "aria-label": "Etapas" }, PASSOS.map((n, i) =>
    h("li", { class: i < atual ? "feito" : i === atual ? "agora" : "", "aria-current": i === atual ? "step" : null }, h("span", {}, i + 1), n)));
}

function telaCriar() {
  const v = S.video;
  if (!v) return telaInicio();
  const j = v.job || {};
  if (j.rodando && j.fase === "video") return telaProgresso();
  if (j.rodando && !v.roteiro) return telaLendo();
  if (!v.roteiro) return telaProduto();
  if (!v.aprovada || j.rodando || S.editar) return telaRoteiro();
  if (v.render) return telaResultado();
  return telaVideo();
}

function cabecalho(atual, sub) {
  return [h("h1", {}, "Criar vídeo"), h("p", { class: "sub" }, sub), passos(atual)];
}

// 1. print e informações ──────────────────────────────────────────────────────────────────
function telaInicio() {
  const e = S.estado;
  const pronto = S.print?.url && e.modos[modoAtual()]?.disponivel;
  const info = h("textarea", { id: "info", rows: 4, maxlength: 1500, placeholder: "Ex.: preço promocional, frete grátis, kit com 2 unidades, cores disponíveis, para quem é..." }, S.info || "");
  info.addEventListener("input", () => { S.info = info.value; });
  const botao = h("button", { class: "botao principal grande", disabled: !pronto, onclick: comecar }, S.print && !S.print.url ? "Enviando o print..." : "Criar roteiro");
  tela.replaceChildren(...cabecalho(0, "Envie uma foto ou um print do produto. Revise o roteiro, ouça a narração e aprove antes de gerar o vídeo."),
    h("div", { class: "criar" }, S.print ? previaPrint() : zonaSolta(),
      h("div", { class: "cartao opcoes" },
        h("label", { class: "campo" }, "Informações adicionais (opcional)", info,
          h("span", { class: "custo" }, "Use para o que não aparece no print. O roteiro só usa o print e o que você escrever aqui.")),
        h("div", {}, h("div", { class: "grupo-titulo" }, "Estilo do vídeo"),
          radios("estilo", Object.entries(e.estilos).map(([k, n]) => [k, k === "auto" ? "Automático (recomendado)" : n]), S.estilo, (x) => { S.estilo = x; })),
        h("div", {}, h("div", { class: "grupo-titulo" }, "Duração"),
          radios("duracao", e.duracoes.map((d) => [d, d + " segundos"]), S.duracao, (x) => { S.duracao = Number(x); telaInicio(); })),
        seletorQualidade(modoAtual(), S.duracao, (m) => { S.modo = m; telaInicio(); }),
        botao,
        h("p", { class: "custo" }, "Você revisa o roteiro e ouve a narração antes de gerar o vídeo.", e.web ? " " + saldoTexto() + "." : ""))));
}

function previaPrint() {
  return h("div", { class: "cartao previa" }, h("img", { src: S.print.previa, alt: "Print do produto" }),
    h("div", { class: "linha-botoes" }, h("button", { class: "botao pequeno", onclick: () => { S.print = null; telaInicio(); } }, "Trocar print")));
}

function zonaSolta() {
  const z = h("div", { class: "solta", tabindex: "0", role: "button", "aria-label": "Enviar foto ou print do produto" },
    h("div", { class: "icone", html: '<svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="9" cy="9" r="2"/><path d="m21 15-5-5L5 21"/></svg>' }),
    h("strong", {}, "Envie uma foto ou um print"),
    h("span", {}, "Pressione ", h("kbd", {}, "Ctrl"), " + ", h("kbd", {}, "V"), ", arraste a imagem ou clique para escolher."),
    h("span", { class: "custo" }, "Prefira uma foto vertical com o produto inteiro e sem dados pessoais."),
  );
  const abrir = async () => { const f = await escolherArquivo("image/png,image/jpeg,image/webp"); if (f) receberPrint(f); };
  z.addEventListener("click", abrir);
  z.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); abrir(); } });
  z.addEventListener("dragover", (e) => { e.preventDefault(); z.classList.add("sobre"); });
  z.addEventListener("dragleave", () => z.classList.remove("sobre"));
  z.addEventListener("drop", (e) => {
    e.preventDefault(); z.classList.remove("sobre");
    const f = [...e.dataTransfer.files].find((x) => x.type.startsWith("image/"));
    if (f) receberPrint(f); else avisar("Solte uma imagem (PNG, JPG ou WEBP).");
  });
  return z;
}

document.addEventListener("paste", (e) => {
  const rota = caminhoAtual();
  if (!(rota === "/" || rota === "/criar") || S.video) return;
  if (e.target.closest && e.target.closest("input, textarea")) return;
  const item = [...(e.clipboardData ? e.clipboardData.items : [])].find((i) => i.type.startsWith("image/"));
  if (!item) return;
  e.preventDefault();
  receberPrint(item.getAsFile());
});

async function receberPrint(arquivo) {
  const esta = { previa: URL.createObjectURL(arquivo), url: "" };
  S.print = esta;
  telaInicio();
  try {
    esta.url = await enviarArquivo(arquivo);
  } catch (e) { avisar(e.message); if (S.print === esta) S.print = null; }
  if (S.print === esta && !S.video && /^\/(criar)?$/.test(caminhoAtual())) telaInicio();
}

async function comecar() {
  if (!S.print || !S.print.url) return;
  try {
    let corpo = { print: S.print.url, info: S.info || "", estilo: S.estilo, duracao: S.duracao, modo: modoAtual() };
    // a leitura do print e o primeiro roteiro também custam: a pessoa confirma antes de qualquer chamada
    const p = await api("/api/v/videos/plano", { method: "POST", body: corpo });
    if (p.total.precisa_confirmar) {
      if (!(await confirmarCusto(p))) return;
      corpo = { ...corpo, confirmado: true, max_creditos: p.total.creditos, max_externo: p.total.externo || 0 };
    }
    S.video = await api("/api/v/videos", { method: "POST", body: corpo });
    S.print = null; S.info = "";
    history.pushState({}, "", rotaDe("/video/" + S.video.id));
    telaCriar(); acompanhar();
  } catch (e) { avisar(e.message); }
}

function telaLendo() {
  const v = S.video, j = v.job || {};
  const ordem = ["analise", "roteiro"];
  const atual = ordem.indexOf(j.etapa);
  tela.replaceChildren(...cabecalho(1, "A IA está lendo o print e escrevendo o roteiro."),
    h("div", { class: "cartao progresso" }, h("div", { class: "girar" }),
      h("p", { class: "frase", "aria-live": "polite" }, j.mensagem || FRASES[j.etapa] || "Preparando..."),
      h("ol", { class: "passos" }, ordem.map((et, i) => h("li", { class: i < atual ? "feito" : i === atual ? "agora" : "" }, FRASES[et].replace("...", ""))))));
  acompanhar();
}

// produto sem roteiro (a leitura falhou ou não há IA): corrigir os dados e pedir o roteiro
function telaProduto() {
  const v = S.video;
  tela.replaceChildren(...cabecalho(0, "Confira os dados do produto e peça o roteiro."),
    h("div", { class: "criar" }, painelProduto(v),
      h("div", { class: "cartao opcoes" },
        h("label", { class: "campo" }, "Informações adicionais (opcional)", h("textarea", { name: "info", rows: 4, maxlength: 1500 }, v.info || "")),
        h("div", {}, h("div", { class: "grupo-titulo" }, "Estilo do vídeo"),
          radios("estilo", Object.entries(S.estado.estilos).map(([k, n]) => [k, k === "auto" ? "Automático (recomendado)" : n]), v.estilo, (x) => mudar({ estilo: x }))),
        h("div", {}, h("div", { class: "grupo-titulo" }, "Duração"),
          radios("duracao", S.estado.duracoes.map((d) => [d, d + " segundos"]), v.duracao, async (x) => { await mudar({ duracao: Number(x) }); telaProduto(); })),
        seletorQualidade(modoAtual(v), v.duracao, async (m) => { await mudar({ modo: m }); telaProduto(); }),
        h("button", { class: "botao principal grande", onclick: () => gerar("roteiro") }, "Escrever roteiro"))));
}

function painelProduto(v) {
  const p = v.produto;
  const painel = h("div", { class: "cartao painel-produto dados" }, h("div", { class: "print" }, h("img", { src: v.print, alt: "Print enviado" }),
    h("div", {}, h("h2", {}, p.nome || "Confira os dados do produto"),
      h("p", { class: "custo" }, v.analise ? "Lido pela IA. Corrija o que precisar: o roteiro usa só estas informações." : "Preencha os dados do produto."))));
  if (v.job && v.job.erro && !v.job.rodando) painel.append(h("div", { class: "msg erro" }, traduz(v.job.erro)));
  const campo = (rotulo, nome, valor, extra = {}) => h("label", { class: "campo" }, rotulo, h("input", { type: "text", name: nome, value: valor || "", ...extra }));
  const lista = (rotulo, nome, itens, dica) => h("label", { class: "campo" }, rotulo, h("textarea", { name: nome, rows: 3, placeholder: dica }, (itens || []).join("\n")));
  painel.append(
    h("div", { class: "grade2" }, campo("Nome do produto", "nome", p.nome), campo("Preço (como aparece)", "preco", p.preco, { placeholder: "Vazio = não falar de preço" })),
    lista("Características (uma por linha)", "caracteristicas", p.caracteristicas, "Ex.: Aço inox, 750 ml"),
    lista("Benefícios (uma por linha)", "beneficios", p.beneficios, "Só o que o anúncio afirma"),
  );
  if (p.observacoes) painel.append(h("div", { class: "msg" }, "Confira: " + p.observacoes));
  if (v.produto_img) painel.append(h("div", {}, h("div", { class: "grupo-titulo" }, "Foto do produto usada nas cenas"),
    h("div", { class: "linha-botoes", style: "align-items:flex-start" }, h("img", { class: "recorte", src: v.produto_img, alt: "Produto recortado", style: "width:140px" }),
      h("button", { class: "botao pequeno", onclick: () => ajustarRecorte(v) }, "Ajustar recorte"))));
  return painel;
}

function dadosDoPainel() {
  const f = (n) => tela.querySelector(`[name="${n}"]`);
  if (!f("nome")) return null;
  const linhas = (n) => f(n).value.split("\n").map((s) => s.trim()).filter(Boolean);
  const out = { produto: { nome: f("nome").value.trim(), preco: f("preco").value.trim(), caracteristicas: linhas("caracteristicas"), beneficios: linhas("beneficios") } };
  if (f("info")) out.info = f("info").value;
  return out;
}

function radios(nome, opcoes, atual, aoMudar) {
  return h("div", { class: "escolhas", role: "radiogroup" }, opcoes.map(([valor, rotulo]) =>
    h("label", {}, h("input", { type: "radio", name: nome, value: valor, checked: String(valor) === String(atual), onchange: () => aoMudar(valor) }), h("span", {}, rotulo))));
}

async function mudar(campos) {
  if (!S.video) return;
  try { S.video = await api("/api/v/videos/" + S.video.id, { method: "PATCH", body: { ...(dadosDoPainel() || {}), ...campos } }); }
  catch (e) { avisar(e.message); }
}

// 2 e 3. roteiro e narração ────────────────────────────────────────────────────────────────
function telaRoteiro() {
  const v = S.video, rot = v.roteiro, j = v.job || {};
  const escrevendo = j.rodando && j.fase === "roteiro";
  const gravando = j.rodando && j.fase === "narracao";
  const salvarRoteiro = () => {
    const cenas = [...tela.querySelectorAll("[data-cena]")].map((el) => ({ id: el.dataset.cena,
      narracao: el.querySelector('[name="narracao"]').value, texto_tela: el.querySelector('[name="texto_tela"]').value }));
    // a próxima ação (gravar, aprovar, gerar) espera este salvamento terminar
    const gancho = document.getElementById("gancho").value;
    S.salvando = Promise.resolve(S.salvando).then(async () => {
      try {
        const salvo = await api("/api/v/videos/" + v.id, { method: "PATCH", body: { roteiro: { gancho, cenas } } });
        if (S.video?.id !== v.id) return false;
        S.video = salvo;
        const n = document.getElementById("narracao");
        if (n) n.replaceWith(cartaoNarracao());
        document.getElementById("conferencia")?.replaceWith(conferencia(salvo));
        return true;
      } catch (e) { avisar(e.message); return false; }
    });
    return S.salvando;
  };
  const roteiro = h("div", { class: "cartao dados roteiro" + (escrevendo ? " ocupado" : "") },
    h("div", { class: "linha-botoes", style: "justify-content:space-between" }, h("h2", { style: "margin:0" }, "Roteiro"),
      rot.estrategia ? h("span", { class: "etiqueta cota" }, rot.estrategia) : ""),
    h("p", { class: "custo" }, rot.angulo ? "A ideia: " + rot.angulo.replace(/[.\s]*$/, ". ") + "Edite à vontade: as mudanças são salvas sozinhas."
      : "Sugerido pela IA para prender nos primeiros segundos. Edite à vontade: as mudanças são salvas sozinhas."),
    h("label", { class: "campo" }, "Gancho na tela (começo do vídeo)", h("input", { type: "text", id: "gancho", value: rot.gancho || "", maxlength: 60, onchange: salvarRoteiro })),
    h("ol", { class: "falas" }, rot.cenas.map((c, i) => h("li", { "data-cena": c.id },
      h("div", { class: "num" }, i === 0 ? "Cena 1 · gancho" : `Cena ${i + 1}`),
      h("label", { class: "campo" }, "Fala", h("textarea", { name: "narracao", rows: 2, maxlength: 400, onchange: salvarRoteiro }, c.narracao)),
      h("label", { class: "campo" }, "Texto na tela (opcional)", h("input", { type: "text", name: "texto_tela", value: c.texto_tela || "", maxlength: 60, onchange: salvarRoteiro }))))),
    conferencia(v),
    h("div", { class: "linha-botoes" },
      h("button", { class: "botao", disabled: j.rodando, onclick: () => gerar("roteiro") }, "Gerar outro roteiro")),
    escrevendo ? h("div", { class: "sobreposto" }, h("div", { class: "girar" }), h("p", { class: "frase" }, FRASES.roteiro)) : "");
  const produto = h("details", { class: "cartao" }, h("summary", {}, "Dados do produto e informações adicionais"),
    h("div", { class: "dados", style: "margin-top:12px" }, painelProduto(v),
      h("label", { class: "campo" }, "Informações adicionais", h("textarea", { name: "info", rows: 3, maxlength: 1500 }, v.info || "")),
      h("div", {}, h("div", { class: "grupo-titulo" }, "Estilo do vídeo"),
        radios("estilo", Object.entries(S.estado.estilos).map(([k, n]) => [k, k === "auto" ? "Automático (recomendado)" : n]), v.estilo, (x) => mudar({ estilo: x }))),
      h("div", { class: "linha-botoes" }, h("button", { class: "botao", disabled: j.rodando, onclick: async () => { await mudar({}); gerar("roteiro"); } }, "Salvar e gerar outro roteiro"))));
  tela.replaceChildren(...cabecalho(v.narracao_atual ? 2 : 1, "Revise o roteiro, grave a narração e ouça antes de aprovar."),
    h("div", { class: "criar" }, h("div", { class: "dados" }, roteiro, produto), cartaoNarracao()));
  if (escrevendo || gravando) acompanhar();
}

// conferência do roteiro feita no próprio app, sem IA e sem custo: o que não tem apoio nos dados do produto
function conferencia(v) {
  const itens = v.validacao || [], rot = v.roteiro || {}, e = v.entendimento;
  const graves = itens.filter((x) => x.gravidade === "grave"), avisos = itens.filter((x) => x.gravidade === "aviso");
  const caixa = h("div", { id: "conferencia", class: "conferencia" });
  caixa.append(graves.length ? h("div", { class: "msg erro" }, h("strong", {}, "Afirmações sem apoio nos dados do produto. "), "Corrija antes de gravar a narração:",
    h("ul", {}, graves.map((x) => h("li", {}, x.descricao))))
    : h("p", { class: "custo", style: "margin:0" }, "Conferido no app: nenhum número, oferta ou benefício fora dos dados do produto."));
  if (avisos.length) caixa.append(h("div", { class: "msg atencao" }, h("ul", {}, avisos.map((x) => h("li", {}, x.descricao)))));
  if ((rot.ajustes || []).length) caixa.append(h("details", {}, h("summary", { class: "custo" }, `Ajustes automáticos (${rot.ajustes.length})`),
    h("ul", { class: "custo" }, rot.ajustes.map((x) => h("li", {}, x.descricao)))));
  if ((rot.ganchos_considerados || []).length) caixa.append(h("details", {}, h("summary", { class: "custo" }, "Outros ganchos considerados"),
    h("ul", { class: "custo" }, rot.ganchos_considerados.map((x) => h("li", {}, x)))));
  if (e) caixa.append(entendido(e));
  return caixa;
}

function entendido(e) {
  const lista = (rotulo, xs) => (xs && xs.length) ? h("div", {}, h("strong", {}, rotulo + ": "), xs.join("; ")) : "";
  const r = e.risco || {};
  const nivel = { alto: "alto", medio: "médio", baixo: "baixo" }[r.nivel] || r.nivel;
  return h("details", {}, h("summary", { class: "custo" }, `O que o app entendeu do produto · ${e.categoria_nome}`),
    h("div", { class: "custo entendido" },
      h("p", {}, h("strong", {}, "Lido no print (verificado)")),
      lista("Características", e.verificado.caracteristicas), lista("Benefícios do anúncio", e.verificado.beneficios),
      e.verificado.marca ? h("div", {}, h("strong", {}, "Marca e textos: "), e.verificado.marca) : "",
      lista("Detalhes visíveis", e.verificado.diferenciais),
      e.verificado.informado ? h("div", {}, h("strong", {}, "Informado por você: "), e.verificado.informado) : "",
      h("p", {}, h("strong", {}, "Típico da categoria (inferido, não é afirmado no vídeo)")),
      e.inferido.publico ? h("div", {}, h("strong", {}, "Público provável: "), e.inferido.publico) : "",
      lista("Dúvidas de quem compra", e.inferido.duvidas), lista("O que dá para mostrar", e.inferido.demonstracoes),
      h("p", {}, h("strong", {}, `Dificuldade para a IA de vídeo: ${nivel}`), r.explicacao && r.explicacao.length ? " (" + r.explicacao.join(", ") + ")" : "",
        r.nivel === "alto" ? ". As cenas usam movimentos curtos, sem girar o produto nem mostrar lados que a foto não tem." : ""),
      h("div", {}, h("strong", {}, "Nunca afirmado sem dados: "), e.evitar)));
}

function cartaoNarracao() {
  const v = S.video, j = v.job || {}, n = v.narracao;
  const gravando = j.rodando && j.fase === "narracao";
  const vozes = radios("voz", [["feminina", "Voz feminina"], ["masculina", "Voz masculina"]], v.voz || "feminina", async (x) => {
    await mudar({ voz: x }); document.getElementById("narracao").replaceWith(cartaoNarracao()); });
  const corpo = [];
  if (gravando) corpo.push(h("div", { class: "progresso-linha" }, h("div", { class: "girar" }), h("span", { class: "frase" }, FRASES.narracao)));
  else if (n && v.narracao_atual) {
    const botao = h("button", { class: "botao principal", onclick: aprovar, disabled: !v.aprovada }, v.aprovada ? "Continuar para o vídeo" : "Aprovar narração");
    corpo.push(h("audio", { src: n.url, controls: true, preload: "auto", style: "width:100%", onended: () => { botao.disabled = false; } }),
      h("p", { class: "custo" }, "Duração da voz: " + Number(n.dur).toFixed(1).replace(".", ",") + " s"),
      v.aprovada ? h("div", { class: "msg ok" }, "Narração aprovada.") : h("p", { class: "custo" }, "Ouça até o fim. Se gostar, aprove para gerar o vídeo."),
      h("div", { class: "linha-botoes" },
        botao,
        h("button", { class: "botao", onclick: () => gerar("narracao") }, "Gravar de novo")));
  } else {
    if (n) corpo.push(h("div", { class: "msg" }, "O roteiro ou a voz mudou depois da última narração. Grave de novo."));
    const voz = S.estado.modos[modoAtual(v)]?.modelos.voz;
    corpo.push(h("button", { class: "botao principal grande", disabled: j.rodando || !voz, onclick: () => gerar("narracao") }, voz ? "Gravar narração" : "Narração indisponível agora"));
  }
  if (j.erro && !j.rodando && j.fase === "narracao") corpo.push(h("div", { class: "msg erro" }, traduz(j.erro)));
  return h("div", { class: "cartao opcoes", id: "narracao" }, h("h2", { style: "margin:0" }, "Narração"), vozes, ...corpo);
}

async function aprovar() {
  if (S.salvando && !await S.salvando) return avisar("Edite novamente a fala para salvar antes de aprovar.");
  try {
    if (!S.video.aprovada) S.video = await api(`/api/v/videos/${S.video.id}/narracao/aprovar`, { method: "POST" });
    S.editar = false; telaCriar();
  } catch (e) { avisar(e.message); }
}

// 4. vídeo ─────────────────────────────────────────────────────────────────────────────────
function telaVideo() {
  const v = S.video, j = v.job || {};
  const custo = h("p", { class: "custo", id: "custo" }, "Calculando o custo...");
  tela.replaceChildren(...cabecalho(3, "Tudo pronto para produzir as cenas e montar o vídeo."),
    h("div", { class: "criar" },
      h("div", { class: "cartao dados" }, h("h2", { style: "margin:0" }, v.roteiro.titulo || v.produto.nome),
        h("p", { class: "custo" }, `${v.roteiro.cenas.length} cenas · cerca de ${v.duracao} s · ${S.estado.estilos[v.roteiro.estilo] || v.roteiro.estilo}`),
        h("audio", { src: v.narracao.url, controls: true, preload: "metadata", style: "width:100%" }),
        h("ol", { class: "falas resumo" }, v.roteiro.cenas.map((c) => h("li", {}, c.narracao))),
        h("div", { class: "linha-botoes" }, h("button", { class: "botao pequeno", onclick: () => { S.editar = true; telaCriar(); } }, "Voltar ao roteiro"))),
      h("div", { class: "cartao opcoes" },
        h("h2", { style: "margin:0" }, "Gerar o vídeo"),
        h("p", {}, (S.estado.modos[modoAtual(v)] || {}).so_fotos ? "Somente fotos: a foto do produto em movimento, com narração e legendas (1080×1920), sem cenas de IA."
          : "Cenas curtas de IA a partir da foto do produto, intercaladas com a foto em movimento, narração e legendas (1080×1920)."),
        seletorQualidade(modoAtual(v), v.duracao, async (m) => { await mudar({ modo: m }); telaVideo(); }),
        j.erro ? h("div", { class: "msg erro" }, traduz(j.erro)) : "",
        h("button", { class: "botao principal grande", onclick: () => gerar("video") }, "Gerar meu vídeo"), custo)));
  estimar(v, custo);
}

async function estimar(v, el) {
  try {
    const p = await api(`/api/v/videos/${v.id}/plano`, { method: "POST", body: { fase: "video" } });
    const partes = [];
    if (p.total.creditos > 0) partes.push(`até ${cred(p.total.creditos)} (≈ ${brl(p.total.brl)})`);
    if (p.total.externo > 0) partes.push(`≈ ${p.total.externo} ${p.total.externo_unidade} da sua conta`);
    const custo = partes.length ? "Custo: " + partes.join(" + ") : "Sem custo";
    el.replaceChildren(p.escolha.video ? `${custo} · cenas de IA com ${p.escolha.video}.` : "Sem IA de vídeo agora: o vídeo sai com as fotos do produto em movimento, sem custo.",
      S.estado.web ? ` Saldo: ${cred(p.saldo.disponivel)}.` : "",
      p.alternativa ? ` Sua conta tem ${p.alternativa.saldo} ${p.alternativa.unidade}, menos que o plano: ao gerar, você escolhe um plano menor.` : "");
  } catch (e) { el.textContent = e.message; }
}

async function gerar(fase, etapas = []) {
  if (S.salvando && !await S.salvando) return avisar("Edite novamente a fala para salvar antes de gerar.");
  const v = S.video;
  if (!v) return;
  try {
    if (dadosDoPainel() && fase === "roteiro") S.video = await api("/api/v/videos/" + v.id, { method: "PATCH", body: dadosDoPainel() });
    let p = await api(`/api/v/videos/${v.id}/plano`, { method: "POST", body: { fase, etapas } });
    let corpo = { fase, etapas };
    if (p.alternativa) {               // saldo da conta do provedor menor que o plano: a pessoa escolhe, nada muda sozinho
      if (!(await escolherAlternativa(p.alternativa))) return;
      corpo.foto_nas_cenas = p.alternativa.foto_nas_cenas;
      p = { ...p, itens: p.alternativa.itens, total: p.alternativa.total,
        cenas: (p.cenas || []).map((c) => p.alternativa.cenas_foto.includes(c.cena) ? { ...c, como: "foto", motivo: "plano menor que você escolheu (saldo)" } : c) };
    }
    if (fase === "video" && !p.escolha.video) {
      if (!window.confirm("Não há geração de cenas de IA disponível. Montar com a foto, a voz e os clipes já existentes?")) return;
      corpo.sem_novos_clipes = true;
    }
    if (p.total.precisa_confirmar) {
      if (!(await confirmarCusto(p))) return;
      corpo = { ...corpo, confirmado: true, max_creditos: p.total.creditos, max_externo: p.total.externo || 0 };
    }
    S.video = await api(`/api/v/videos/${v.id}/gerar`, { method: "POST", body: corpo });
    if (p.total.creditos > 0) api("/api/v/estado").then((e) => { S.estado = e; }).catch(() => {});
    if (fase === "video") S.editar = false;
    telaCriar(); acompanhar();
  } catch (e) {
    if (e.status === 401 && (!S.estado.web || S.estado.web.admin)) janela(h("h2", {}, "Falta uma inteligência artificial"), h("p", {}, e.message),
      h("div", { class: "linha-botoes" }, h("a", { class: "botao principal", href: "/ias", "data-link": true, onclick: (ev) => ev.target.closest("dialog").close() }, "Ver inteligências artificiais"),
        h("button", { class: "botao", onclick: (ev) => ev.target.closest("dialog").close() }, "Fechar")));
    else avisar(e.message);
  }
}

function escolherAlternativa(a) {
  const lista = (n) => n.length ? n.map((x) => "cena " + x).join(", ") : "nenhuma";
  return new Promise((ok) => {
    const d = janela(
      h("h2", {}, "Saldo menor que o plano"),
      h("p", {}, `Sua conta tem ${a.saldo} ${a.unidade}; este vídeo usaria cerca de ${a.precisa}. Nada foi enviado.`),
      h("p", {}, a.cenas_ia.length ? `Plano menor: vídeo de IA em ${lista(a.cenas_ia)} (as mais importantes, começando pelo gancho) e a foto do produto em movimento em ${lista(a.cenas_foto)}, sem custo. Usa cerca de ${a.total.externo} ${a.unidade}.`
        : `O saldo não cobre nenhuma cena de IA. Plano menor: a foto do produto em movimento em ${lista(a.cenas_foto)}, com narração e legendas, sem custo.`),
      h("p", { class: "custo" }, "Você pode voltar e trocar de modo, ou depois desmarcar “usar a foto” em cada cena."),
      h("div", { class: "linha-botoes", style: "margin-top:16px" },
        h("button", { class: "botao principal", onclick: () => { d.returnValue = "sim"; d.close(); } }, "Ver o custo do plano menor"),
        h("button", { class: "botao", onclick: () => d.close() }, "Voltar")));
    d.addEventListener("close", () => ok(d.returnValue === "sim"));
  });
}

const COMO = { ia: "vídeo de IA novo", clipe: "clipe que já existe", arquivo: "seu arquivo", foto: "foto do produto em movimento" };

// de onde sai cada custo: créditos da conta do provedor (não são reais), bônus promocional, valor pago estimado
function tipoDeCusto(i, modo) {
  const [texto, classe] = i.externo > 0 ? ["Créditos do provedor (não são reais)", "cota"]
    : i.tipo === "pago" ? (modo === "gratuito" ? ["Bônus promocional", "cota"] : ["Pago · estimativa máxima", "pago"])
    : i.tipo === "gratuito" ? ["Cota gratuita", "gratis"] : ["Neste computador", "gratis"];
  return h("div", {}, h("span", { class: "etiqueta " + classe }, texto));
}

function confirmarCusto(p) {
  const web = S.estado.web;
  const falta = web && p.saldo.bloqueia && p.saldo.disponivel < p.total.creditos;
  const semCusto = p.itens.filter((i) => !(i.creditos > 0 || i.externo > 0)).map((i) => i.rotulo);
  return new Promise((ok) => {
    const d = janela(
      h("h2", {}, "Confirme o custo"),
      h("p", {}, p.escolha.modo === "gratuito" ? "Uso de bônus promocional e créditos internos. O valor em reais é uma referência." :
        web ? "Créditos que esta etapa usa, no máximo. Se custar menos, você paga menos." : "Estas etapas são cobradas pelos provedores, nas suas contas. Valores máximos estimados:"),
      h("table", {}, h("tbody", {}, p.itens.filter((i) => i.creditos > 0 || i.externo > 0).map((i) =>
        h("tr", {}, h("td", {}, i.rotulo, h("div", { class: "custo" }, `${i.ia}${i.provedor ? " · " + i.provedor : ""}`), tipoDeCusto(i, p.escolha.modo)),
          h("td", {}, i.creditos > 0 ? cred(i.creditos) : "", i.externo > 0 ? h("div", { class: "custo" }, `${i.externo} ${i.externo_unidade}`) : ""))),
        // só créditos da conta do provedor: o total mostra esses créditos (e não "0 créditos ≈ R$ 0,00")
        h("tr", {}, h("td", {}, h("strong", {}, "Total")), p.total.creditos > 0 || !p.total.externo
          ? h("td", {}, h("strong", {}, cred(p.total.creditos)), h("div", { class: "custo" }, "≈ " + brl(p.total.brl)),
            p.total.externo > 0 ? h("div", { class: "custo" }, `+ ${p.total.externo} ${p.total.externo_unidade} da sua conta`) : "")
          : h("td", {}, h("strong", {}, `${p.total.externo} ${p.total.externo_unidade}`), h("div", { class: "custo" }, "da sua conta no provedor · R$ 0,00 no app"))))),
      semCusto.length ? h("p", { class: "custo" }, "Sem custo nesta etapa: " + semCusto.join("; ") + ".") : "",
      p.cenas && p.cenas.length ? h("details", { class: "cenas-plano" }, h("summary", { class: "custo" }, "Como cada cena será feita"),
        h("ul", {}, p.cenas.map((c) => h("li", {}, h("strong", {}, `Cena ${c.cena}`), ` · ${c.papel}: ${COMO[c.como] || c.como}`,
          h("div", { class: "custo" }, c.motivo))))) : "",
      h("p", { class: "custo" }, "Valores estimados antes de gerar (o máximo). O consumo informado por cada provedor fica registrado depois, sem cobrar de novo o que já foi pago."),
      web ? h("p", { class: falta ? "msg erro" : "custo" }, falta ? `Saldo insuficiente: você tem ${cred(p.saldo.disponivel)}.` : `Seu saldo: ${cred(p.saldo.disponivel)}.`) : "",
      h("div", { class: "linha-botoes", style: "margin-top:16px" },
        h("button", { class: "botao principal", disabled: falta, onclick: () => { d.returnValue = "sim"; d.close(); } },
          p.total.creditos > 0 || !p.total.externo ? `Gerar (${cred(p.total.creditos)})` : `Gerar (${p.total.externo} ${p.total.externo_unidade})`),
        h("button", { class: "botao", onclick: () => d.close() }, "Voltar")));
    d.addEventListener("close", () => ok(d.returnValue === "sim"));
  });
}

const ESTADO_CENA = { "na fila": "na fila", gerando: "gerando com IA", salvando: "salvando o clipe", revisando: "revisando a qualidade (grátis)", pronta: "pronta", falhou: "falhou" };

function telaProgresso() {
  const v = S.video, j = v.job || {};
  const ordem = j.local ? ["montagem"] : ["cenas", "montagem"];
  const atual = ordem.indexOf(j.etapa);
  const cenas = j.cenas || {};
  const lista = Object.keys(cenas).length && !j.local ? h("ul", { class: "estados-cena" }, (v.roteiro.cenas || []).filter((c) => cenas[c.id]).map((c) =>
    h("li", { class: "estado-" + cenas[c.id].replace(/\s/g, "-") }, `Cena ${v.roteiro.cenas.indexOf(c) + 1}: ${ESTADO_CENA[cenas[c.id]] || cenas[c.id]}`))) : "";
  tela.replaceChildren(...cabecalho(j.local ? 4 : 3, j.local ? "Montando de novo no app, sem IA e sem custo." : "Produzindo o seu vídeo."), h("div", { class: "cartao progresso" },
    h("div", { class: "girar" }),
    h("p", { class: "frase", "aria-live": "polite" }, j.mensagem || FRASES[j.etapa] || "Preparando..."),
    h("p", { class: "custo" }, j.local ? "Usa os clipes, a foto e a narração que já existem." : "Pode levar alguns minutos. Você pode deixar esta página aberta e voltar depois."),
    h("ol", { class: "passos" }, ordem.map((et, i) => h("li", { class: i < atual ? "feito" : i === atual ? "agora" : "" }, FRASES[et].replace("...", "")))),
    lista,
    j.local ? "" : h("div", { class: "linha-botoes", style: "justify-content:center;margin-top:24px" },
      h("button", { class: "botao", onclick: async () => { await api(`/api/v/videos/${v.id}/parar`, { method: "POST" }); avisar("Parando depois da etapa atual..."); } }, "Parar"))));
  acompanhar();
}

// consulta o andamento e só redesenha quando a etapa muda (para não apagar o que a pessoa está digitando)
function acompanhar() {
  clearTimeout(S.timer);
  S.timer = setTimeout(async () => {
    if (!S.video) return;
    const id = S.video.id;
    try {
      const antes = S.video.job || {};
      const novo = await api("/api/v/videos/" + id);
      if (!S.video || S.video.id !== id) return;
      S.video = novo;
      const j = novo.job || {};
      if (j.rodando !== antes.rodando || j.etapa !== antes.etapa || JSON.stringify(j.cenas || {}) !== JSON.stringify(antes.cenas || {})) {
        if (!j.rodando && j.erro) avisar(traduz(j.erro));
        telaCriar();
      } else if (j.rodando) acompanhar();
    } catch (e) { avisar(e.message); }
  }, 1500);
}

function telaResultado() {
  const v = S.video, r = v.render, rot = v.roteiro;
  const nome = ((v.produto.nome || "video").normalize("NFD").replace(/[^\w\s-]/g, "").trim().replace(/\s+/g, "-").toLowerCase() || "video") + ".mp4";
  const post = [rot.legenda_post, (rot.hashtags || []).join(" ")].filter(Boolean).join("\n\n");
  const erro = v.job && v.job.erro;
  const web = S.estado.web;
  tela.replaceChildren(
    h("h1", {}, v.atual ? "Seu vídeo está pronto" : "Seu vídeo"),
    h("p", { class: "sub" }, `${v.produto.nome} · ${Math.round(r.dur)} s · ${r.w}×${r.h} · estilo ${S.estado.estilos[rot.estilo] || rot.estilo}`),
    passos(v.atual ? 5 : 4),
    web ? h("p", { class: "msg", style: "margin-bottom:16px" }, `Baixe o MP4: os arquivos ficam neste site por ${web.ttl_horas} horas.`) : "",
    erro ? h("div", { class: "msg erro", style: "margin-bottom:16px" }, traduz(erro)) : "",
    v.uso_pessoal ? h("div", { class: "msg erro", style: "margin-bottom:16px" }, "Somente para uso pessoal: este vídeo tem clipes do plano gratuito da Magic Hour, que não permite uso comercial. Não publique como anúncio.") : "",
    !v.atual ? h("div", { class: "msg", style: "margin-bottom:16px" }, "Você mudou algo depois da última montagem. ",
      h("button", { class: "botao pequeno", onclick: () => gerar("video") }, "Atualizar o vídeo")) : "",
    h("div", { class: "resultado" },
      h("div", {}, h("video", { class: "tela916", src: r.url, controls: true, playsinline: true, preload: "metadata" }),
        h("div", { class: "linha-botoes", style: "margin-top:14px" },
          h("button", { class: "botao principal", onclick: () => baixar(r.url, nome) }, "Baixar MP4"),
          h("button", { class: "botao", onclick: () => baixar(`/api/v/videos/${v.id}/legendas.srt`, nome.replace(".mp4", ".srt")) }, "Legendas (.srt)"))),
      h("div", { class: "dados" },
        h("div", { class: "cartao" }, h("h3", {}, "Texto para a publicação"),
          h("textarea", { rows: 5, readonly: true }, post),
          h("div", { class: "linha-botoes", style: "margin-top:10px" },
            h("button", { class: "botao pequeno", onclick: () => navigator.clipboard.writeText(post).then(() => avisar("Texto copiado.")) }, "Copiar texto"),
            h("a", { class: "botao pequeno", href: "/criar", "data-link": true, onclick: () => { S.video = null; } }, "Criar outro vídeo"))),
        edicaoLocal(v),
        anterioresDaMontagem(v),
        h("div", { class: "linha-botoes" },
          h("button", { class: "botao", onclick: () => { S.editar = true; telaCriar(); } }, "Voltar ao roteiro e à narração"),
          h("button", { class: "botao perigo", onclick: () => apagar(v) }, "Excluir vídeo")))));
}

const segundosDaCena = (v, i) => { const l = (v.narracao && v.narracao.limites || [])[i]; return l ? (l.fim - l.ini) : null; };
const fmt1 = (x) => Number(x).toFixed(1).replace(".", ",");

// mudanças que o app aplica sozinho, sem IA e sem custo (legenda, volumes, movimento da foto, textos, versão da cena)
function edicaoLocal(v) {
  const rot = v.roteiro, e = { legenda: "padrao", voz: 1, ambiente: 0.14, animacao: null, ...(v.edicao || {}) };
  const opcoes = (nome, mapa, atual) => h("select", { name: nome }, Object.entries(mapa).map(([k, n]) => h("option", { value: k, selected: k === atual }, n)));
  const faixa = (nome, min, max, passo, valor, rotulo) => { const saida = h("output", {}, rotulo(valor));
    return h("label", { class: "campo" }, h("span", {}, nome.texto, " ", saida),
      h("input", { type: "range", name: nome.campo, min, max, step: passo, value: valor, oninput: (ev) => { saida.textContent = rotulo(Number(ev.target.value)); } })); };
  return h("div", { class: "cartao", id: "edicao" }, h("h3", {}, "Edição no app ", h("span", { class: "etiqueta cota" }, "sem custo")),
    h("p", { class: "custo" }, "Estas mudanças só montam o vídeo de novo com o que já existe: nenhuma IA é chamada e nada é cobrado."),
    S.estado.visao === false ? h("p", { class: "msg" }, "Profundidade e planos de detalhe usam a camada de visão local (opcional), que não está instalada neste computador: o movimento da foto fica no zoom suave.") : "",
    h("div", { class: "grade2" },
      h("label", { class: "campo" }, "Estilo da legenda", opcoes("legenda", S.estado.legendas || { padrao: "Padrão" }, e.legenda)),
      h("label", { class: "campo" }, "Movimento da foto do produto", opcoes("animacao", S.estado.animacoes || { zoom: "Zoom" }, e.animacao || "zoom"))),
    h("div", { class: "grade2" },
      faixa({ texto: "Volume da voz", campo: "voz" }, 0.5, 1.6, 0.05, e.voz, (x) => Math.round(x * 100) + "%"),
      faixa({ texto: "Som ambiente dos clipes", campo: "ambiente" }, 0, 0.4, 0.02, e.ambiente, (x) => x ? Math.round(x / 0.14 * 100) + "% do padrão" : "desligado")),
    h("label", { class: "campo" }, "Texto na tela do começo (gancho)", h("input", { type: "text", id: "gancho", value: rot.gancho || "", maxlength: 60 })),
    h("div", { class: "cenas", style: "margin-top:12px" }, rot.cenas.map((c, i) => cenaEditavel(v, c, i))),
    h("div", { class: "linha-botoes", style: "margin-top:14px" },
      h("button", { class: "botao principal", onclick: () => salvarTextos(true) }, "Aplicar no vídeo (sem custo)"),
      h("button", { class: "botao", onclick: () => salvarTextos(false) }, "Só salvar")));
}

function anterioresDaMontagem(v) {
  const lista = v.montagens_anteriores || [];
  if (!lista.length) return "";
  return h("details", { class: "cartao" }, h("summary", {}, `Montagens anteriores (${lista.length})`),
    h("p", { class: "custo" }, "Para comparar. Os arquivos continuam guardados; nenhuma foi apagada."),
    h("div", { class: "anteriores" }, lista.map((m) => h("div", {},
      h("video", { src: m.url, controls: true, preload: "none", playsinline: true, poster: m.capa || "" }),
      h("div", { class: "custo" }, `${fmt1(m.dur)} s` + (m.edicao ? ` · legenda ${(S.estado.legendas || {})[m.edicao.legenda] || m.edicao.legenda}` : ""))))));
}

function tipoDaCena(c) {
  if (c.so_foto) return "foto do produto (no lugar do clipe de IA)";
  if (c.clipe && c.clipe.arquivo) return "seu arquivo";
  return c.tipo === "ia" ? "clipe de IA" : "foto do produto em movimento";
}

function cenaEditavel(v, c, i) {
  const usaClipe = c.clipe && !c.so_foto;
  const midia = usaClipe ? h("video", { src: c.clipe.url + "#t=0.5", muted: true, preload: "metadata", playsinline: true, onmouseenter: (e) => e.target.play(), onmouseleave: (e) => e.target.pause() })
    : h("img", { src: (c.imagem && c.imagem.url) || v.quadro_base, alt: "" });
  const dur = segundosDaCena(v, i);
  const ia = c.tipo === "ia" && !(c.clipe && c.clipe.arquivo);
  return h("div", { class: "cena", "data-cena": c.id }, midia,
    h("div", { class: "dados", style: "gap:8px" },
      h("div", { class: "num" }, `Cena ${i + 1}` + (dur ? ` · ${fmt1(dur)} s` : "") + ` · ${tipoDaCena(c)}`),
      h("p", { style: "margin:0" }, "“" + c.narracao + "”"),
      h("label", { class: "campo" }, "Texto na tela", h("input", { type: "text", name: "texto_tela", value: c.texto_tela || "", maxlength: 60 })),
      ia && (c.clipe || c.so_foto) ? h("label", { class: "marcar" }, h("input", { type: "checkbox", name: "so_foto", checked: !!c.so_foto }),
        " Usar a foto do produto nesta cena (sem IA; o clipe continua guardado)") : "",
      c.erro ? h("div", { class: "msg erro" }, traduz(c.erro)) : "",
      revisao(c),
      versoes(v, c),
      ia && !c.so_foto ? h("details", { class: "com-custo" }, h("summary", { class: "custo" }, "Gerar de novo com IA (com custo)"),
        h("label", { class: "campo" }, "Pedido à IA de vídeo (vale só ao gerar de novo)", h("textarea", { name: "movimento", rows: 3 }, c.movimento)),
        h("div", { class: "linha-botoes" },
          h("button", { class: "botao pequeno", onclick: async () => { if (await salvarTextos(false)) gerar("video", [{ etapa: "cena", cena: c.id }]); } }, "Refazer esta cena (mostra o custo antes)"))) : "",
      // trocar por um arquivo seu não custa nada: fica à vista, fora do bloco "com custo"
      h("div", { class: "linha-botoes" }, h("button", { class: "botao pequeno", onclick: () => trocarCena(v, c) }, "Trocar por arquivo (sem custo)"))));
}

const VEREDITO = { provavel_defeito: "erro", incerto: "atencao", variacao_legitima: "ok", sem_defeito: "ok" };

// parecer do clipe atual: conclusão (sem nota única), evidências e correções sugeridas; refazer é decisão da pessoa
function revisao(c) {
  const q = c.qc;
  if (!q || !c.clipe || q.sig !== c.clipe.sig || c.so_foto) return "";
  const partes = [];
  if (c.veredito) partes.push(h("div", { class: "msg " + (VEREDITO[c.veredito.chave] ?? "") }, c.veredito.texto + "."));
  const evid = [];
  if (q.estado === "feita") evid.push(h("li", {}, `Revisão por IA (nota ${q.nota}/10): ` + ([...new Set((q.problemas || []).map((x) => x.descricao))].join("; ") || "nada a apontar")));
  const l = q.local;
  if (l && l.estado === "feita") {
    evid.push(h("li", {}, "Medição local: " + ((l.sinais || []).map((x) => x.descricao + (x.quadros ? ` (quadro ${x.quadros.join(", ")})` : "")).join("; ") || "nada fora do normal")));
    if (l.acordo === "divergem") evid.push(h("li", {}, "A revisão por IA e a medição local não concordam."));
  }
  if (evid.length) partes.push(h("details", {}, h("summary", { class: "custo" }, "Por quê"), h("ul", { class: "custo" }, evid)));
  const rec = c.recomendacoes || [];
  if (rec.length && c.veredito && c.veredito.chave !== "sem_defeito") {
    const marcas = rec.map((r) => h("label", { class: "marcar" }, h("input", { type: "checkbox", value: r.chave, checked: true }), " " + r.texto));
    partes.push(h("div", { class: "correcoes" }, h("div", { class: "custo" }, "Antes de pagar de novo: a foto do produto (acima) ou uma versão anterior não custam nada. Se for refazer, o pedido à IA leva estas correções:"), ...marcas,
      h("div", { class: "linha-botoes" },
        h("button", { class: "botao pequeno", onclick: async (ev) => {
          const escolhidas = [...ev.target.closest(".correcoes").querySelectorAll("input:checked")].map((x) => x.value);
          if (!escolhidas.length) return avisar("Marque pelo menos uma correção.");
          try {
            S.video = await api("/api/v/videos/" + S.video.id, { method: "PATCH", body: { roteiro: { cenas: [{ id: c.id, correcao: escolhidas }] } } });
            gerar("video", [{ etapa: "cena", cena: c.id }]);
          } catch (e) { avisar(e.message); } } }, "Refazer com estas correções (mostra o custo antes)"))));
  }
  return h("div", { style: "display:grid;gap:6px" }, ...partes);
}

// versões já pagas desta cena: comparar e voltar sem gerar de novo
function versoes(v, c) {
  const lista = c.anteriores || [];
  if (!lista.length) return "";
  // medição local igual para todas as versões: quantos quadros ainda casam com a foto (ajuda a comparar, não prova)
  const confere = (x) => x ? h("div", { class: "custo" }, `Confere com a foto em ${x.conferem} de ${x.total} quadros`) : "";
  const cartao = (clipe, rotulo, veredito, botao, conf) => h("div", { class: "versao" + (botao ? "" : " atual") },
    h("video", { src: clipe.url + "#t=0.5", muted: true, preload: "metadata", playsinline: true, onmouseenter: (e) => e.target.play(), onmouseleave: (e) => e.target.pause() }),
    h("div", { class: "custo" }, rotulo), veredito ? h("div", { class: "custo" }, veredito.texto) : "", confere(conf),
    botao || h("span", { class: "etiqueta ok" }, c.so_foto ? "guardada" : "no vídeo"));
  return h("details", {}, h("summary", { class: "custo" }, `Versões desta cena (${lista.length + 1}) · trocar não custa nada`),
    h("div", { class: "versoes" },
      c.clipe ? cartao(c.clipe, "Atual", c.veredito, null, c.conferencia) : "",
      ...lista.map((a, k) => cartao(a.clipe, `Anterior ${k + 1}`, a.veredito, h("button", { class: "botao pequeno", onclick: async () => {
        try { S.video = await api(`/api/v/videos/${v.id}/cenas/${c.id}/restaurar`, { method: "POST", body: { url: a.clipe.url } });
          avisar("Versão trocada, sem custo. Clique em “Aplicar no vídeo (sem custo)” para montar com ela."); telaResultado(); }
        catch (e) { avisar(e.message); } } }, "Usar esta versão"), a.conferencia))));
}

async function salvarTextos(atualizar) {
  const ed = document.getElementById("edicao");
  const campo = (n) => ed && ed.querySelector(`[name="${n}"]`);
  const antes = Object.fromEntries((S.video.roteiro.cenas || []).map((c) => [c.id, c.movimento]));
  const cenas = [...tela.querySelectorAll("[data-cena]")].map((el) => {
    const x = { id: el.dataset.cena, texto_tela: el.querySelector('[name="texto_tela"]').value };
    const mov = el.querySelector('[name="movimento"]'), foto = el.querySelector('[name="so_foto"]');
    if (mov) x.movimento = mov.value;
    if (foto) x.so_foto = foto.checked;
    return x;
  });
  const body = { roteiro: { gancho: document.getElementById("gancho").value, cenas } };
  if (campo("legenda")) body.edicao = { legenda: campo("legenda").value, animacao: campo("animacao").value, voz: Number(campo("voz").value), ambiente: Number(campo("ambiente").value) };
  try {
    S.video = await api("/api/v/videos/" + S.video.id, { method: "PATCH", body });
    const mudou = cenas.filter((c) => c.movimento !== undefined && c.movimento !== antes[c.id]).map((c) => S.video.roteiro.cenas.findIndex((x) => x.id === c.id) + 1);
    if (atualizar) {
      S.video = await api(`/api/v/videos/${S.video.id}/montar`, { method: "POST" });
      if (S.video.sem_mudanca) { avisar("Nada mudou: o vídeo já está com estas escolhas."); telaCriar(); return true; }
      if (mudou.length) avisar(`O pedido à IA mudou na cena ${mudou.join(", ")}: o vídeo usa o clipe atual até você refazer essa cena (com custo).`);
      telaCriar(); acompanhar();
    } else avisar("Salvo.");
    return true;
  } catch (e) { avisar(e.message); return false; }
}

async function trocarCena(v, c) {
  const f = await escolherArquivo("video/*,image/*");
  if (!f) return;
  try {
    avisar("Enviando...");
    const url = await enviarArquivo(f);
    S.video = await api(`/api/v/videos/${v.id}/cenas/${c.id}/arquivo`, { method: "POST", body: { url } });
    await gerar("video");
  } catch (e) { avisar(e.message); }
}

async function apagar(v) {
  if (!confirm("Excluir este vídeo da lista? O arquivo MP4 já baixado não é afetado.")) return;
  try { await api("/api/v/videos/" + v.id, { method: "DELETE" }); S.video = null; ir("/videos"); } catch (e) { avisar(e.message); }
}

function ajustarRecorte(v) {
  const c = v.caixa || { x: 0.1, y: 0.1, w: 0.8, h: 0.5 };
  const img = h("img", { src: v.print, alt: "Print", draggable: "false" });
  const caixa = h("div", { class: "caixa" }, h("div", { class: "alca" }));
  const ed = h("div", { class: "editor" }, img, caixa);
  const pos = () => { Object.assign(caixa.style, { left: c.x * 100 + "%", top: c.y * 100 + "%", width: c.w * 100 + "%", height: c.h * 100 + "%" }); };
  pos();
  let arrasto = null;
  caixa.addEventListener("pointerdown", (e) => {
    e.preventDefault(); caixa.setPointerCapture(e.pointerId);
    arrasto = { modo: e.target.classList.contains("alca") ? "tamanho" : "mover", x: e.clientX, y: e.clientY, c: { ...c } };
  });
  caixa.addEventListener("pointermove", (e) => {
    if (!arrasto) return;
    const r = img.getBoundingClientRect();
    const dx = (e.clientX - arrasto.x) / r.width, dy = (e.clientY - arrasto.y) / r.height;
    if (arrasto.modo === "mover") { c.x = Math.min(1 - c.w, Math.max(0, arrasto.c.x + dx)); c.y = Math.min(1 - c.h, Math.max(0, arrasto.c.y + dy)); }
    else { c.w = Math.min(1 - c.x, Math.max(0.05, arrasto.c.w + dx)); c.h = Math.min(1 - c.y, Math.max(0.05, arrasto.c.h + dy)); }
    pos();
  });
  caixa.addEventListener("pointerup", () => { arrasto = null; });
  const d = janela(h("h2", {}, "Ajustar o recorte do produto"),
    h("p", { class: "custo" }, "Arraste o quadro sobre a foto do produto. Use a bolinha para mudar o tamanho."), ed,
    h("div", { class: "linha-botoes", style: "margin-top:14px" },
      h("button", { class: "botao principal", onclick: async () => {
        try { S.video = await api("/api/v/videos/" + v.id, { method: "PATCH", body: { caixa: c, produto: dadosDoPainel() || undefined } }); d.close(); telaCriar(); }
        catch (e) { avisar(e.message); } } }, "Usar este recorte"),
      h("button", { class: "botao", onclick: () => d.close() }, "Cancelar")));
  return d;
}

// ── Meus vídeos ─────────────────────────────────────────────────────────────────────────
async function telaVideos() {
  const { videos, expira_horas } = await api("/api/v/videos");
  tela.replaceChildren(h("h1", {}, "Meus vídeos"),
    expira_horas ? h("p", { class: "sub" }, `Os vídeos ficam guardados por ${expira_horas} horas neste navegador. Baixe o MP4 para não perder.`) : "",
    videos.length ? h("div", { class: "videos" }, videos.map((x) => h("a", { class: "video-card", href: "/video/" + x.id, "data-link": true, onclick: () => { S.video = null; } },
      h("div", { class: "capa", style: `background-image:url('${x.capa || x.print}')` },
        x.rodando ? h("span", { class: "etiqueta pago" }, "Produzindo") : x.video ? h("span", { class: "etiqueta gratis" }, `${Math.round(x.dur || 0)} s`) :
          x.erro ? h("span", { class: "etiqueta erro" }, "Com erro") : h("span", { class: "etiqueta" }, x.roteiro ? "Roteiro pronto" : "Rascunho")),
      h("strong", {}, x.nome), h("span", { class: "custo" }, new Date(x.atualizado * 1000).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })))))
      : h("div", { class: "cartao vazio" }, h("h2", {}, "Nenhum vídeo ainda"), h("p", {}, "Comece colando o print de um produto."),
        h("a", { class: "botao principal", href: "/criar", "data-link": true }, "Criar vídeo")));
}

// ── Inteligências artificiais ──────────────────────────────────────────────────────────
// Contas que podem ser conectadas por aqui (no app de computador). WaveSpeedAI e Magic Hour só por variável de ambiente.
const PROVEDORES = ["openrouter", "fal", "gemini", "runware"];
const DICAS = { openrouter: "Analisa o produto e escreve roteiro, ganchos e prompts. Tem modelos gratuitos (com limites).",
  fal: "Cenas de vídeo (LongCat, Kling, Veo), imagem da cena e narração (Gemini TTS, ElevenLabs). Pago por uso.",
  gemini: "Narração com a cota gratuita do Google AI Studio (modo Gratuito).",
  runware: "MiniMax H3 Lite a partir da imagem. Cadastro com e-mail comercial ganha US$ 2 de teste." };
const UNIDADE = { s: "segundo", imagem: "imagem", "mil caracteres": "mil caracteres", chamada: "chamada" };

function cartaoModo(m, x, podeMexer) {
  const e = S.estado;
  const linha = (f) => [h("dt", {}, e.finalidades[f]), h("dd", {}, x.modelos[f] ? `${x.modelos[f]} · ${x.provedores[f]}` : f === "quadro" ? "foto do produto" : "falta chave")];
  return h("label", { class: "modo" }, h("input", { type: "radio", name: "modo", value: m, checked: e.config.modo === m, disabled: !podeMexer,
    onchange: async () => { try { S.estado.config = await api("/api/v/config", { method: "POST", body: { modo: m } }); avisar("Qualidade padrão: " + x.nome + "."); } catch (er) { avisar(er.message); } } }),
    h("div", { class: "cartao" }, h("h3", {}, x.nome, x.disponivel ? "" : h("span", { class: "etiqueta erro", style: "margin-left:6px" }, "indisponível")),
      h("p", { class: "custo" }, DESCRICAO_MODO[m] || ""),
      h("dl", {}, ["texto", "quadro", "video", "voz"].map(linha),
        Object.entries(x.custo).map(([d, c]) => [h("dt", {}, `Vídeo de ${d} s`), h("dd", {}, precoModo(m, c),
          h("span", { class: "custo" }, ` (${c.cenas_ia} de ${c.cenas} cenas com IA)`))]))));
}

async function telaIAs() {
  const e = S.estado;
  const podeMexer = !e.web || e.web.admin;
  const hub = podeMexer && !e.web ? await api("/studio/api/hub") : { providers: [] };
  const provs = Object.fromEntries(hub.providers.map((p) => [p.id, p]));
  const modos = h("div", { class: "modos", role: "radiogroup", "aria-label": "Qualidade padrão" }, Object.entries(e.modos).map(([m, x]) => cartaoModo(m, x, podeMexer)));
  const cot = e.cobranca;
  tela.replaceChildren(h("h1", {}, "Inteligências artificiais"),
    h("p", { class: "sub" }, "O app escolhe sozinho os modelos de cada etapa conforme a qualidade, os modelos disponíveis agora e as chaves do servidor."),
    h("section", { class: "secao" }, h("h2", {}, "Qualidade"), modos,
      h("p", { class: "custo", style: "margin-top:8px" }, `Estimativas máximas com US$ 1 = ${brl(cot.cotacao)}; 1 crédito = ${brl(cot.credito_brl)}; margem de ${Math.round(cot.margem * 100)}% sobre o custo das IAs.`)),
    e.catalogo ? blocoCatalogo() : h("div", { class: "cartao" }, h("p", { style: "margin:0" }, "As chaves das IAs ficam no servidor deste site. Nenhuma chave passa pelo seu navegador.")),
    podeMexer && !e.web ? h("section", { class: "secao", id: "conexoes" }, h("h2", {}, "Suas contas"),
      h("div", { class: "cartao" }, PROVEDORES.filter((id) => provs[id]).map((id) => blocoConexao(provs[id])),
        h("p", { class: "custo" }, "WaveSpeedAI e Magic Hour: defina WAVESPEED_API_KEY e MAGIC_HOUR_API_KEY nas variáveis de ambiente."))) : "",
    e.web && e.web.tem_admin ? blocoAdmin() : "");
}

function blocoCatalogo() {
  const e = S.estado;
  const verificar = h("button", { class: "botao pequeno", onclick: async () => {
    verificar.disabled = true; verificar.textContent = "Verificando...";
    try { await api("/api/v/ias/verificar", { method: "POST" }); S.estado = await api("/api/v/estado"); telaIAs(); avisar("Modelos verificados."); }
    catch (er) { avisar(er.message); verificar.disabled = false; verificar.textContent = "Verificar de novo"; } } }, "Verificar de novo");
  return h("div", {},
    h("section", { class: "secao" }, h("h2", {}, "Modelos"),
      h("p", { class: "custo" }, `Disponibilidade, licença e preço conferidos nas APIs públicas dos provedores${e.verificado_em ? " em " + new Date(e.verificado_em * 1000).toLocaleString("pt-BR") : ""}. `, verificar),
      (e.avisos || []).map((a) => h("p", { class: "msg" }, a)),
      ["texto", "quadro", "video", "voz"].map((f) => h("div", { class: "cartao", style: "margin-top:12px" }, h("h3", {}, e.finalidades[f]), e.catalogo[f].map(linhaIA)))),
    h("section", { class: "secao" }, h("h2", {}, "Consumo por projeto"), blocoCustos(e.custos || [])));
}

function linhaIA(o) {
  const preco = o.unidade === "chamada" ? (o.gratis ? "grátis (com limites de uso)" : `até ${usd(o.usd, 4)} por chamada`)
    : o.usd > 0 ? `${usd(o.usd, 3)} por ${UNIDADE[o.unidade] || o.unidade}` : "sem custo em dinheiro (créditos promocionais ou cota)";
  return h("div", { class: "ia" },
    h("div", {}, h("div", { class: "linha-botoes", style: "gap:8px" }, h("strong", {}, o.rotulo), h("span", { class: "custo" }, `${o.criador} · ${o.provedor}`),
      o.ativo ? h("span", { class: "etiqueta gratis" }, "Disponível") : h("span", { class: "etiqueta erro" }, "Indisponível"),
      o.tem_chave ? "" : h("span", { class: "etiqueta" }, "Falta " + o.chave)),
      h("div", { class: "meta" }, h("span", {}, preco), o.duracoes && o.duracoes.length ? h("span", {}, `clipes de ${o.duracoes[0]} a ${o.duracoes[o.duracoes.length - 1]} s`) : "",
        h("span", {}, "Modos: " + o.modos.join(", "))),
      h("div", { class: "meta" }, h("span", { class: "custo" }, "Fonte: " + o.fonte), o.erro ? h("span", { class: "custo" }, traduz(o.erro)) : "")));
}

function blocoCustos(lista) {
  if (!lista.length) return h("p", { class: "custo" }, "Nenhuma chamada registrada ainda.");
  const media = lista.reduce((a, r) => a + r.brl, 0) / lista.length;
  return h("div", { class: "cartao" }, h("p", {}, `Consumo médio de ${lista.length} projetos, inclusive incompletos: ${brl(media)}.`),
    h("p", { class: "custo" }, "Total = valores informados pela API + estimativas onde faltou confirmação. O bônus declarado já está incluído. Só a fatura confirma o desembolso."),
    h("table", {}, h("thead", {}, h("tr", {}, ["Vídeo", "API", "Estimado", "Do total em bônus", "Total", "Créditos", "Chamadas", "Refeitas", "Falhas", "Modelos"].map((t) => h("th", {}, t)))),
      h("tbody", {}, lista.map((r) => h("tr", {}, h("td", {}, h("a", { href: "/video/" + r.video, "data-link": true }, r.video.slice(0, 6))),
        h("td", {}, usd(r.usd_informado, 4)), h("td", {}, usd(r.usd_estimado, 4)), h("td", {}, usd(r.usd_bonus, 4)),
        h("td", {}, brl(r.brl)), h("td", {}, r.creditos), h("td", {}, r.chamadas), h("td", {}, r.regeneracoes), h("td", {}, r.falhas),
        h("td", { class: "custo" }, r.modelos.join(", ")))))));
}

function blocoAdmin() {
  const w = S.estado.web;
  const recarregar = async () => { S.estado = await api("/api/v/estado"); mostrar(); };
  if (w.admin) return h("div", { class: "cartao dados", style: "max-width:640px;margin-top:20px" }, h("h2", {}, "Administração"),
    h("p", { class: "custo" }, "Você administra os modelos, acompanha o consumo e pode adicionar créditos."),
    h("div", { class: "linha-botoes" }, h("button", { class: "botao", onclick: async () => { await api("/api/v/admin", { method: "DELETE" }); recarregar(); } }, "Sair da administração")));
  const token = h("input", { type: "password", autocomplete: "current-password", "aria-label": "Token do administrador", placeholder: "Token do administrador" });
  return h("form", { class: "cartao dados", style: "max-width:640px;margin-top:20px", onsubmit: async (ev) => {
    ev.preventDefault();
    try { await api("/api/v/admin", { method: "POST", body: { token: token.value } }); avisar("Entrou como administrador."); recarregar(); }
    catch (e) { avisar(e.message); } } },
  h("h2", {}, "Administração"), h("p", { class: "custo" }, "Só para quem cuida deste site."),
  h("div", { class: "linha-botoes" }, token, h("button", { class: "botao", type: "submit" }, "Entrar")));
}

function blocoConexao(p) {
  const ok = p.status && p.status.ok;
  const estado = !p.connected ? h("span", { class: "etiqueta" }, "Sem chave")
    : ok === true ? h("span", { class: "etiqueta gratis" }, "Chave validada")
      : ok === false ? h("span", { class: "etiqueta erro" }, "Chave recusada") : h("span", { class: "etiqueta cota" }, "Chave salva, não testada");
  const entrada = h("input", { type: "password", name: "chave-" + p.id, placeholder: p.placeholder || "Cole a chave da API", autocomplete: "off", "aria-label": "Chave da API de " + p.name });
  const recarregar = async () => { S.estado = await api("/api/v/estado"); telaIAs(); };
  const form = h("form", { hidden: p.connected, onsubmit: async (ev) => {
    ev.preventDefault();
    const key = entrada.value.trim();
    if (!key) return entrada.focus();
    const botao = form.querySelector("button"); botao.disabled = true; botao.textContent = "Testando...";
    try {
      await api("/studio/api/hub/key", { method: "POST", body: { provider: p.id, key } });
      avisar(p.name + " conectado e validado."); await recarregar();
    } catch (e) {
      if (e.code === "unchecked" && confirm(`Não foi possível testar a chave agora (${e.message}). Salvar mesmo assim? Ela aparecerá como "não testada".`)) {
        await api("/studio/api/hub/key", { method: "POST", body: { provider: p.id, key, save_unchecked: true } });
        await recarregar();
      } else avisar(e.message);
    } finally { botao.disabled = false; botao.textContent = "Conectar e testar"; }
  } }, entrada, h("button", { class: "botao principal", type: "submit" }, "Conectar e testar"));
  return h("div", { class: "conexao", id: "conta-" + p.id },
    h("div", {}, h("div", { class: "linha-botoes", style: "gap:8px" }, h("h3", { style: "margin:0" }, p.name), estado),
      h("p", { class: "custo", style: "margin:4px 0 0" }, DICAS[p.id] || ""),
      p.status && p.status.message && ok !== true ? h("p", { class: "custo", style: "margin:2px 0 0" }, traduz(p.status.message)) : ""),
    h("div", { class: "linha-botoes" },
      h("a", { class: "botao pequeno", href: p.key_url, target: "_blank", rel: "noopener" }, "Obter a chave"),
      p.connected ? [h("button", { class: "botao pequeno", onclick: () => { form.hidden = !form.hidden; if (!form.hidden) entrada.focus(); } }, "Trocar chave"),
        h("button", { class: "botao pequeno", onclick: async () => { await api("/studio/api/hub/check", { method: "POST", body: { provider: p.id } }).catch((e) => avisar(e.message)); await recarregar(); } }, "Testar de novo"),
        h("button", { class: "botao pequeno perigo", onclick: async () => { if (!confirm("Remover a chave de " + p.name + "?")) return; await api("/studio/api/hub/key/" + p.id, { method: "DELETE" }); await recarregar(); } }, "Remover")] : ""),
    form);
}

// ── Configurações ───────────────────────────────────────────────────────────────────────
function telaConfig() {
  const c = S.estado.config, w = S.estado.web;
  if (w && !w.admin) return tela.replaceChildren(h("h1", {}, "Configurações"),
    h("div", { class: "cartao dados", style: "max-width:640px" }, h("h2", {}, "Como este site funciona"),
      h("ul", { class: "lista" },
        h("li", {}, saldoTexto() + ". Cada etapa mostra quantos créditos usa, no máximo, antes de gerar."),
        h("li", {}, "Se uma geração falhar, os créditos dela não são cobrados."),
        h("li", {}, `Seus vídeos ficam guardados por ${w.ttl_horas} horas neste navegador. Baixe o MP4 antes disso.`),
        h("li", {}, `Até ${w.max_videos} vídeos por vez. Ninguém mais vê os seus vídeos.`))),
    w.tem_admin ? blocoAdmin() : "");
  const modo = h("select", { id: "modo" }, Object.entries(S.estado.modos).map(([m, x]) => h("option", { value: m, selected: m === c.modo }, x.nome)));
  const voz = h("select", { id: "voz" }, h("option", { value: "feminina", selected: c.voz === "feminina" }, "Feminina"), h("option", { value: "masculina", selected: c.voz === "masculina" }, "Masculina"));
  const amb = h("input", { type: "checkbox", id: "amb", checked: c.som_ambiente });
  const par = h("input", { type: "checkbox", id: "par", checked: !!c.paralaxe });
  const qtd = h("input", { type: "number", min: "1", max: "100000", step: "1", value: "100", id: "qtd", "aria-label": "Créditos" });
  tela.replaceChildren(h("h1", {}, "Configurações"),
    h("div", { class: "cartao dados", style: "max-width:640px" },
      h("label", { class: "campo" }, "Qualidade padrão", modo, h("span", { class: "custo" }, "Pode ser trocada em cada vídeo. Antes de cobrar, o app sempre pede confirmação.")),
      h("label", { class: "campo" }, "Voz padrão da narração", voz),
      h("label", { style: "display:flex;gap:10px;align-items:center" }, amb, "Manter o som ambiente das cenas, baixinho, por baixo da narração"),
      h("label", { style: "display:flex;gap:10px;align-items:center" }, par, "Cenas de foto com profundidade (o fundo se move menos que o produto). Sem custo; experimental"),
      h("div", { class: "linha-botoes" }, h("button", { class: "botao principal", onclick: async () => {
        try { S.estado.config = await api("/api/v/config", { method: "POST", body: { modo: modo.value, voz: voz.value, som_ambiente: amb.checked, paralaxe: par.checked } }); avisar("Configurações salvas."); }
        catch (e) { avisar(e.message); } } }, "Salvar"))),
    w ? h("div", { class: "cartao dados", style: "max-width:640px;margin-top:20px" }, h("h2", {}, "Créditos e limites"),
      h("p", {}, saldoTexto() + "."),
      h("form", { class: "linha-botoes", onsubmit: async (ev) => {
        ev.preventDefault();
        try { await api("/api/v/creditos", { method: "POST", body: { creditos: Number(qtd.value) } }); S.estado = await api("/api/v/estado"); telaConfig(); avisar("Créditos adicionados."); }
        catch (e) { avisar(e.message); } } }, qtd, h("button", { class: "botao", type: "submit" }, "Adicionar créditos a este navegador")),
      h("ul", { class: "lista" }, h("li", {}, `Gasto do site com IAs hoje: ${usd(w.gasto_site)} de ${usd(w.limite_dia)}`),
        h("li", {}, `Arquivos guardados por ${w.ttl_horas} horas`))) : "",
    w ? blocoAdmin() : "",
    w ? "" : h("div", { class: "cartao dados", style: "max-width:640px;margin-top:20px" },
      h("h2", {}, "Arquivos"),
      h("p", { class: "custo" }, "Vídeos, prints e cenas ficam nesta pasta do seu computador."),
      h("div", { class: "linha-botoes" }, h("button", { class: "botao", onclick: async () => { try { const r = await api("/api/v/abrir-pasta", { method: "POST" }); avisar("Pasta: " + r.pasta); } catch (e) { avisar(e.message); } } }, "Abrir pasta dos arquivos"))),
    w ? "" : h("div", { class: "cartao dados", style: "max-width:640px;margin-top:20px" },
      h("h2", {}, "Ferramentas avançadas"),
      h("p", { class: "custo" }, "As ferramentas gerais herdadas do Open Higgsfield (imagens, vídeos, áudio, editor de cenas) continuam disponíveis para quem já conhece."),
      h("div", { class: "linha-botoes" }, h("a", { class: "botao", href: "/studio" }, "Abrir ferramentas avançadas"))),
    S.estado.ffmpeg ? "" : h("p", { class: "msg erro", style: "max-width:640px;margin-top:20px" }, "O ffmpeg não foi encontrado. Sem ele o vídeo não pode ser montado."));
}

if (BASE) {                       // dentro do laboratório: links do menu com o prefixo e o caminho de volta
  document.querySelectorAll("a[data-link]").forEach((a) => a.setAttribute("href", rotaDe(a.getAttribute("href"))));
  const menu = document.querySelector(".menu");
  if (menu) menu.prepend(h("a", { href: "/laboratorio" }, "← Laboratório"));
}
mostrar();
