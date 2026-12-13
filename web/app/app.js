/* TikTok Shop Studio — interface simples: Criar vídeo, Meus vídeos, Inteligências artificiais, Configurações. */
"use strict";

const tela = document.getElementById("tela");
const S = { estado: null, video: null, timer: null, enviando: false, estilo: "auto", duracao: 15 };

// ── utilidades ──────────────────────────────────────────────────────────────────────────
function h(tag, attrs, ...filhos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "html") el.innerHTML = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const f of filhos.flat(Infinity)) if (f !== null && f !== undefined && f !== false) el.append(f.nodeType ? f : String(f));
  return el;
}
const usd = (x) => "US$ " + Number(x || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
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
  const r = await fetch(caminho, init);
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
  const r = await fetch("/studio/api/uploads", { method: "POST", body: f });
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
  const p = location.pathname;
  const rota = p.startsWith("/videos") ? "videos" : p.startsWith("/ias") ? "ias" : p.startsWith("/configuracoes") ? "configuracoes" : "criar";
  document.querySelectorAll(".menu a").forEach((a) => {
    if (a.dataset.rota === rota) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  try {
    if (!S.estado || rota === "ias" || rota === "configuracoes") S.estado = await api("/api/v/estado");
    if (rota === "videos") return telaVideos();
    if (rota === "ias") return telaIAs();
    if (rota === "configuracoes") return telaConfig();
    const m = p.match(/^\/video\/([0-9a-f]{32})/);
    if (m && (!S.video || S.video.id !== m[1])) S.video = await api("/api/v/videos/" + m[1]);
    if (!m && p !== "/criar" && p !== "/") S.video = null;
    telaCriar();
  } catch (e) {
    tela.replaceChildren(h("div", { class: "msg erro" }, e.message));
  }
}

// ── Criar vídeo ─────────────────────────────────────────────────────────────────────────
const ORDEM = ["analise", "roteiro", "narracao", "cenas", "montagem"];
const FRASES = { analise: "Entendendo seu produto...", roteiro: "Criando um gancho...", narracao: "Gravando a narração...",
  cenas: "Produzindo as cenas...", montagem: "Finalizando seu vídeo..." };

function telaCriar() {
  const v = S.video;
  if (v && v.job && v.job.rodando && v.job.etapa !== "analise") return telaProgresso();
  if (v && v.render && !(v.job && v.job.rodando)) return telaResultado();
  const esquerda = v ? painelProduto(v) : zonaSolta();
  tela.replaceChildren(
    h("h1", {}, "Criar vídeo"),
    h("p", { class: "sub" }, "Envie o print de um produto do TikTok Shop. O app entende o produto, escreve o roteiro, grava a narração, cria as cenas e monta o vídeo."),
    h("div", { class: "criar" }, esquerda, painelOpcoes(v)),
  );
  if (v && v.job && v.job.rodando) acompanhar();
}

function zonaSolta() {
  const z = h("div", { class: "solta", tabindex: "0", role: "button", "aria-label": "Enviar o print do produto" },
    h("div", { class: "icone", html: '<svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="9" cy="9" r="2"/><path d="m21 15-5-5L5 21"/></svg>' }),
    h("strong", {}, "Cole o print do produto aqui"),
    h("span", {}, "Pressione ", h("kbd", {}, "Ctrl"), " + ", h("kbd", {}, "V"), ", arraste a imagem ou clique para escolher."),
    h("span", { class: "custo" }, "Funciona com prints da página do produto no TikTok Shop (ou de outra loja)."),
  );
  const abrir = async () => { const f = await escolherArquivo("image/*"); if (f) receberPrint(f); };
  z.addEventListener("click", abrir);
  z.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); abrir(); } });
  z.addEventListener("dragover", (e) => { e.preventDefault(); z.classList.add("sobre"); });
  z.addEventListener("dragleave", () => z.classList.remove("sobre"));
  z.addEventListener("drop", (e) => {
    e.preventDefault(); z.classList.remove("sobre");
    const f = [...e.dataTransfer.files].find((x) => x.type.startsWith("image/"));
    if (f) receberPrint(f); else avisar("Solte uma imagem (PNG ou JPG).");
  });
  return z;
}

