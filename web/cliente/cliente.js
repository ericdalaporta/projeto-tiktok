/* TikTok Shop Studio — área do cliente: Criar vídeo, Meus vídeos, Meu plano, Minha conta.
   Só fala com /api/c (nada de provedor, modelo, custo interno ou chave). */
"use strict";

const tela = document.getElementById("tela");
const S = { conta: null, planos: [], estilos: {}, formatos: {}, ambientes: {}, demo: false, aviso: "", vozes: null,
  frase: "", timer: null, audio: null, tocando: null, rascunho: null };

// ── utilidades ──────────────────────────────────────────────────────────────────────────
function h(tag, attrs, ...filhos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const f of filhos.flat(Infinity)) if (f !== null && f !== undefined && f !== false) el.append(f.nodeType ? f : String(f));
  return el;
}
function chave() {
  if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
  const b = new Uint8Array(16); crypto.getRandomValues(b);
  return [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
}
async function api(caminho, opcoes = {}) {
  const init = { method: opcoes.method || "GET", headers: {} };
  if (opcoes.body !== undefined) { init.body = JSON.stringify(opcoes.body); init.headers["Content-Type"] = "application/json"; }
  let r;
  try { r = await fetch(caminho, init); }
  catch (_) { throw Object.assign(new Error("Sem conexão. Confira a internet e tente de novo."), { status: 0 }); }
  let data = {};
  try { data = await r.json(); } catch (_) { /* sem corpo */ }
  if (!r.ok) throw Object.assign(new Error((data.error && data.error.message) || "Algo deu errado. Tente de novo."), { status: r.status });
  return data;
}
function avisar(texto) {
  const a = document.getElementById("aviso");
  a.textContent = texto; a.hidden = false;
  clearTimeout(avisar.t); avisar.t = setTimeout(() => { a.hidden = true; }, 3800);
}
function janela(...conteudo) {
  const d = h("dialog", {}, h("div", { class: "dentro" }, ...conteudo));
  document.body.append(d);
  d.addEventListener("close", () => d.remove());
  d.showModal();
  return d;
}
function confirmar(titulo, texto, botao) {
  return new Promise((ok) => {
    let resposta = false;
    const d = janela(h("h2", {}, titulo), ...[].concat(texto).map((t) => h("p", {}, t)),
      h("div", { class: "linha-botoes", style: "margin-top:16px" },
        h("button", { class: "botao principal", id: "confirmar", onclick: () => { resposta = true; d.close(); } }, botao),
        h("button", { class: "botao", onclick: () => d.close() }, "Voltar")));
    d.addEventListener("close", () => ok(resposta));
  });
}
const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;
const data = (s) => s ? new Date(s * 1000).toLocaleDateString("pt-BR", { day: "2-digit", month: "long" }) : "";
async function copiar(texto) {
  try { await navigator.clipboard.writeText(texto); avisar("Copiado."); }
  catch (_) { avisar("Não foi possível copiar. Selecione o texto e copie."); }
}
async function baixar(url, nome) {
  if (window.pywebview && window.pywebview.api && window.pywebview.api.salvar) {
    const r = await window.pywebview.api.salvar(url, nome);
    if (r && r.ok) avisar("Salvo em " + r.caminho); else if (r && r.erro) avisar(r.erro);
    return;
  }
  const a = h("a", { href: url, download: nome, hidden: true });
  document.body.append(a); a.click(); a.remove();
}
function pararAudio() {
  if (S.audio) { S.audio.pause(); S.audio = null; }
  if (S.tocando) { S.tocando.classList.remove("tocando"); S.tocando.textContent = "▶"; S.tocando = null; }
}

// ── conta ───────────────────────────────────────────────────────────────────────────────
async function carregarConta() {
  const r = await api("/api/c/conta");
  S.conta = r.conta; S.planos = r.planos; S.estilos = r.estilos; S.demo = r.demonstracao; S.aviso = r.aviso_conta;
  S.formatos = r.formatos || {}; S.ambientes = r.ambientes || {};
  mostrarQuem();
}
function mostrarQuem() {
  const c = S.conta, q = document.getElementById("quem");
  q.hidden = false; q.replaceChildren(
    h("span", { class: "avatar", "aria-hidden": "true" }, (c.cliente.nome || "C").slice(0, 1).toUpperCase()),
    h("span", {}, c.cliente.nome, " ", h("small", {}, c.cliente.simulado ? "· conta simulada" : "")));
  const f = document.getElementById("faixa");
  f.hidden = !S.demo;
  f.textContent = "Modo demonstração: os vídeos são simulados neste computador, sem cobrança e sem IA de verdade.";
}
const temPlano = () => !!(S.conta && S.conta.plano);

// ── navegação ───────────────────────────────────────────────────────────────────────────
function ir(caminho, substituir) {
  if (substituir) history.replaceState({}, "", caminho); else history.pushState({}, "", caminho);
  mostrar();
}
document.addEventListener("click", (e) => {
  const a = e.target.closest("a[data-link]");
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
  e.preventDefault();
  ir(a.getAttribute("href"));
});
window.addEventListener("popstate", mostrar);

async function mostrar() {
  clearTimeout(S.timer); pararAudio();
  const p = location.pathname;
  const rota = p.startsWith("/meus-videos") || p.startsWith("/anuncio/") ? "videos" : p.startsWith("/meu-plano") ? "plano" :
    p.startsWith("/minha-conta") ? "conta" : "criar";
  document.querySelectorAll(".menu a").forEach((a) => {
    if (a.dataset.rota === rota && !p.startsWith("/anuncio/")) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  try {
    await carregarConta();
    const m = p.match(/^\/anuncio\/([0-9a-f]{32})/);
    if (m) return telaAnuncio(m[1]);
    if (rota === "videos") return telaVideos();
    if (rota === "plano") return telaPlano();
    if (rota === "conta") return telaConta();
    return telaCriar();
  } catch (e) {
    tela.replaceChildren(h("div", { class: "cartao vazio" }, h("h2", {}, "Não foi possível abrir esta página"), h("p", {}, e.message),
      h("button", { class: "botao", onclick: mostrar }, "Tentar de novo")));
  }
}
function trocar(...conteudo) { tela.replaceChildren(...conteudo); tela.focus({ preventScroll: true }); }

// ── criar vídeo ─────────────────────────────────────────────────────────────────────────
const PASSOS = ["Produto", "Formato", "Confirmar", "Criando", "Pronto"];
function passos(atual) {
  return h("ol", { class: "passos", "aria-label": "Etapas" }, PASSOS.map((n, i) =>
    h("li", { class: i + 1 < atual ? "feito" : i + 1 === atual ? "atual" : "", "aria-current": i + 1 === atual ? "step" : null },
      h("b", {}, i + 1 < atual ? "✓" : String(i + 1)), n)));
}
function novoRascunho() {
  return { passo: 1, foto: null, previa: null, enviando: false, nome: "", preco: "", caracteristicas: "", info: "",
    formato: "auto", narracao: true, legendas: true, ambiente: "auto", audio: "ambiente", embalagem: null,
    embalagemPrevia: null, recorte: null, voz: null, chave: chave() };
}
function telaCriar() {
  if (!S.rascunho) S.rascunho = novoRascunho();
  const R = S.rascunho;
  if (!temPlano()) {
    return trocar(h("h1", {}, "Criar vídeo"), h("p", { class: "sub" }, "Anúncios prontos para o TikTok Shop a partir da foto do seu produto."),
      h("div", { class: "cartao vazio" }, h("h2", {}, "Escolha um plano para começar"),
        h("p", { class: "suave" }, "Com um plano ativo você cria seus vídeos aqui, em poucos passos."),
        h("a", { class: "botao principal grande", href: "/meu-plano", "data-link": true }, "Ver planos")));
  }
  if (R.passo === 2) return passoFormato(R);
  if (R.passo === 3) return passoResumo(R);
  return passoProduto(R);
}

// passo 1: a foto (ou o print da loja) e os detalhes opcionais
function passoProduto(R) {
  const area = h("div", {});
  const desenhar = () => {
    if (!R.previa) {
      const zona = h("div", { class: "envio", role: "button", tabindex: "0", "aria-label": "Enviar a foto do produto",
        onclick: escolher, onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); escolher(); } } },
        h("div", { class: "icone", "aria-hidden": "true" }, "↑"),
        h("h2", { style: "margin:0" }, "Envie a foto do produto"),
        h("p", { class: "suave", style: "margin:0" }, "Ou o print da página do produto no TikTok Shop. Arraste, cole (Ctrl+V) ou clique."),
        h("span", { class: "suave" }, "PNG, JPG ou WEBP"));
      zona.addEventListener("dragover", (e) => { e.preventDefault(); zona.classList.add("arrastando"); });
      zona.addEventListener("dragleave", () => zona.classList.remove("arrastando"));
      zona.addEventListener("drop", (e) => { e.preventDefault(); zona.classList.remove("arrastando"); const f = e.dataTransfer.files[0]; if (f) receber(f); });
      return area.replaceChildren(zona);
    }
    const img = h("img", { src: R.previa, alt: "Foto do produto", draggable: "false" });
    const foto = h("div", { class: "foto" }, img, R.enviando ? h("div", { class: "carregando" }, "Enviando…") : null);
    let editor = null;
    if (R.recortando) editor = recorte(foto, img, R);
    const campo = (rotulo, chaveR, attrs, dica) => h("label", { class: "campo" }, h("span", {}, rotulo, dica ? h("small", {}, " " + dica) : ""),
      h(attrs.tag || "input", { type: attrs.tag ? null : "text", maxlength: attrs.max, placeholder: attrs.ph || "", value: attrs.tag ? null : R[chaveR],
        oninput: (e) => { R[chaveR] = e.target.value; } }, attrs.tag ? R[chaveR] : null));
    area.replaceChildren(h("div", { class: "produto" },
      h("div", {}, foto, h("div", { class: "linha-botoes", style: "margin-top:10px" },
        h("button", { class: "botao pequeno", onclick: escolher }, "Trocar imagem"),
        h("button", { class: "botao pequeno", onclick: () => { R.recortando = !R.recortando; desenhar(); } },
          R.recortando ? "Fechar o recorte" : R.recorte ? "Ajustar o recorte" : "Recortar o produto (opcional)")),
        editor ? h("p", { class: "suave", style: "margin-top:8px" }, "Arraste o quadro sobre o produto. A bolinha muda o tamanho.") : ""),
      h("div", { class: "campos" },
        h("h2", { style: "margin:0" }, "Detalhes do produto ", h("small", { class: "suave" }, "(opcional)")),
        h("p", { class: "suave", style: "margin:-6px 0 0" }, "Ajudam o roteiro a ser fiel. Só falamos o que está na imagem ou o que você escrever aqui."),
        h("div", { class: "duas" }, campo("Nome do produto", "nome", { max: 80, ph: "Ex.: Fone sem fio X1" }),
          campo("Preço", "preco", { max: 30, ph: "Ex.: R$ 49,90" })),
        campo("Características", "caracteristicas", { tag: "textarea", ph: "Uma por linha. Ex.: bateria de 20 horas" }),
        campo("Outras informações", "info", { tag: "textarea", max: 600, ph: "Para quem é, como usar, o que destacar" }))));
  };
  async function escolher() {
    const i = h("input", { type: "file", accept: "image/png,image/jpeg,image/webp", hidden: true });
    i.addEventListener("change", () => { if (i.files[0]) receber(i.files[0]); i.remove(); });
    document.body.append(i); i.click();
  }
  async function receber(arquivo) {
    if (!arquivo.type.startsWith("image/")) return avisar("Envie uma imagem (PNG, JPG ou WEBP).");
    const esta = URL.createObjectURL(arquivo);
    Object.assign(R, { previa: esta, foto: null, enviando: true, recorte: null, recortando: false });
    desenhar(); atualizar();
    try {
      const f = new FormData(); f.append("file", arquivo, arquivo.name || "produto.png");
      const r = await fetch("/api/c/envio", { method: "POST", body: f });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error((d.error && d.error.message) || "Não foi possível enviar a imagem.");
      if (R.previa === esta) R.foto = d.url;
    } catch (e) { avisar(e.message); if (R.previa === esta) R.previa = null; }
    if (R.previa === esta || !R.previa) { R.enviando = false; desenhar(); atualizar(); }
  }
  S.colar = receber;
  const seguir = h("button", { class: "botao principal grande", onclick: () => { R.passo = 2; telaCriar(); } }, "Continuar");
  const atualizar = () => { seguir.disabled = !R.foto || R.enviando; };
  desenhar(); atualizar();
  trocar(h("h1", {}, "Criar vídeo"), h("p", { class: "sub" }, "Do produto ao anúncio pronto, em poucos passos."), passos(1), area,
    h("div", { class: "rodape-passo" }, h("span", { class: "suave" }, `${plural(S.conta.videos_restantes, "vídeo restante", "vídeos restantes")} no seu plano`), seguir));
}
document.addEventListener("paste", (e) => {
  if (!S.rascunho || S.rascunho.passo !== 1 || !/^\/(criar)?$/.test(location.pathname) || !S.colar) return;
  if (e.target.closest && e.target.closest("input, textarea")) return;
  const item = [...(e.clipboardData ? e.clipboardData.items : [])].find((i) => i.type.startsWith("image/"));
  if (item) { e.preventDefault(); S.colar(item.getAsFile()); }
});

