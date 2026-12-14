/* TikTok Shop Studio — área do cliente: Criar vídeo, Meus vídeos, Meu plano, Minha conta.
   Só fala com /api/c (nada de provedor, modelo, custo interno ou chave). */
"use strict";

const tela = document.getElementById("tela");
const S = { conta: null, planos: [], estilos: {}, demo: false, aviso: "", vozes: null, frase: "", timer: null,
  audio: null, tocando: null, rascunho: null };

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
const PASSOS = ["Produto", "Voz", "Confirmar", "Criando", "Pronto"];
function passos(atual) {
  return h("ol", { class: "passos", "aria-label": "Etapas" }, PASSOS.map((n, i) =>
    h("li", { class: i + 1 < atual ? "feito" : i + 1 === atual ? "atual" : "", "aria-current": i + 1 === atual ? "step" : null },
      h("b", {}, i + 1 < atual ? "✓" : String(i + 1)), n)));
}
function novoRascunho() {
  return { passo: 1, foto: null, previa: null, enviando: false, nome: "", preco: "", caracteristicas: "", info: "",
    estilo: "auto", recorte: null, voz: null, chave: chave() };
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
  if (R.passo === 2) return passoVoz(R);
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
    const estilos = h("div", { class: "estilos", role: "radiogroup", "aria-label": "Estilo do vídeo" },
      Object.entries(S.estilos).map(([id, e]) => h("label", { class: "escolha" },
        h("input", { type: "radio", name: "estilo", value: id, checked: R.estilo === id, onchange: () => { R.estilo = id; } }),
        h("strong", {}, e.nome), h("small", {}, e.descricao))));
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
        campo("Outras informações", "info", { tag: "textarea", max: 600, ph: "Para quem é, como usar, o que destacar" }),
        h("div", {}, h("div", { class: "campo", style: "font-weight:600;color:var(--texto2);font-size:14px;margin-bottom:6px" }, "Estilo do vídeo"), estilos))));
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