document.addEventListener("paste", (e) => {
  const rota = location.pathname;
  if (!(rota === "/" || rota === "/criar" || rota.startsWith("/video/"))) return;
  if (e.target.closest && e.target.closest("input, textarea")) return;
  const item = [...(e.clipboardData ? e.clipboardData.items : [])].find((i) => i.type.startsWith("image/"));
  if (!item) return;
  e.preventDefault();
  if (S.video && S.video.job && S.video.job.rodando) return avisar("Espere a produção atual terminar.");
  receberPrint(item.getAsFile());
});

async function receberPrint(arquivo) {
  if (S.enviando) return;
  S.enviando = true;
  tela.querySelector(".solta, .painel-produto")?.replaceWith(h("div", { class: "cartao progresso" }, h("div", { class: "girar" }), h("p", { class: "frase" }, "Enviando o print...")));
  try {
    const url = await enviarArquivo(arquivo);
    S.video = await api("/api/v/videos", { method: "POST", body: { print: url, estilo: S.estilo, duracao: S.duracao } });
    history.pushState({}, "", "/video/" + S.video.id);
    telaCriar();
  } catch (e) {
    avisar(e.message); telaCriar();
  } finally { S.enviando = false; }
}

function painelProduto(v) {
  const p = v.produto;
  const lendo = v.job && v.job.rodando && v.job.etapa === "analise";
  const topo = h("div", { class: "print" }, h("img", { src: v.print, alt: "Print enviado" }),
    h("div", {}, lendo ? [h("div", { class: "girar", style: "width:34px;height:34px;border-width:4px;margin:0 0 10px" }), h("h2", {}, "Entendendo seu produto...")]
      : [h("h2", {}, p.nome || "Confira os dados do produto"),
        h("p", { class: "custo" }, v.analise ? "Lido pela IA. Corrija o que precisar: o vídeo usa só estas informações." : "Preencha os dados do produto."),
        h("button", { class: "botao pequeno", onclick: async () => { const f = await escolherArquivo("image/*"); if (f) { S.video = null; receberPrint(f); } } }, "Trocar print")]));
  const painel = h("div", { class: "cartao painel-produto dados" }, topo);
  if (v.job && v.job.erro && !v.job.rodando) painel.append(h("div", { class: "msg erro" }, traduz(v.job.erro), v.job.precisa_ia || /Conecte/.test(v.job.erro) ? [" ", h("a", { href: "/ias", "data-link": true }, "Conectar uma IA")] : ""));
  if (lendo) return painel;
  const campo = (rotulo, nome, valor, extra = {}) => h("label", { class: "campo" }, rotulo, h("input", { type: "text", name: nome, value: valor || "", ...extra }));
  const lista = (rotulo, nome, itens, dica) => h("label", { class: "campo" }, rotulo, h("textarea", { name: nome, rows: 4, placeholder: dica }, (itens || []).join("\n")));
  painel.append(
    h("div", { class: "grade2" }, campo("Nome do produto", "nome", p.nome), campo("Preço (como aparece)", "preco", p.preco, { placeholder: "Deixe vazio para não falar de preço" })),
    lista("Características (uma por linha)", "caracteristicas", p.caracteristicas, "Ex.: Aço inox, 750 ml"),
    lista("Benefícios (uma por linha)", "beneficios", p.beneficios, "Só o que o anúncio afirma"),
  );
  if (p.observacoes) painel.append(h("div", { class: "msg" }, "Confira: " + p.observacoes));
  if (v.produto_img) painel.append(h("div", {}, h("div", { class: "grupo-titulo" }, "Foto do produto usada nas cenas"),
    h("div", { class: "linha-botoes", style: "align-items:flex-start" }, h("img", { class: "recorte", src: v.produto_img, alt: "Produto recortado", style: "width:160px" }),
      h("button", { class: "botao pequeno", onclick: () => ajustarRecorte(v) }, "Ajustar recorte"))));
  return painel;
}

function dadosDoPainel() {
  const f = (n) => tela.querySelector(`[name="${n}"]`);
  if (!f("nome")) return null;
  const linhas = (n) => f(n).value.split("\n").map((s) => s.trim()).filter(Boolean);
  return { nome: f("nome").value.trim(), preco: f("preco").value.trim(), caracteristicas: linhas("caracteristicas"), beneficios: linhas("beneficios") };
}