// recorte simples: um quadro que se arrasta e muda de tamanho (formato [y0, x0, y1, x1] de 0 a 1000)
function recorte(foto, img, R) {
  const c = R.recorte ? { x: R.recorte[1] / 1000, y: R.recorte[0] / 1000, w: (R.recorte[3] - R.recorte[1]) / 1000, h: (R.recorte[2] - R.recorte[0]) / 1000 }
    : { x: 0.1, y: 0.1, w: 0.8, h: 0.8 };
  const caixa = h("div", { class: "recorte", "aria-label": "Recorte do produto" }, h("div", { class: "alca" }));
  const pos = () => {
    Object.assign(caixa.style, { left: c.x * 100 + "%", top: c.y * 100 + "%", width: c.w * 100 + "%", height: c.h * 100 + "%" });
    R.recorte = [c.y, c.x, c.y + c.h, c.x + c.w].map((n) => Math.round(n * 1000));
  };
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
    else { c.w = Math.min(1 - c.x, Math.max(0.1, arrasto.c.w + dx)); c.h = Math.min(1 - c.y, Math.max(0.1, arrasto.c.h + dy)); }
    pos();
  });
  caixa.addEventListener("pointerup", () => { arrasto = null; });
  foto.append(caixa);
  return caixa;
}

// passo 2: o formato do vídeo e as escolhas independentes (narração com a biblioteca de vozes, legendas, mais opções)
async function enviarImagem(arquivo) {
  const f = new FormData(); f.append("file", arquivo, arquivo.name || "imagem.png");
  const r = await fetch("/api/c/envio", { method: "POST", body: f });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error((d.error && d.error.message) || "Não foi possível enviar a imagem.");
  return d.url;
}
function alternar(rotulo, ligado, aoMudar, dica) {
  const id = "alt-" + Math.random().toString(36).slice(2, 8);
  return h("label", { class: "alternar", for: id },
    h("input", { type: "checkbox", id, role: "switch", checked: ligado, onchange: (e) => aoMudar(e.target.checked) }),
    h("span", { class: "trilho", "aria-hidden": "true" }), h("span", {}, h("strong", {}, rotulo), dica ? h("small", {}, dica) : ""));
}
async function passoFormato(R) {
  trocar(h("h1", {}, "Escolha o formato"), passos(2), h("p", { class: "suave" }, "Carregando…"));
  try { if (!S.vozes) { const r = await api("/api/c/vozes"); S.vozes = r.vozes; S.frase = r.frase; } }
  catch (e) { return trocar(h("h1", {}, "Escolha o formato"), passos(2), h("div", { class: "msg erro" }, e.message)); }
  if (R.narracao && !R.voz && S.vozes.length) R.voz = S.vozes[0].id;      // a primeira voz já vem escolhida
  const seguir = h("button", { class: "botao principal grande", onclick: () => { pararAudio(); R.passo = 3; telaCriar(); } }, "Continuar");
  const atualizar = () => { seguir.disabled = R.narracao && !R.voz; };
  const formatos = h("div", { class: "estilos formatos", role: "radiogroup", "aria-label": "Formato do vídeo" },
    Object.entries(S.formatos).map(([id, f]) => h("label", { class: "escolha", "data-formato": id },
      h("input", { type: "radio", name: "formato", value: id, checked: R.formato === id, onchange: () => { R.formato = id; desenharMais(); } }),
      h("strong", {}, f.nome), h("small", {}, f.descricao))));
  const lista = h("div", { class: "vozes", role: "radiogroup", "aria-label": "Vozes" });
  const desenharVozes = () => lista.replaceChildren(...(S.vozes.length ? S.vozes.map((v) => {
    const tocar = h("button", { class: "tocar", type: "button", "aria-label": `Ouvir a voz ${v.nome}`, onclick: (e) => { e.stopPropagation(); ouvir(v, tocar); } }, "▶");
    const escolher = () => { R.voz = v.id; atualizar(); desenharVozes(); };
    return h("div", { class: "voz" + (R.voz === v.id ? " escolhida" : ""), role: "radio", tabindex: "0", "aria-checked": R.voz === v.id ? "true" : "false",
      "data-voz": v.id, onclick: escolher, onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); escolher(); } } },
      tocar, h("strong", {}, v.nome, v.previa_teste ? h("span", { class: "etiqueta demo", style: "margin-left:6px" }, "prévia ilustrativa") : ""),
      h("small", {}, v.descricao));
  }) : [h("p", { class: "suave" }, "As vozes estão sendo preparadas. Você pode criar sem narração.")]));
  const blocoVoz = h("div", { class: "bloco-voz" });
  const desenharVoz = () => {
    blocoVoz.replaceChildren(...(R.narracao ? [h("p", { class: "suave", style: "margin:6px 0" }, "Toque em ▶ para ouvir. Todas dizem a mesma frase: ",
      h("span", { class: "frase" }, `“${S.frase}”`)), lista] : [h("p", { class: "suave", style: "margin:6px 0" },
      "Sem voz: as cenas têm duração fixa e a mensagem aparece escrita na tela (se as legendas estiverem ligadas).")]));
    desenharVozes(); atualizar();
  };
  const embalagem = h("div", { class: "embalagem" });
  const desenharEmbalagem = () => embalagem.replaceChildren(
    R.embalagemPrevia ? h("img", { src: R.embalagemPrevia, alt: "Foto da embalagem" }) : "",
    h("div", {}, h("strong", {}, "Foto da embalagem ", h("small", { class: "suave" }, "(opcional, para POV Unboxing)")),
      h("p", { class: "suave", style: "margin:2px 0 8px" }, "Com ela, o unboxing abre a sua embalagem de verdade. Sem ela, usamos uma caixa simples e lisa, sem marca."),
      h("div", { class: "linha-botoes" }, h("button", { class: "botao pequeno", type: "button", onclick: escolherEmbalagem }, R.embalagem ? "Trocar foto" : "Enviar foto"),
        R.embalagem ? h("button", { class: "botao pequeno", type: "button", onclick: () => { R.embalagem = null; R.embalagemPrevia = null; desenharEmbalagem(); } }, "Remover") : "")));
  function escolherEmbalagem() {
    const i = h("input", { type: "file", accept: "image/png,image/jpeg,image/webp", hidden: true });
    i.addEventListener("change", async () => {
      const f = i.files[0]; i.remove();
      if (!f) return;
      if (!f.type.startsWith("image/")) return avisar("Envie uma imagem (PNG, JPG ou WEBP).");
      try { R.embalagem = await enviarImagem(f); R.embalagemPrevia = URL.createObjectURL(f); desenharEmbalagem(); }
      catch (e) { avisar(e.message); }
    });
    document.body.append(i); i.click();
  }
  const selecao = (rotulo, opcoes, valor, aoMudar) => h("label", { class: "campo" }, rotulo,
    h("select", { onchange: (e) => aoMudar(e.target.value) }, opcoes.map(([id, n]) => h("option", { value: id, selected: id === valor }, n))));
  const mais = h("details", { class: "editar mais" });
  const desenharMais = () => {
    mais.replaceChildren(h("summary", {}, "Mais opções"), h("div", { class: "dentro" },
      selecao("Ambiente", Object.entries(S.ambientes), R.ambiente, (x) => { R.ambiente = x; }),
      h("p", { class: "suave", style: "margin:-6px 0 4px" }, "Se o ambiente não combinar com o produto, usamos o mais adequado e avisamos."),
      selecao("Som de fundo", [["ambiente", "Som do próprio vídeo, quando houver"], ["mudo", "Sem som de fundo"]], R.audio, (x) => { R.audio = x; }),
      embalagem));
    desenharEmbalagem();
    if (R.formato === "pov_unboxing") mais.open = true;
  };
  desenharVoz(); desenharMais();
  trocar(h("h1", {}, "Escolha o formato"), h("p", { class: "sub" }, "Como o seu produto aparece no vídeo."), passos(2), formatos,
    h("div", { class: "cartao opcoes" },
      alternar("Narração", R.narracao, (x) => { R.narracao = x; if (x && !R.voz && S.vozes.length) R.voz = S.vozes[0].id; pararAudio(); desenharVoz(); }, "Uma voz em português fala sobre o produto"),
      blocoVoz,
      alternar("Legendas no vídeo", R.legendas, (x) => { R.legendas = x; }, "O texto aparece escrito na tela")),
    mais,
    h("div", { class: "rodape-passo" }, h("button", { class: "botao", onclick: () => { pararAudio(); R.passo = 1; telaCriar(); } }, "Voltar"), seguir));
}
function ouvir(v, botao) {
  const mesmo = S.tocando === botao;
  pararAudio();
  if (mesmo) return;
  const a = new Audio(v.previa);
  S.audio = a; S.tocando = botao; botao.classList.add("tocando"); botao.textContent = "❚❚";
  a.addEventListener("ended", pararAudio);
  a.play().catch(() => { pararAudio(); avisar("Não foi possível tocar a prévia agora."); });
}