// passo 2: a voz, ouvindo a prévia (a mesma frase para todas)
async function passoVoz(R) {
  trocar(h("h1", {}, "Escolha a voz"), passos(2), h("p", { class: "suave" }, "Carregando as vozes…"));
  try { if (!S.vozes) { const r = await api("/api/c/vozes"); S.vozes = r.vozes; S.frase = r.frase; } }
  catch (e) { return trocar(h("h1", {}, "Escolha a voz"), passos(2), h("div", { class: "msg erro" }, e.message)); }
  const seguir = h("button", { class: "botao principal grande", disabled: !R.voz, onclick: () => { pararAudio(); R.passo = 3; telaCriar(); } }, "Continuar");
  const lista = h("div", { class: "vozes", role: "radiogroup", "aria-label": "Vozes" });
  const desenhar = () => lista.replaceChildren(...S.vozes.map((v) => {
    const tocar = h("button", { class: "tocar", type: "button", "aria-label": `Ouvir a voz ${v.nome}`, onclick: (e) => { e.stopPropagation(); ouvir(v, tocar); } }, "▶");
    return h("div", { class: "voz" + (R.voz === v.id ? " escolhida" : ""), role: "radio", tabindex: "0", "aria-checked": R.voz === v.id ? "true" : "false",
      "data-voz": v.id, onclick: () => { R.voz = v.id; seguir.disabled = false; desenhar(); },
      onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); R.voz = v.id; seguir.disabled = false; desenhar(); } } },
      tocar, h("strong", {}, v.nome, v.previa_teste ? h("span", { class: "etiqueta demo", style: "margin-left:6px" }, "prévia ilustrativa") : ""),
      h("small", {}, v.descricao));
  }));
  if (!S.vozes.length) {
    return trocar(h("h1", {}, "Escolha a voz"), passos(2), h("div", { class: "cartao vazio" }, h("h2", {}, "As vozes estão sendo preparadas"),
      h("p", { class: "suave" }, "Tente de novo mais tarde. Sua foto continua guardada nesta página."),
      h("button", { class: "botao", onclick: () => { R.passo = 1; telaCriar(); } }, "Voltar")));
  }
  desenhar();
  trocar(h("h1", {}, "Escolha a voz"), h("p", { class: "sub" }, "Toque em ▶ para ouvir. Todas dizem a mesma frase:"),
    h("p", { class: "frase" }, `“${S.frase}”`), passos(2), lista,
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
  try { r = await api("/api/c/anuncios/resumo", { method: "POST", body: { foto: R.foto, voz: R.voz, estilo: R.estilo } }); }
  catch (e) { r = { erro: e.message }; }
  const voltar = h("button", { class: "botao", onclick: () => { R.passo = 2; telaCriar(); } }, "Voltar");
  if (r.erro) return trocar(h("h1", {}, "Confirme seu vídeo"), passos(3), h("div", { class: "msg erro" }, r.erro), voltar);
  const criar = h("button", { class: "botao principal grande", id: "criar", disabled: !r.pode_criar, onclick: async () => {
    const ok = await confirmar("Criar este vídeo?", [`Ele usa 1 dos seus ${plural(r.videos_restantes, "vídeo restante", "vídeos restantes")} do mês.`,
      "Se algo der errado, o vídeo não é descontado e fica guardado para tentar de novo."], "Sim, criar meu vídeo");
    if (!ok) return;
    criar.disabled = true;
    try {
      const a = await api("/api/c/anuncios", { method: "POST", body: { chave: R.chave, confirmado: true, foto: R.foto, voz: R.voz,
        estilo: R.estilo, nome: R.nome, preco: R.preco, caracteristicas: R.caracteristicas, info: R.info, recorte: R.recorte || undefined } });
      S.rascunho = null;
      ir("/anuncio/" + a.id);
    } catch (e) { criar.disabled = false; avisar(e.message); }
  } }, "Criar meu vídeo");
  const item = (dt, dd) => h("div", {}, h("dt", {}, dt), h("dd", {}, dd));
  trocar(h("h1", {}, "Confirme seu vídeo"), passos(3),
    h("div", { class: "cartao resumo" }, h("img", { src: R.previa, alt: "Seu produto" }),
      h("div", {}, h("dl", { class: "itens" },
        item("Duração", `${r.duracao_s} segundos`), item("Voz", r.voz), item("Qualidade", `${r.qualidade} · plano ${r.plano}`),
        item("Vídeos restantes", `${r.videos_restantes} → ${Math.max(0, r.videos_restantes - 1)}`)),
        h("p", { class: "suave", style: "margin-top:14px" }, `Pelo menos ${r.min_generativo_s} segundos de cenas criadas por IA, com narração, legendas e formato vertical para o TikTok.`),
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
      const corpo = { legenda: legenda.value, hashtags: hashtags.value, estilo_legenda: estiloLeg.value };
      if (falas.some((f, i) => f.value !== a.falas[i])) corpo.falas = falas.map((f) => f.value);   // só se mudou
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
        h("p", { class: "msg atencao", style: "margin:0" }, a.aviso_ia),
        a.falas_mudaram ? h("div", { class: "msg" }, "Você mudou as falas. Para gravar a narração nova, crie o vídeo de novo.",
          h("div", { style: "margin-top:8px" }, h("button", { class: "botao pequeno principal", onclick: () => tentar(a, "Gravar as falas novas?") }, "Criar com as falas novas"))) : "",
        h("details", { class: "editar" }, h("summary", {}, "Editar detalhes"),
          h("div", { class: "dentro" },
            h("label", { class: "campo" }, "Hashtags", hashtags),
            h("label", { class: "campo" }, h("span", {}, "Estilo das legendas no vídeo ", h("small", {}, "(refeito na hora, sem usar vídeos do plano)")), estiloLeg),
            h("div", { class: "campo" }, h("span", {}, "Falas da narração ", h("small", {}, "(gravar de novo usa 1 vídeo do plano)")), ...falas),
            h("div", { class: "linha-botoes" }, h("button", { class: "botao principal", onclick: salvar }, "Salvar alterações")))),
        h("div", { class: "linha-botoes" }, h("a", { class: "botao", href: "/", "data-link": true, onclick: () => { S.rascunho = null; } }, "Criar outro vídeo"),
          h("button", { class: "botao perigo pequeno", onclick: () => apagar(a) }, "Excluir")))));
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