function radios(nome, opcoes, atual, aoMudar) {
  return h("div", { class: "escolhas", role: "radiogroup" }, opcoes.map(([valor, rotulo]) =>
    h("label", {}, h("input", { type: "radio", name: nome, value: valor, checked: String(valor) === String(atual), onchange: () => aoMudar(valor) }), h("span", {}, rotulo))));
}

function painelOpcoes(v) {
  const e = S.estado;
  const estilo = v ? v.estilo : S.estilo, duracao = v ? v.duracao : S.duracao;
  const pronto = v && !(v.job && v.job.rodando) && (v.produto.nome || "").trim();
  const custo = h("p", { class: "custo", id: "custo" }, v ? "" : "O custo aparece antes de gerar. Nada é cobrado sem a sua confirmação.");
  const botao = h("button", { class: "botao principal grande", disabled: !pronto, onclick: () => gerar([]) }, "Gerar meu vídeo");
  const modoAtual = (v && v.modo) || e.config.modo;
  const avancado = h("details", { class: "avancado" }, h("summary", {}, "Configurações avançadas"),
    h("div", { class: "opcoes", style: "margin-top:14px" },
      h("div", {}, h("div", { class: "grupo-titulo" }, "Modo"), radios("modo", Object.entries(e.modos), modoAtual, (m) => mudar({ modo: m }))),
      ...["analise", "roteiro", "video", "voz"].map((fin) => {
        const ops = e.ias.finalidades[fin].filter((o) => o.utilizavel);
        const fixo = (v && v.fixos && v.fixos[fin]) || "";
        return h("label", { class: "campo" }, e.finalidades[fin],
          h("select", { onchange: (ev) => mudar({ fixos: { ...((v && v.fixos) || {}), [fin]: ev.target.value } }), disabled: !v },
            h("option", { value: "" }, "Automático"), ops.map((o) => h("option", { value: o.id, selected: o.id === fixo }, `${o.rotulo} · ${o.provedor}`))));
      }),
      h("p", { class: "custo" }, "Voz, orçamento e som ambiente ficam em ", h("a", { href: "/configuracoes", "data-link": true }, "Configurações"), "."),
    ));
  const caixa = h("div", { class: "cartao opcoes" },
    h("div", {}, h("div", { class: "grupo-titulo" }, "Estilo do vídeo"),
      radios("estilo", Object.entries(e.estilos).map(([k, n]) => [k, k === "auto" ? "Automático (recomendado)" : n]), estilo, (x) => v ? mudar({ estilo: x }) : (S.estilo = x))),
    h("div", {}, h("div", { class: "grupo-titulo" }, "Duração"),
      radios("duracao", e.duracoes.map((d) => [d, d + " segundos"]), duracao, (x) => v ? mudar({ duracao: Number(x) }) : (S.duracao = Number(x)))),
    botao, custo, avancado);
  if (v && pronto) estimar(v, custo);
  return caixa;
}

async function mudar(campos) {
  if (!S.video) return;
  try {
    const dados = dadosDoPainel();
    S.video = await api("/api/v/videos/" + S.video.id, { method: "PATCH", body: { ...campos, ...(dados ? { produto: dados } : {}) } });
    estimar(S.video);
  } catch (e) { avisar(e.message); }
}

async function estimar(v, el = document.getElementById("custo")) {
  if (!el) return;
  try {
    const p = await api(`/api/v/videos/${v.id}/plano`, { method: "POST", body: { etapas: [] } });
    const falta = p.escolha.falta.filter((f) => f !== "Análise do produto" || !v.analise);
    if (falta.length) {
      el.replaceChildren("Falta conectar: " + falta.join(", ") + ". ", h("a", { href: "/ias", "data-link": true }, "Conectar"));
      return;
    }
    el.replaceChildren(p.total.usd > 0 ? `Custo estimado: cerca de ${usd(p.total.usd)} (${p.escolha.video})` : "Sem custo com as IAs conectadas.",
      p.escolha.acima ? h("span", { class: "etiqueta erro", style: "margin-left:6px" }, "acima do orçamento") : "");
  } catch (e) { el.textContent = e.message; }
}