// passo 3: o resumo e a única confirmação
async function passoResumo(R) {
  trocar(h("h1", {}, "Confirme seu vídeo"), passos(3), h("p", { class: "suave" }, "Preparando o resumo…"));
  let r;
  const escolhas = { foto: R.foto, voz: R.narracao ? R.voz : "", formato: R.formato, narracao: R.narracao, legendas: R.legendas,
    ambiente: R.ambiente, audio: R.audio, embalagem: R.embalagem || "" };
  try { r = await api("/api/c/anuncios/resumo", { method: "POST", body: escolhas }); }
  catch (e) { r = { erro: e.message }; }
  const voltar = h("button", { class: "botao", onclick: () => { R.passo = 2; telaCriar(); } }, "Voltar");
  if (r.erro) return trocar(h("h1", {}, "Confirme seu vídeo"), passos(3), h("div", { class: "msg erro" }, r.erro), voltar);
  const criar = h("button", { class: "botao principal grande", id: "criar", disabled: !r.pode_criar, onclick: async () => {
    const ok = await confirmar("Criar este vídeo?", [`Ele usa 1 dos seus ${plural(r.videos_restantes, "vídeo restante", "vídeos restantes")} do mês.`,
      "Se algo der errado, o vídeo não é descontado e fica guardado para tentar de novo."], "Sim, criar meu vídeo");
    if (!ok) return;
    criar.disabled = true;
    try {
      const a = await api("/api/c/anuncios", { method: "POST", body: { ...escolhas, chave: R.chave, confirmado: true,
        nome: R.nome, preco: R.preco, caracteristicas: R.caracteristicas, info: R.info, recorte: R.recorte || undefined } });
      S.rascunho = null;
      ir("/anuncio/" + a.id);
    } catch (e) { criar.disabled = false; avisar(e.message); }
  } }, "Criar meu vídeo");
  const item = (dt, dd) => h("div", {}, h("dt", {}, dt), h("dd", {}, dd));
  trocar(h("h1", {}, "Confirme seu vídeo"), passos(3),
    h("div", { class: "cartao resumo" }, h("img", { src: R.previa, alt: "Seu produto" }),
      h("div", {}, h("dl", { class: "itens" },
        item("Formato", r.formato), item("Duração", `${r.duracao_s} segundos`),
        item("Narração", r.narracao ? r.voz : "Sem narração"), item("Legendas", r.legendas ? "No vídeo" : "Sem legendas"),
        item("Ambiente", r.ambiente), r.sem_som ? item("Som de fundo", "Sem som") : "",
        item("Qualidade", `${r.qualidade} · plano ${r.plano}`),
        item("Vídeos restantes", `${r.videos_restantes} → ${Math.max(0, r.videos_restantes - 1)}`)),
        h("p", { class: "suave", style: "margin-top:14px" }, `Pelo menos ${r.min_generativo_s} segundos de cenas criadas por IA, em formato vertical para o TikTok.`),
        (r.avisos || []).length ? h("ul", { class: "avisos" }, r.avisos.map((x) => h("li", {}, x))) : "",
        r.demonstracao ? h("p", { class: "msg atencao" }, "Modo demonstração: este vídeo será simulado neste computador.") : "",
        !r.pode_criar ? h("p", { class: "msg erro" }, r.videos_restantes > 0 ? (r.motivo || "Não é possível criar agora.") : "Os vídeos do seu plano neste mês acabaram.") : "")),
    h("div", { class: "rodape-passo" }, voltar, criar));
}