async function gerar(etapas) {
  const v = S.video;
  if (!v) return;
  try {
    const dados = dadosDoPainel();
    if (dados) S.video = await api("/api/v/videos/" + v.id, { method: "PATCH", body: { produto: dados } });
    const p = await api(`/api/v/videos/${v.id}/plano`, { method: "POST", body: { etapas } });
    let corpo = { etapas };
    if (p.total.usd > 0) {
      const ok = await confirmarCusto(p);
      if (!ok) return;
      corpo = { etapas, confirmado: true, max_usd: p.total.usd };
    }
    S.video = await api(`/api/v/videos/${v.id}/gerar`, { method: "POST", body: corpo });
    telaCriar();
  } catch (e) {
    if (e.status === 401) janela(h("h2", {}, "Falta conectar uma IA"), h("p", {}, e.message),
      h("div", { class: "linha-botoes" }, h("a", { class: "botao principal", href: "/ias", "data-link": true, onclick: (ev) => ev.target.closest("dialog").close() }, "Conectar IAs"),
        h("button", { class: "botao", onclick: (ev) => ev.target.closest("dialog").close() }, "Fechar")));
    else avisar(e.message);
  }
}

function confirmarCusto(p) {
  return new Promise((ok) => {
    const d = janela(
      h("h2", {}, "Confirme o custo"),
      h("p", {}, "Estas etapas são cobradas pelos provedores, nas suas contas. Valores estimados:"),
      h("table", {}, h("tbody", {}, p.itens.filter((i) => i.usd > 0 || i.tipo !== "local").map((i) =>
        h("tr", {}, h("td", {}, i.rotulo, h("div", { class: "custo" }, `${i.ia}${i.provedor ? " · " + i.provedor : ""}`)), h("td", {}, i.usd > 0 ? "≈ " + usd(i.usd) : "grátis"))),
        h("tr", {}, h("td", {}, h("strong", {}, "Total")), h("td", {}, h("strong", {}, "≈ " + usd(p.total.usd)))))),
      p.escolha.acima ? h("p", { class: "msg" }, `Acima do seu orçamento de ${usd(p.orcamento)} por vídeo.`) : "",
      (p.escolha.avisos || []).map((a) => h("p", { class: "msg" }, a)),
      h("div", { class: "linha-botoes", style: "margin-top:16px" },
        h("button", { class: "botao principal", onclick: () => { d.returnValue = "sim"; d.close(); } }, `Gerar e pagar ≈ ${usd(p.total.usd)}`),
        h("button", { class: "botao", onclick: () => d.close() }, "Voltar")));
    d.addEventListener("close", () => ok(d.returnValue === "sim"));
  });
}

function telaProgresso() {
  const v = S.video, j = v.job || {};
  const atual = ORDEM.indexOf(j.etapa);
  tela.replaceChildren(h("div", { class: "cartao progresso" },
    h("div", { class: "girar" }),
    h("p", { class: "frase", "aria-live": "polite" }, j.mensagem || FRASES[j.etapa] || "Preparando..."),
    h("p", { class: "custo" }, "Pode levar alguns minutos. Você pode continuar usando o computador."),
    h("ol", { class: "passos" }, ORDEM.slice(v.analise ? 1 : 0).map((et) => {
      const i = ORDEM.indexOf(et);
      return h("li", { class: i < atual ? "feito" : i === atual ? "agora" : "" }, FRASES[et].replace("...", ""));
    })),
    h("div", { class: "linha-botoes", style: "justify-content:center;margin-top:24px" },
      h("button", { class: "botao", onclick: async () => { await api(`/api/v/videos/${v.id}/parar`, { method: "POST" }); avisar("Parando depois da etapa atual..."); } }, "Parar"))));
  acompanhar();
}

function acompanhar() {
  clearTimeout(S.timer);
  S.timer = setTimeout(async () => {
    if (!S.video) return;
    try {
      const antes = S.video.job && S.video.job.etapa;
      S.video = await api("/api/v/videos/" + S.video.id);
      const j = S.video.job || {};
      if (j.rodando) {
        if (j.etapa !== antes || j.etapa !== "analise") {
          if (j.etapa === "analise") acompanhar(); else telaProgresso();
        } else acompanhar();
      } else {
        if (j.erro) avisar(traduz(j.erro));
        telaCriar();
      }
    } catch (e) { avisar(e.message); }
  }, 1500);
}

function telaResultado() {
  const v = S.video, r = v.render, rot = v.roteiro;
  const nome = ((v.produto.nome || "video").normalize("NFD").replace(/[^\w\s-]/g, "").trim().replace(/\s+/g, "-").toLowerCase() || "video") + ".mp4";
  const post = [rot.legenda_post, (rot.hashtags || []).join(" ")].filter(Boolean).join("\n\n");
  const erro = v.job && v.job.erro;
  tela.replaceChildren(
    h("h1", {}, v.atual ? "Seu vídeo está pronto" : "Seu vídeo"),
    h("p", { class: "sub" }, `${v.produto.nome} · ${Math.round(r.dur)} s · ${r.w}×${r.h} · estilo ${S.estado.estilos[rot.estilo] || rot.estilo}`),
    erro ? h("div", { class: "msg erro", style: "margin-bottom:16px" }, traduz(erro)) : "",
    !v.atual ? h("div", { class: "msg", style: "margin-bottom:16px" }, "Você mudou algo depois da última montagem. ",
      h("button", { class: "botao pequeno", onclick: () => gerar([]) }, "Atualizar o vídeo")) : "",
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
        h("div", { class: "cartao" }, h("h3", {}, "Ajustar"),
          h("p", { class: "custo" }, "Mude o que quiser e refaça só a parte que mudou. A fala alterada regrava só a narração."),
          h("label", { class: "campo" }, "Texto na tela do começo (gancho)", h("input", { type: "text", id: "gancho", value: rot.gancho || "" })),
          h("div", { class: "cenas", style: "margin-top:12px" }, rot.cenas.map((c, i) => cenaEditavel(v, c, i))),
          h("div", { class: "linha-botoes", style: "margin-top:14px" },
            h("button", { class: "botao", onclick: () => salvarTextos(true) }, "Salvar textos e atualizar"),
            h("button", { class: "botao", onclick: () => gerar([{ etapa: "narracao" }]) }, "Regravar narração"),
            h("button", { class: "botao", onclick: () => confirm("Escrever um roteiro novo refaz a narração e todas as cenas. Continuar?") && gerar([{ etapa: "roteiro" }]) }, "Novo roteiro"),
            h("button", { class: "botao perigo", onclick: () => apagar(v) }, "Excluir vídeo"))))));
}

function cenaEditavel(v, c, i) {
  const midia = c.clipe ? h("video", { src: c.clipe.url + "#t=0.5", muted: true, preload: "metadata", playsinline: true, onmouseenter: (e) => e.target.play(), onmouseleave: (e) => e.target.pause() })
    : h("img", { src: (c.imagem && c.imagem.url) || v.quadro_base, alt: "" });
  return h("div", { class: "cena", "data-cena": c.id }, midia,
    h("div", { class: "dados", style: "gap:8px" },
      h("div", { class: "num" }, `Cena ${i + 1}`),
      h("label", { class: "campo" }, "Fala", h("textarea", { name: "narracao", rows: 2 }, c.narracao)),
      h("label", { class: "campo" }, "Texto na tela", h("input", { type: "text", name: "texto_tela", value: c.texto_tela || "" })),
      h("details", {}, h("summary", { class: "custo" }, "O que acontece na cena (para a IA)"), h("textarea", { name: "movimento", rows: 3 }, c.movimento)),
      c.erro ? h("div", { class: "msg erro" }, traduz(c.erro)) : "",
      h("div", { class: "linha-botoes" },
        h("button", { class: "botao pequeno", onclick: async () => { await salvarTextos(false); gerar([{ etapa: "cena", cena: c.id }]); } }, "Refazer esta cena"),
        h("button", { class: "botao pequeno", onclick: () => trocarCena(v, c) }, "Trocar por arquivo"))));
}

async function salvarTextos(atualizar) {
  const cenas = [...tela.querySelectorAll("[data-cena]")].map((el) => ({ id: el.dataset.cena,
    narracao: el.querySelector('[name="narracao"]').value, texto_tela: el.querySelector('[name="texto_tela"]').value,
    movimento: el.querySelector('[name="movimento"]').value }));
  try {
    S.video = await api("/api/v/videos/" + S.video.id, { method: "PATCH", body: { roteiro: { gancho: document.getElementById("gancho").value, cenas } } });
    if (atualizar) await gerar([]);
  } catch (e) { avisar(e.message); }
}