// passos 4 e 5: acompanhando e pronto
async function telaAnuncio(vid) {
  let a;
  try { a = await api("/api/c/anuncios/" + vid); }
  catch (e) { return trocar(h("div", { class: "cartao vazio" }, h("h2", {}, "Vídeo não encontrado"), h("a", { class: "botao", href: "/meus-videos", "data-link": true }, "Meus vídeos"))); }
  if (a.conta) { S.conta = a.conta; mostrarQuem(); }
  if (a.estado === "produzindo") return telaProduzindo(a);
  if (a.estado === "pronto") return telaPronto(a);
  return telaFalhou(a);
}
function telaProduzindo(a) {
  const atual = a.etapas.find((e) => e.estado === "atual");
  trocar(h("h1", {}, "Criando seu vídeo"), passos(4),
    h("div", { class: "cartao" }, h("h2", { "aria-live": "polite" }, atual ? atual.texto : "Preparando…"),
      h("p", { class: "suave" }, "Pode sair desta página: o vídeo continua sendo criado e aparece em “Meus vídeos”."),
      h("ol", { class: "progresso" }, a.etapas.map((e) => h("li", { class: e.estado },
        h("span", { class: "marca-etapa", "aria-hidden": "true" }, e.estado === "feito" ? "✓" : ""), e.texto,
        e.estado === "atual" ? h("span", { class: "sr-only", style: "position:absolute;left:-9999px" }, " (em andamento)") : "")))));
  S.timer = setTimeout(() => { if (location.pathname === "/anuncio/" + a.id) telaAnuncio(a.id); }, 2500);
}
function telaFalhou(a) {
  trocar(h("h1", {}, a.nome), passos(4),
    h("div", { class: "cartao" }, h("h2", {}, a.estado === "falhou" ? "O vídeo não terminou" : "Este vídeo ainda não foi criado"),
      a.erro ? h("p", { class: "msg atencao" }, a.erro) : "",
      h("p", { class: "suave" }, "Nada foi descontado do seu plano por este vídeo."),
      h("div", { class: "linha-botoes" }, h("button", { class: "botao principal", onclick: () => tentar(a) }, "Tentar de novo"),
        h("a", { class: "botao", href: "/", "data-link": true }, "Criar outro vídeo"),
        h("button", { class: "botao perigo", onclick: () => apagar(a) }, "Excluir"))));
}
async function tentar(a, texto) {
  const ok = await confirmar(texto || "Tentar de novo?", ["Usa 1 vídeo do seu plano, só descontado se der certo.",
    "O que já ficou pronto é aproveitado."], "Sim, criar de novo");
  if (!ok) return;
  try { await api(`/api/c/anuncios/${a.id}/tentar`, { method: "POST", body: { chave: chave(), confirmado: true } }); telaAnuncio(a.id); }
  catch (e) { avisar(e.message); }
}
async function apagar(a) {
  if (!(await confirmar("Excluir este vídeo?", "Ele sai da sua lista. O arquivo que você já baixou não é afetado.", "Excluir"))) return;
  try { await api("/api/c/anuncios/" + a.id, { method: "DELETE" }); ir("/meus-videos"); } catch (e) { avisar(e.message); }
}
function telaPronto(a) {
  const tags = a.hashtags.join(" ");
  const legenda = h("textarea", { "aria-label": "Legenda do post", rows: 5 }, a.legenda);
  const hashtags = h("input", { type: "text", "aria-label": "Hashtags", value: tags });
  const estiloLeg = h("select", { "aria-label": "Estilo das legendas" }, Object.entries(a.estilos_legenda).map(([id, n]) =>
    h("option", { value: id, selected: id === a.estilo_legenda }, n.replace(/\s*\(aprovada\)/i, ""))));
  const falas = a.falas.map((f, i) => h("textarea", { "aria-label": `Fala da cena ${i + 1}`, rows: 2, maxlength: 400 }, f));
  const salvar = async () => {
    try {
      const corpo = { legenda: legenda.value, hashtags: hashtags.value };
      if (a.legendas) corpo.estilo_legenda = estiloLeg.value;
      if (a.narracao && falas.some((f, i) => f.value !== a.falas[i])) corpo.falas = falas.map((f) => f.value);   // só se mudou
      const novo = await api("/api/c/anuncios/" + a.id, { method: "PATCH", body: corpo });
      avisar("Alterações salvas.");
      if (novo.estado === "produzindo") return telaAnuncio(a.id);
      if (novo.falas_mudaram) return telaAnuncio(a.id);
    } catch (e) { avisar(e.message); }
  };
  trocar(h("div", { class: "linha-botoes entre" }, h("h1", { style: "margin:0" }, "Seu anúncio está pronto"),
      a.demonstracao ? h("span", { class: "etiqueta demo" }, "Vídeo de demonstração (simulado)") : ""), passos(6),
    h("div", { class: "pronto" },
      h("div", {}, h("video", { src: a.video, poster: a.capa || null, controls: true, playsinline: true, preload: "metadata" }),
        h("div", { class: "linha-botoes", style: "margin-top:12px" },
          h("button", { class: "botao principal grande", id: "baixar", onclick: () => baixar(a.video, a.arquivo) }, "Baixar vídeo"))),
      h("div", { class: "campos" },
        h("p", { class: "msg ok", style: "margin:0" }, `Você ainda tem ${plural(S.conta.videos_restantes, "vídeo", "vídeos")} este mês.`),
        h("div", { class: "copiar" }, h("div", { class: "linha-botoes entre" }, h("strong", {}, "Legenda do post"),
          h("button", { class: "botao pequeno", onclick: () => copiar(legenda.value) }, "Copiar")), legenda),
        h("div", { class: "copiar" }, h("div", { class: "linha-botoes entre" }, h("strong", {}, "Hashtags"),
          h("button", { class: "botao pequeno", onclick: () => copiar(hashtags.value) }, "Copiar")),
          h("div", { class: "tags" }, a.hashtags.map((t) => h("span", {}, t)))),
        h("div", { class: "tags componentes" }, [a.formato, a.narracao ? `Narração: ${a.voz.nome}` : "Sem narração",
          a.legendas ? "Com legendas" : "Sem legendas", a.sem_som ? "Sem som de fundo" : ""].filter(Boolean).map((t) => h("span", {}, t))),
        (a.avisos || []).length ? h("ul", { class: "avisos" }, a.avisos.map((x) => h("li", {}, x))) : "",
        h("p", { class: "msg atencao", style: "margin:0" }, a.aviso_ia),
        painelPublicar(a, legenda, hashtags),
        a.falas_mudaram ? h("div", { class: "msg" }, "Você mudou as falas. Para gravar a narração nova, crie o vídeo de novo.",
          h("div", { style: "margin-top:8px" }, h("button", { class: "botao pequeno principal", onclick: () => tentar(a, "Gravar as falas novas?") }, "Criar com as falas novas"))) : "",
        h("details", { class: "editar" }, h("summary", {}, "Editar detalhes"),
          h("div", { class: "dentro" },
            h("label", { class: "campo" }, "Hashtags", hashtags),
            a.legendas ? h("label", { class: "campo" }, h("span", {}, "Estilo das legendas no vídeo ", h("small", {}, "(refeito na hora, sem usar vídeos do plano)")), estiloLeg) : "",
            a.narracao ? h("div", { class: "campo" }, h("span", {}, "Falas da narração ", h("small", {}, "(gravar de novo usa 1 vídeo do plano)")), ...falas) : "",
            h("div", { class: "linha-botoes" }, h("button", { class: "botao principal", onclick: salvar }, "Salvar alterações")))),
        h("div", { class: "linha-botoes" }, h("a", { class: "botao", href: "/", "data-link": true, onclick: () => { S.rascunho = null; } }, "Criar outro vídeo"),
          h("button", { class: "botao perigo pequeno", onclick: () => apagar(a) }, "Excluir")))));
}