async function trocarCena(v, c) {
  const f = await escolherArquivo("video/*,image/*");
  if (!f) return;
  try {
    avisar("Enviando...");
    const url = await enviarArquivo(f);
    S.video = await api(`/api/v/videos/${v.id}/cenas/${c.id}/arquivo`, { method: "POST", body: { url } });
    await gerar([]);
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
  const { videos } = await api("/api/v/videos");
  tela.replaceChildren(h("h1", {}, "Meus vídeos"),
    videos.length ? h("div", { class: "videos" }, videos.map((x) => h("a", { class: "video-card", href: "/video/" + x.id, "data-link": true, onclick: () => { S.video = null; } },
      h("div", { class: "capa", style: `background-image:url('${x.capa || x.print}')` },
        x.rodando ? h("span", { class: "etiqueta pago" }, "Produzindo") : x.video ? h("span", { class: "etiqueta gratis" }, `${Math.round(x.dur || 0)} s`) :
          x.erro ? h("span", { class: "etiqueta erro" }, "Com erro") : h("span", { class: "etiqueta" }, "Rascunho")),
      h("strong", {}, x.nome), h("span", { class: "custo" }, new Date(x.atualizado * 1000).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })))))
      : h("div", { class: "cartao vazio" }, h("h2", {}, "Nenhum vídeo ainda"), h("p", {}, "Comece colando o print de um produto."),
        h("a", { class: "botao principal", href: "/criar", "data-link": true }, "Criar vídeo")));
}

// ── Inteligências artificiais ──────────────────────────────────────────────────────────
const PROVEDORES = ["gemini", "fal", "openai", "elevenlabs", "replicate", "openrouter", "groq"];
const DICAS = { gemini: "Recomendado para começar: lê o produto, escreve o roteiro e narra com cota gratuita. Vídeo (Veo) e cenas são pagos.",
  fal: "Vários modelos de vídeo a partir da imagem (Kling, Seedance, Hailuo, Veo). Pago por uso.",
  openai: "Análise, roteiro, voz com controle de tom e vídeo Sora 2. Pago por uso.",
  elevenlabs: "A voz mais natural. Plano gratuito com cota mensal.",
  replicate: "Kling 2.1 a partir da imagem. Pago por uso.",
  openrouter: "Muitos modelos de texto e vídeo numa conta só. Pago por uso.",
  groq: "Roteiros rápidos com plano gratuito (não lê imagens)." };

async function telaIAs() {
  const e = S.estado;
  const hub = await api("/studio/api/hub");
  const provs = Object.fromEntries(hub.providers.map((p) => [p.id, p]));
  const fins = e.ias.finalidades;
  const usadoPara = (pid) => Object.keys(fins).filter((f) => fins[f].some((o) => o.provider_id === pid)).map((f) => e.finalidades[f].toLowerCase());
  const modos = h("div", { class: "modos", role: "radiogroup", "aria-label": "Modo automático" }, Object.entries(e.modos).map(([m, nome]) => {
    const esc = e.escolhas[m];
    return h("label", { class: "modo" }, h("input", { type: "radio", name: "modo", value: m, checked: e.config.modo === m,
      onchange: async () => { S.estado.config = await api("/api/v/config", { method: "POST", body: { modo: m } }); avisar("Modo " + nome + " escolhido."); } }),
      h("div", { class: "cartao" }, h("h3", {}, nome),
        h("p", { class: "custo" }, { economico: "O menor custo, com qualidade aceitável.", equilibrado: "Boa qualidade com custo moderado. Recomendado.", maxima: "Os melhores modelos que você conectou." }[m]),
        h("dl", {}, ["analise", "roteiro", "video", "voz"].map((f) => [h("dt", {}, e.finalidades[f]), h("dd", {}, esc[f] ? esc[f].rotulo : "Falta conectar")]),
          h("dt", {}, "Vídeo de 15 s"), h("dd", {}, esc.video ? "≈ " + usd(esc.custo) : "—"))));
  }));
  const conexoes = h("div", { class: "cartao" }, PROVEDORES.filter((id) => provs[id]).map((id) => blocoConexao(provs[id], usadoPara(id))));
  const secoes = ["analise", "roteiro", "video", "voz"].map((f) => h("section", { class: "secao" }, h("h2", {}, e.finalidades[f]),
    h("div", { class: "cartao" }, fins[f].map((o) => linhaIA(o, f)))));
  tela.replaceChildren(h("h1", {}, "Inteligências artificiais"),
    h("p", { class: "sub" }, "Conecte suas contas. O app escolhe sozinho as IAs de cada etapa conforme o modo, as chaves que funcionam e o seu orçamento."),
    (e.ias.avisos || []).map((a) => h("p", { class: "msg" }, a)),
    h("section", { class: "secao" }, h("h2", {}, "Modo automático"), modos,
      h("p", { class: "custo", style: "margin-top:8px" }, `Orçamento máximo por vídeo: ${usd(e.config.orcamento)} (mude em `, h("a", { href: "/configuracoes", "data-link": true }, "Configurações"), ").")),
    h("section", { class: "secao", id: "conexoes" }, h("h2", {}, "Suas contas"), conexoes),
    secoes);
}