// ── publicar no TikTok (SIMULAÇÃO: nada sai deste computador) ─────────────────────────────
const ESTADO_PUB = { agendada: "", enviando: "vivo", processando: "vivo", publicada: "ok", falhou: "erro", cancelada: "",
  incerta: "erro", reautorizar: "erro", consentimento: "erro" };
function fuso() { try { return Intl.DateTimeFormat().resolvedOptions().timeZone; } catch (e) { return "horário local"; } }
function quando(iso) { return iso ? new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : ""; }
function painelPublicar(a, legendaPost, hashtagsPost) {
  const caixa = h("section", { class: "cartao publicar", "aria-labelledby": "titulo-publicar" },
    h("h2", { id: "titulo-publicar", style: "margin:0" }, "Publicar no TikTok"), h("p", { class: "suave" }, "Carregando…"));
  let tiktok, pubs, produtos;
  const listaNo = h("div", {});
  async function carregar(soLista) {
    try {
      if (soLista) pubs = await api(`/api/c/anuncios/${a.id}/publicacoes`);
      else [tiktok, pubs, produtos] = await Promise.all([api("/api/c/tiktok"), api(`/api/c/anuncios/${a.id}/publicacoes`), api("/api/c/tiktok/produtos")]);
    } catch (e) { return caixa.replaceChildren(h("h2", {}, "Publicar no TikTok"), h("p", { class: "msg erro" }, e.message)); }
    if (soLista) listaNo.replaceChildren(lista()); else desenhar();   // a atualização automática não apaga o formulário
    clearTimeout(S.timerPub);
    if (pubs.publicacoes.some((p) => ["agendada", "enviando", "processando"].includes(p.estado))) {
      S.timerPub = setTimeout(() => { if (location.pathname === "/anuncio/" + a.id) carregar(true); }, 4000);
    }
  }
  function lista() {
    if (!pubs.publicacoes.length) return "";
    return h("div", { class: "pubs" }, h("h3", {}, "Publicações deste vídeo"), pubs.publicacoes.map((p) => h("div", { class: "pub" },
      h("div", { class: "linha-botoes entre" }, h("span", { class: "etiqueta " + (ESTADO_PUB[p.estado] || "") }, p.estado_nome),
        h("span", { class: "suave" }, p.estado === "publicada" ? `Publicada em ${quando(p.publicado_em)}` : `Para ${quando(p.agendado)}`)),
      h("small", { class: "suave" }, `${p.privacidade_nome}${p.produto ? " · produto: " + p.produto.nome : ""}${p.comercial.ativo ? " · conteúdo comercial" : ""} · rótulo de IA`),
      p.erro ? h("p", { class: "msg atencao", style: "margin:6px 0 0" }, p.erro) : "",
      p.cancelavel ? h("button", { class: "botao pequeno", onclick: async () => {
        if (!(await confirmar("Cancelar esta publicação?", "Ela não será enviada ao TikTok.", "Cancelar publicação"))) return;
        try { await api(`/api/c/publicacoes/${p.id}/cancelar`, { method: "POST", body: {} }); carregar(); } catch (e) { avisar(e.message); }
      } }, "Cancelar") : "")));
  }
  async function conectar() {
    const apelido = h("input", { type: "text", maxlength: 40, value: "Minha loja", "aria-label": "Nome da conta" });
    const privada = h("input", { type: "checkbox" });
    const simular = h("select", { "aria-label": "Situação simulada" }, [["", "Tudo certo"], ["falha_temporaria", "Falha temporária (tenta de novo)"],
      ["falha_definitiva", "Publicação recusada"], ["token_vencido", "Autorização vencida"]].map(([v, n]) => h("option", { value: v }, n)));
    const ok = await confirmar("Conectar conta de demonstração", [
      "A conexão de verdade será pelo login oficial do TikTok. Nunca pedimos sua senha.",
      h("label", { class: "campo" }, "Nome da conta", apelido),
      h("label", { class: "linha-check" }, privada, " Conta privada"),
      h("label", { class: "campo" }, "Simular a situação", simular)], "Conectar (simulação)");
    if (!ok) return;
    try { await api("/api/c/tiktok/contas", { method: "POST", body: { apelido: apelido.value, privada: privada.checked, simular: simular.value } }); carregar(); }
    catch (e) { avisar(e.message); }
  }
  function desenhar() {
    const topo = [h("div", { class: "linha-botoes entre" }, h("h2", { id: "titulo-publicar", style: "margin:0" }, "Publicar no TikTok"),
      h("span", { class: "etiqueta demo" }, "Simulação")), h("p", { class: "suave", style: "margin:4px 0 10px" }, tiktok.aviso)];
    if (!tiktok.contas.length) {
      listaNo.replaceChildren(lista());
      return caixa.replaceChildren(...topo, h("button", { class: "botao principal", onclick: conectar }, "Conectar conta do TikTok"), listaNo);
    }
    listaNo.replaceChildren(lista());
    caixa.replaceChildren(...topo, formulario(), listaNo);
  }
  function formulario() {
    const F = { conta: tiktok.contas[0].id, info: null, quando: "agora" };
    const corpo = h("div", { class: "form-pub" });
    const contaSel = h("select", { "aria-label": "Conta do TikTok", onchange: () => { F.conta = contaSel.value; lerCriador(); } },
      tiktok.contas.map((c) => h("option", { value: c.id }, `${c.apelido} (@${c.usuario})${c.precisa_reconectar ? " — reconectar" : ""}`)));
    async function lerCriador() {
      corpo.replaceChildren(h("p", { class: "suave" }, "Lendo a conta…"));
      try { F.info = await api(`/api/c/tiktok/contas/${F.conta}/criador`); } catch (e) { return corpo.replaceChildren(h("p", { class: "msg erro" }, e.message)); }
      montar();
    }
    function montar() {
      const i = F.info;
      const leg = h("textarea", { rows: 4, maxlength: 2200, "aria-label": "Legenda da publicação" }, legendaPost.value);
      const tags = h("input", { type: "text", "aria-label": "Hashtags da publicação", value: hashtagsPost.value });
      const privacidade = h("select", { "aria-label": "Quem pode ver", required: true },
        h("option", { value: "", selected: true, disabled: true }, "Escolha…"), i.privacidades.map((p) => h("option", { value: p.id }, p.nome)));
      const caixaInter = (rotulo, desligado) => { const c = h("input", { type: "checkbox", disabled: desligado }); return [c, h("label", { class: "linha-check" + (desligado ? " desligado" : "") }, c, " " + rotulo, desligado ? h("small", { class: "suave" }, " (desligado na conta)") : "")]; };
      const [coment, lComent] = caixaInter("Comentários", i.comment_disabled);
      const [dueto, lDueto] = caixaInter("Dueto", i.duet_disabled);
      const [stitch, lStitch] = caixaInter("Costura (Stitch)", i.stitch_disabled);
      const comercial = h("input", { type: "checkbox", role: "switch" });
      const suaMarca = h("input", { type: "checkbox" });
      const deMarca = h("input", { type: "checkbox" });
      const rotuloCom = h("p", { class: "suave", style: "margin:4px 0 0" });
      const opcoesCom = h("div", { class: "sub-opcoes", hidden: true },
        h("label", { class: "linha-check" }, suaMarca, " Sua marca ", h("small", { class: "suave" }, "(promove o seu próprio negócio)")),
        h("label", { class: "linha-check" }, deMarca, " Conteúdo de marca ", h("small", { class: "suave" }, "(parceria paga com outra marca)")), rotuloCom);
      const produto = h("select", { "aria-label": "Produto do TikTok Shop" }, h("option", { value: "" }, "Nenhum"),
        produtos.produtos.map((p) => h("option", { value: p.id }, p.nome)));
      const agora = h("input", { type: "radio", name: "quando", checked: true });
      const agendar = h("input", { type: "radio", name: "quando" });
      const data = h("input", { type: "datetime-local", "aria-label": "Data e hora da publicação", disabled: true });
      const minimo = new Date(Date.now() + 5 * 60000); minimo.setSeconds(0, 0);
      const local = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
      data.min = local(minimo); data.max = local(new Date(Date.now() + 30 * 86400000)); data.value = local(new Date(Date.now() + 3600000));
      const consentimento = h("input", { type: "checkbox" });
      const declaracao = h("p", { class: "suave declaracao" }, tiktok.declaracao);
      const botao = h("button", { class: "botao principal", disabled: true, onclick: enviar }, "Publicar agora");
      const aviso = h("p", { class: "msg atencao", hidden: true, style: "margin:0" });
      function conferir() {
        const com = comercial.checked;
        opcoesCom.hidden = !com;
        rotuloCom.textContent = deMarca.checked ? "O vídeo será rotulado como “Parceria paga”." : suaMarca.checked ? "O vídeo será rotulado como “Conteúdo promocional”." : "Escolha pelo menos uma opção.";
        declaracao.textContent = com && deMarca.checked ? tiktok.declaracao_marca : tiktok.declaracao;
        const soEu = [...privacidade.options].find((o) => o.value === "SELF_ONLY");
        if (soEu) { soEu.disabled = com && deMarca.checked; soEu.textContent = soEu.disabled ? "Só eu (indisponível para conteúdo de marca)" : "Só eu"; }
        if (soEu && soEu.disabled && privacidade.value === "SELF_ONLY") privacidade.value = "";
        data.disabled = !agendar.checked;
        botao.textContent = agendar.checked ? "Agendar publicação" : "Publicar agora";
        let falta = "";
        if (!i.pode_publicar) falta = "A conta atingiu o limite de publicações por agora. Tente mais tarde.";
        else if (!privacidade.value) falta = "";
        else if (com && !suaMarca.checked && !deMarca.checked) falta = "";
        aviso.hidden = !falta; aviso.textContent = falta;
        botao.disabled = !i.pode_publicar || !privacidade.value || (com && !suaMarca.checked && !deMarca.checked) || !consentimento.checked || (agendar.checked && !data.value);
      }
      [privacidade, comercial, suaMarca, deMarca, agora, agendar, data, consentimento].forEach((x) => x.addEventListener("change", conferir));
      data.addEventListener("input", conferir);
      async function enviar() {
        botao.disabled = true;
        const escolhido = produtos.produtos.find((p) => p.id === produto.value);
        try {
          await api(`/api/c/anuncios/${a.id}/publicacoes`, { method: "POST", body: { chave: chave(), conta: F.conta, consentimento: true,
            legenda: leg.value, hashtags: tags.value, privacidade: privacidade.value, comentarios: coment.checked, dueto: dueto.checked, stitch: stitch.checked,
            comercial: { ativo: comercial.checked, sua_marca: suaMarca.checked, conteudo_de_marca: deMarca.checked },
            produto: escolhido || null, quando: agendar.checked ? new Date(data.value).toISOString() : "agora" } });
          avisar(agendar.checked ? "Publicação agendada (simulação)." : "Enviado (simulação). No TikTok, a publicação pode levar alguns minutos para aparecer.");
          carregar();
        } catch (e) { avisar(e.message); conferir(); }
      }
      corpo.replaceChildren(
        h("p", { style: "margin:0" }, "Publicando como ", h("strong", {}, i.creator_nickname), h("span", { class: "suave" }, ` @${i.creator_username}`)),
        h("p", { class: "suave", style: "margin:2px 0 8px" }, "Prévia: o vídeo acima é exatamente o que será publicado."),
        h("label", { class: "campo" }, "Legenda", leg), h("label", { class: "campo" }, "Hashtags", tags),
        h("label", { class: "campo" }, h("span", {}, "Produto do TikTok Shop ", h("small", { class: "suave" }, "(opcional, simulado)")), produto),
        h("label", { class: "campo" }, "Quem pode ver", privacidade),
        h("fieldset", { class: "grupo" }, h("legend", {}, "Permitir"), lComent, lDueto, lStitch),
        h("fieldset", { class: "grupo" }, h("legend", {}, "Divulgação"),
          h("label", { class: "linha-check" }, comercial, " Este vídeo divulga uma marca, produto ou serviço"), opcoesCom,
          h("label", { class: "linha-check desligado" }, h("input", { type: "checkbox", checked: true, disabled: true }), " Conteúdo gerado por IA ",
            h("small", { class: "suave" }, "(obrigatório: este vídeo foi criado com IA)"))),
        h("fieldset", { class: "grupo" }, h("legend", {}, "Quando"),
          h("label", { class: "linha-check" }, agora, " Publicar agora"), h("label", { class: "linha-check" }, agendar, " Agendar"),
          h("label", { class: "campo" }, h("span", {}, "Data e hora ", h("small", { class: "suave" }, `(${fuso()})`)), data)),
        declaracao, h("label", { class: "linha-check" }, consentimento, " Revisei o vídeo e os dados acima e autorizo esta publicação"),
        aviso, h("div", { class: "linha-botoes" }, botao));
      conferir();
    }
    lerCriador();
    return h("div", {}, h("label", { class: "campo" }, "Conta", contaSel), corpo);
  }
  carregar();
  return caixa;
}