function blocoConexao(p, usos) {
  const ok = p.status && p.status.ok;
  const estado = !p.connected ? h("span", { class: "etiqueta" }, "Sem chave")
    : ok === true ? h("span", { class: "etiqueta gratis" }, "Chave validada")
      : ok === false ? h("span", { class: "etiqueta erro" }, "Chave recusada") : h("span", { class: "etiqueta cota" }, "Chave salva, não testada");
  const entrada = h("input", { type: "password", name: "chave-" + p.id, placeholder: p.placeholder || "Cole a chave da API", autocomplete: "off", "aria-label": "Chave da API de " + p.name });
  const form = h("form", { hidden: p.connected, onsubmit: async (ev) => {
    ev.preventDefault();
    const key = entrada.value.trim();
    if (!key) return entrada.focus();
    const botao = form.querySelector("button"); botao.disabled = true; botao.textContent = "Testando...";
    try {
      await api("/studio/api/hub/key", { method: "POST", body: { provider: p.id, key } });
      avisar(p.name + " conectado e validado."); S.estado = await api("/api/v/estado"); telaIAs();
    } catch (e) {
      if (e.code === "unchecked" && confirm(`Não foi possível testar a chave agora (${e.message}). Salvar mesmo assim? Ela aparecerá como "não testada".`)) {
        await api("/studio/api/hub/key", { method: "POST", body: { provider: p.id, key, save_unchecked: true } });
        S.estado = await api("/api/v/estado"); telaIAs();
      } else avisar(e.message);
    } finally { botao.disabled = false; botao.textContent = "Conectar e testar"; }
  } }, entrada, h("button", { class: "botao principal", type: "submit" }, "Conectar e testar"));
  return h("div", { class: "conexao", id: "conta-" + p.id },
    h("div", {}, h("div", { class: "linha-botoes", style: "gap:8px" }, h("h3", { style: "margin:0" }, p.name), estado),
      h("p", { class: "custo", style: "margin:4px 0 0" }, DICAS[p.id] || "", usos.length ? ` Usado para: ${usos.join(", ")}.` : ""),
      p.status && p.status.message && ok !== true ? h("p", { class: "custo", style: "margin:2px 0 0" }, traduz(p.status.message)) : ""),
    h("div", { class: "linha-botoes" },
      h("a", { class: "botao pequeno", href: p.key_url, target: "_blank", rel: "noopener" }, "Obter a chave"),
      p.connected ? [h("button", { class: "botao pequeno", onclick: () => { form.hidden = !form.hidden; if (!form.hidden) entrada.focus(); } }, "Trocar chave"),
        h("button", { class: "botao pequeno", onclick: async () => { await api("/studio/api/hub/check", { method: "POST", body: { provider: p.id } }).catch((e) => avisar(e.message)); S.estado = await api("/api/v/estado"); telaIAs(); } }, "Testar de novo"),
        h("button", { class: "botao pequeno perigo", onclick: async () => { if (!confirm("Remover a chave de " + p.name + "?")) return; await api("/studio/api/hub/key/" + p.id, { method: "DELETE" }); S.estado = await api("/api/v/estado"); telaIAs(); } }, "Remover")] : ""),
    form);
}

function linhaIA(o, fin) {
  const custo = fin === "video" ? `≈ ${usd(o.custo15)} por vídeo de 15 s` + (o.custo15_quadros > o.custo15 ? ` (${usd(o.custo15_quadros)} com cenas compostas)` : "")
    : o.tipo === "pago" ? `≈ ${usd(o.custo15)} por vídeo` : "sem custo dentro da cota";
  const compat = fin === "analise" ? "Lê o print (imagem)" : fin === "video" ? "Anima a imagem do produto" : fin === "voz" ? "Fala português do Brasil" : "Escreve em português";
  return h("div", { class: "ia" },
    h("div", {}, h("div", { class: "linha-botoes", style: "gap:8px" }, h("strong", {}, o.rotulo), h("span", { class: "custo" }, o.provedor), etiquetaTipo(o.tipo),
      o.chave.tem ? "" : h("span", { class: "etiqueta" }, "Precisa de chave de API")),
      h("div", { class: "meta" }, h("span", {}, "Qualidade ", estrelas(o.qualidade)), h("span", {}, "Velocidade: " + o.velocidade),
        h("span", {}, custo), h("span", { title: o.preco_origem }, "Preço: " + o.preco_origem)),
      h("div", { class: "meta" }, h("span", { class: o.utilizavel ? "" : "custo" }, "Disponibilidade: " + traduz(o.disponibilidade)), h("span", {}, "✓ " + compat))),
    h("div", { class: "linha-botoes" },
      o.chave.tem ? "" : h("button", { class: "botao pequeno", onclick: () => { const b = document.getElementById("conta-" + o.provider_id); b.scrollIntoView({ behavior: "smooth", block: "center" }); const i = b.querySelector("input"); if (i) i.focus({ preventScroll: true }); } }, "Conectar e testar"),
      h("a", { class: "botao pequeno", href: o.obter_chave, target: "_blank", rel: "noopener" }, "Obter a chave")));
}

// ── Configurações ───────────────────────────────────────────────────────────────────────
function telaConfig() {
  const c = S.estado.config;
  const orc = h("input", { type: "number", min: "0", max: "100", step: "0.5", value: c.orcamento, id: "orc" });
  const modo = h("select", { id: "modo" }, Object.entries(S.estado.modos).map(([m, n]) => h("option", { value: m, selected: m === c.modo }, n)));
  const voz = h("select", { id: "voz" }, h("option", { value: "feminina", selected: c.voz === "feminina" }, "Feminina"), h("option", { value: "masculina", selected: c.voz === "masculina" }, "Masculina"));
  const amb = h("input", { type: "checkbox", id: "amb", checked: c.som_ambiente });
  tela.replaceChildren(h("h1", {}, "Configurações"),
    h("div", { class: "cartao dados", style: "max-width:640px" },
      h("label", { class: "campo" }, "Modo automático padrão", modo),
      h("label", { class: "campo" }, "Orçamento máximo por vídeo (US$)", orc, h("span", { class: "custo" }, "O app escolhe modelos que caibam neste valor. Antes de cobrar, ele sempre pede confirmação.")),
      h("label", { class: "campo" }, "Voz da narração", voz),
      h("label", { style: "display:flex;gap:10px;align-items:center" }, amb, "Manter o som ambiente das cenas, baixinho, por baixo da narração"),
      h("div", { class: "linha-botoes" }, h("button", { class: "botao principal", onclick: async () => {
        try { S.estado.config = await api("/api/v/config", { method: "POST", body: { modo: modo.value, orcamento: Number(orc.value), voz: voz.value, som_ambiente: amb.checked } }); avisar("Configurações salvas."); }
        catch (e) { avisar(e.message); } } }, "Salvar"))),
    h("div", { class: "cartao dados", style: "max-width:640px;margin-top:20px" },
      h("h2", {}, "Arquivos"),
      h("p", { class: "custo" }, "Vídeos, prints e cenas ficam nesta pasta do seu computador."),
      h("div", { class: "linha-botoes" }, h("button", { class: "botao", onclick: async () => { try { const r = await api("/api/v/abrir-pasta", { method: "POST" }); avisar("Pasta: " + r.pasta); } catch (e) { avisar(e.message); } } }, "Abrir pasta dos arquivos"))),
    h("div", { class: "cartao dados", style: "max-width:640px;margin-top:20px" },
      h("h2", {}, "Ferramentas avançadas"),
      h("p", { class: "custo" }, "As ferramentas gerais herdadas do Open Higgsfield (imagens, vídeos, áudio, editor de cenas) continuam disponíveis para quem já conhece."),
      h("div", { class: "linha-botoes" }, h("a", { class: "botao", href: "/studio" }, "Abrir ferramentas avançadas"))),
    S.estado.ffmpeg ? "" : h("p", { class: "msg erro", style: "max-width:640px;margin-top:20px" }, "O ffmpeg não foi encontrado. Sem ele o vídeo não pode ser montado."));
}

mostrar();