// ── meus vídeos ─────────────────────────────────────────────────────────────────────────
async function telaVideos() {
  const r = await api("/api/c/anuncios");
  S.conta = r.conta; mostrarQuem();
  const rotulo = { pronto: ["Pronto", "ok"], produzindo: ["Criando…", "vivo"], falhou: ["Não terminou", "erro"], rascunho: ["Rascunho", ""] };
  trocar(h("div", { class: "linha-botoes entre" }, h("h1", { style: "margin:0" }, "Meus vídeos"),
      h("a", { class: "botao principal", href: "/", "data-link": true }, "Criar vídeo")),
    h("p", { class: "sub" }, temPlano() ? `${plural(S.conta.videos_restantes, "vídeo restante", "vídeos restantes")} este mês` : ""),
    r.anuncios.length ? h("div", { class: "grade" }, r.anuncios.map((a) => h("a", { class: "card-video", href: "/anuncio/" + a.id, "data-link": true },
      h("div", { class: "capa" }, h("img", { src: a.capa || a.foto, alt: "", loading: "lazy" })),
      h("strong", {}, a.nome), h("div", { class: "linha-botoes" }, h("span", { class: "etiqueta " + rotulo[a.estado][1] }, rotulo[a.estado][0]),
        a.demonstracao ? h("span", { class: "etiqueta demo" }, "demonstração") : "", h("span", { class: "suave" }, data(a.criado))))))
      : h("div", { class: "cartao vazio" }, h("h2", {}, "Nenhum vídeo ainda"), h("p", { class: "suave" }, "Seus anúncios aparecem aqui."),
        h("a", { class: "botao principal", href: "/", "data-link": true }, "Criar o primeiro")));
  if (r.anuncios.some((a) => a.estado === "produzindo")) S.timer = setTimeout(() => { if (location.pathname === "/meus-videos") telaVideos(); }, 4000);
}

// ── meu plano ───────────────────────────────────────────────────────────────────────────
function telaPlano() {
  const c = S.conta;
  const atual = c.plano;
  const uso = c.videos_total ? Math.round(100 * (c.videos_usados + c.videos_em_producao) / c.videos_total) : 0;
  trocar(h("h1", {}, "Meu plano"),
    atual ? h("div", { class: "cartao", style: "margin-bottom:22px" },
      h("div", { class: "linha-botoes entre" }, h("h2", { style: "margin:0" }, `Plano ${atual.nome}`), h("span", { class: "etiqueta ok" }, "Ativo")),
      h("p", { style: "margin:10px 0 6px" }, h("strong", {}, plural(c.videos_restantes, "vídeo restante", "vídeos restantes")), ` de ${c.videos_total} neste período`),
      h("div", { class: "barra", role: "img", "aria-label": `${uso}% usado` }, h("i", { style: `width:${uso}%` })),
      h("p", { class: "suave", style: "margin-top:8px" }, `Válido até ${data(c.periodo_fim)}.`, c.renovacao_paga ? " O próximo período já está pago." : ""))
      : h("p", { class: "sub" }, "Escolha um plano para começar a criar seus anúncios."),
    h("div", { class: "planos" }, S.planos.map((p) => h("div", { class: "cartao plano" + (atual && atual.id === p.id ? " atual" : "") },
      h("h2", { style: "margin:0" }, p.nome), h("div", { class: "preco" }, `R$ ${p.preco}`, h("small", {}, " /mês")),
      h("p", { style: "margin:0" }, h("strong", {}, `${p.videos_mes} vídeos por mês`)),
      h("ul", {}, h("li", {}, `Anúncios de ${p.duracao_s} segundos`), h("li", {}, `Pelo menos ${p.min_generativo_s} s de cenas criadas por IA`),
        h("li", {}, `Qualidade ${p.qualidade.toLowerCase()}`), p.inclui.map((x) => h("li", {}, x))),
      h("button", { class: "botao" + (atual ? "" : " principal"), "data-plano": p.id, onclick: () => assinar(p) },
        !atual ? "Assinar" : atual.id === p.id ? "Pagar o próximo mês" : "Mudar no próximo mês")))),
    h("p", { class: "suave", style: "margin-top:18px" }, "Preços em teste. Nesta demonstração o pagamento é simulado: nenhuma cobrança é feita."));
}
async function assinar(p) {
  const atual = S.conta.plano;
  const ok = await confirmar(`Plano ${p.nome}`, [`R$ ${p.preco} por mês, ${p.videos_mes} vídeos.`,
    atual ? "O novo período começa quando o atual terminar." : "Os vídeos ficam disponíveis na hora.",
    "Pagamento simulado: nenhuma cobrança de verdade."], "Confirmar pagamento simulado");
  if (!ok) return;
  try {
    const r = await api("/api/c/assinatura", { method: "POST", body: { plano: p.id, chave: chave() } });
    S.conta = r.conta; mostrarQuem(); avisar("Pagamento simulado aprovado."); telaPlano();
  } catch (e) { avisar(e.message); }
}

// ── minha conta ─────────────────────────────────────────────────────────────────────────
function telaConta() {
  const c = S.conta;
  trocar(h("h1", {}, "Minha conta"),
    h("div", { class: "cartao", style: "max-width:640px" },
      h("dl", { class: "dados" }, h("dt", {}, "Nome"), h("dd", {}, c.cliente.nome),
        h("dt", {}, "Tipo de conta"), h("dd", {}, c.cliente.simulado ? h("span", { class: "etiqueta demo" }, "Conta simulada (demonstração)") : "Conta"),
        h("dt", {}, "Plano"), h("dd", {}, c.plano ? c.plano.nome : "Nenhum"),
        h("dt", {}, "Vídeos neste período"), h("dd", {}, c.plano ? `${c.videos_usados} criados · ${c.videos_restantes} restantes` : "—"),
        h("dt", {}, "Válido até"), h("dd", {}, c.periodo_fim ? data(c.periodo_fim) : "—")),
      h("p", { class: "msg atencao", style: "margin-top:18px" }, S.aviso),
      h("div", { class: "linha-botoes" }, h("a", { class: "botao", href: "/meu-plano", "data-link": true }, "Ver planos"))));
}

mostrar();
