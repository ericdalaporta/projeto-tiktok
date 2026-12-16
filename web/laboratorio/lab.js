/* Laboratório (só local): provedores, modelos, vozes, estratégias, simulador, clientes simulados e piloto. */
"use strict";

const tela = document.getElementById("tela");
let D = null;
let ULTIMA_SIM = null;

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
async function api(caminho, opcoes = {}) {
  const init = { method: opcoes.method || "GET", headers: {} };
  if (opcoes.body !== undefined) { init.body = JSON.stringify(opcoes.body); init.headers["Content-Type"] = "application/json"; }
  const r = await fetch(caminho, init);
  let data = {};
  try { data = await r.json(); } catch (_) { /* sem corpo */ }
  if (!r.ok) throw Object.assign(new Error((data.error && data.error.message) || `Erro ${r.status}`), { status: r.status });
  return data;
}
function avisar(texto) {
  const a = document.getElementById("aviso");
  a.textContent = texto; a.hidden = false;
  clearTimeout(avisar.t); avisar.t = setTimeout(() => { a.hidden = true; }, 4500);
}
const usdM = (m, casas = 4) => "US$ " + (Number(m || 0) / 1e6).toFixed(casas);
const usd = (x, casas = 4) => "US$ " + Number(x || 0).toFixed(casas);
const brlC = (c) => "R$ " + (Number(c || 0) / 100).toLocaleString("pt-BR", { minimumFractionDigits: 2 });
const brl = (x) => "R$ " + Number(x || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const quando = (s) => s ? new Date(s * 1000).toLocaleString("pt-BR") : "—";
const tabela = (cab, linhas) => h("div", { class: "tabela" }, h("table", {}, h("thead", {}, h("tr", {}, cab.map((c) => h("th", {}, c)))),
  h("tbody", {}, linhas)));
const kpi = (dt, dd) => h("div", {}, h("dt", {}, dt), h("dd", {}, dd));
async function acao(fn, ok) {
  try { await fn(); if (ok) avisar(ok); await carregar(); } catch (e) { avisar(e.message); }
}

// abas: cada uma reúne as seções de antes (nenhuma função saiu); a aba fica no endereço (#aba)
const ABAS = {
  visao: () => [topo(), secEstados(true), secProntidao(true)],
  provedores: () => [secEstados(false), secProvedores(), secProntidao(false)],
  vozes: () => [secVozes()],
  modelos: () => [secModelos()],
  modos: () => [secModos()],
  qualidade: () => [secQualidade()],
  piloto: () => [secPiloto()],
  financeiro: () => [secClientes()],
  comercial: () => [secProposta(), secEstrategias(), secSimulador()],
  publicacao: () => [secPublicacao()],
};
const aba = () => (ABAS[location.hash.slice(1)] ? location.hash.slice(1) : "visao");
let P = null;

async function carregar() {
  const y = window.scrollY;
  [D, P] = await Promise.all([api("/api/lab/painel"), api("/api/lab/prontidao")]);
  const a = aba();
  document.querySelectorAll("[data-aba]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.aba === a)));
  tela.replaceChildren(...ABAS[a]());
  window.scrollTo(0, y);
}
document.querySelectorAll("[data-aba]").forEach((b) => b.addEventListener("click", () => { location.hash = b.dataset.aba; }));
window.addEventListener("hashchange", () => { window.scrollTo(0, 0); carregar(); });

// ── prontidão por provedor: seis estados separados (um não implica o seguinte) ─────────────────
const ESTADOS_PROV = [["implementado", "Implementado"], ["configurado", "Configurado"], ["autenticado", "Autenticado"],
  ["com_saldo", "Com saldo"], ["testado", "Testado"], ["aprovado", "Aprovado"]];
function secEstados(resumo) {
  return h("section", { id: "estados" }, h("h2", {}, "Prontidão dos provedores de vídeo", h("small", {}, "código, chave (sem mostrar o valor), autenticação, saldo, teste real e aprovação: cada um à parte")),
    tabela(["Provedor", ...ESTADOS_PROV.map((x) => x[1]), "Modelos"], D.prontidao_provedores.map((p) => h("tr", {},
      h("td", {}, h("strong", {}, p.nome), resumo ? "" : h("div", { class: "mini" }, `${p.papel} · variável ${p.variavel}`)),
      ESTADOS_PROV.map(([k]) => h("td", {}, h("span", { class: "etiqueta " + (p.estados[k] ? "ok" : "") }, p.estados[k] ? "sim" : "não"))),
      h("td", { class: "n" }, `${p.modelos} no catálogo · ${p.em_planos} em planos`)))),
    resumo ? "" : h("p", { class: "mini" }, "Configurado = a chave existe no .env ou no navegador. Autenticado = a chave foi aceita numa consulta gratuita. Com saldo = saldo lido e positivo. Testado = algum modelo gerou de verdade. Aprovado = o dono aprovou algum modelo para clientes. Nada aqui gera vídeo."));
}

// ── proposta comercial: 3 planos × 3 cenários (otimista, realista, pessimista) ─────────────────
function secProposta() {
  const pr = D.proposta, CEN = ["otimista", "realista", "pessimista"];
  return h("section", { id: "proposta" }, h("h2", {}, "Proposta dos planos", h("small", {}, "custo por anúncio aproveitável contra a meta de cada plano")),
    tabela(["Plano", "Preço", "Vídeos", "Duração", "Resolução", "Meta", ...CEN.map((c) => c[0].toUpperCase() + c.slice(1)), "Situação"], pr.planos.map((p) => h("tr", {},
      h("td", {}, h("strong", {}, p.nome), h("div", { class: "mini" }, p.modelo || "sem modelo")),
      h("td", { class: "n" }, brl(p.preco_brl)), h("td", { class: "n" }, String(p.videos_mes)), h("td", { class: "n" }, p.duracao_s + " s"),
      h("td", {}, p.resolucao), h("td", { class: "n" }, brl(p.meta_custo_brl)),
      CEN.map((c) => { const x = p.cenarios[c]; return h("td", { class: "n" }, x ? [brl(x.custo_anuncio_brl), " ",
        h("span", { class: "etiqueta " + (x.dentro_da_meta ? "ok" : "erro") }, x.dentro_da_meta ? "na meta" : "acima"),
        h("div", { class: "mini" }, `margem ${Number(x.margem_ia_franquia_cheia_pct).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}% (franquia cheia)`)] : "—"); }),
      h("td", {}, h("span", { class: "etiqueta " + (p.validacao === "pendente" ? "demo" : "") }, p.validacao || "—"))))),
    h("p", { class: "mini" }, pr.aviso),
    h("details", {}, h("summary", { class: "mini" }, "Premissas"), h("pre", { class: "mini" }, JSON.stringify(pr.premissas, null, 2))));
}

// ── modos criativos e o que os clientes acharam ──────────────────────────────────────────────
function secModos() {
  const av = D.avaliacoes, porModo = Object.fromEntries(av.por_modo.map((x) => [x.chave, x]));
  const probs = (g) => Object.entries(g.problemas).map(([k, n]) => `${k} ×${n}`).join(", ") || "—";
  return h("section", { id: "modos" }, h("h2", {}, "Modos criativos", h("small", {}, `${av.total} avaliações de clientes; servem para decidir, não treinam nenhum modelo`)),
    tabela(["Modo", "Regras", "No piloto", "Avaliações", "Média", "Problemas apontados"], D.modos.map((m) => { const g = porModo[m.id]; return h("tr", {},
      h("td", {}, h("strong", {}, m.nome), h("div", { class: "mini" }, m.explicacao)),
      h("td", { class: "mini" }, [m.primeira_pessoa ? "primeira pessoa" : "", m.sem_maos ? "sem mãos" : "", m.exige_narracao ? "exige narração" : ""].filter(Boolean).join(" · ") || "—"),
      h("td", {}, h("span", { class: "etiqueta " + (m.no_piloto ? "ok" : "") }, m.no_piloto ? "sim" : "não")),
      h("td", { class: "n" }, g ? String(g.n) : "0"), h("td", { class: "n" }, g ? g.media.toFixed(2) : "—"), h("td", { class: "mini" }, g ? probs(g) : "—")); })),
    h("h3", { style: "margin-top:18px" }, "Por modelo de vídeo"),
    av.por_modelo.length ? tabela(["Modelo", "Avaliações", "Média", "Problemas apontados"], av.por_modelo.map((g) => h("tr", {},
      h("td", {}, g.chave), h("td", { class: "n" }, String(g.n)), h("td", { class: "n" }, g.media.toFixed(2)), h("td", { class: "mini" }, probs(g))))) :
      h("p", { class: "suave" }, "Nenhuma avaliação de cliente ainda. Sem avaliações reais, nenhum modo foi validado em qualidade."));
}

// ── prontidão do fal: seis estados com evidência (sem inferência para testar) ─────────────────
const NOMES_PRONTIDAO = { configurado: "Configurado", autenticado: "Autenticado", com_saldo: "Com saldo",
  preparado: "Preparado tecnicamente", testado: "Testado na prática", aprovado: "Aprovado para produção comercial" };
function secProntidao(resumo) {
  return h("section", { id: "prontidao" }, h("h2", {}, "Prontidão do fal.ai", h("small", {}, `preços conferidos em ${P.conferido}; nada aqui gera vídeo, voz ou imagem`)),
    h("div", { class: "kpis" }, P.itens.map((i) => h("div", {}, h("dt", {}, NOMES_PRONTIDAO[i.chave]),
      h("dd", {}, h("span", { class: "etiqueta " + (i.ok ? "ok" : "erro") }, i.ok ? "sim" : "não")),
      resumo ? "" : h("p", { class: "mini" }, i.evidencia), resumo || !i.pendente ? "" : h("p", { class: "mini" }, "Falta: " + i.pendente)))),
    resumo ? "" : h("div", { class: "linha-botoes" },
      h("button", { class: "botao pequeno", onclick: () => acao(() => api("/api/lab/prontidao/conferir-chave", { method: "POST" }), "Chave conferida (consulta gratuita).") }, "Conferir chave (grátis)"),
      h("button", { class: "botao pequeno", onclick: () => acao(() => api("/api/lab/saldo/fal", { method: "POST" }), "Saldo lido.") }, "Ler saldo (grátis)")));
}

// ── prontidão de publicação no TikTok ──────────────────────────────────────────────────────────
function secPublicacao() {
  return h("section", { id: "publicacao" }, h("h2", {}, "Prontidão de publicação", h("small", {}, "publicação real desligada; a área do cliente só simula")),
    h("ul", { class: "travas" }, P.publicacao.map((r) => h("li", { class: r.ok ? "ok" : "nao" }, (r.ok ? "✓ " : "✗ ") + r.requisito))),
    h("p", { class: "mini" }, "Detalhes, limites e fontes oficiais em docs/TIKTOK_INTEGRACAO.md. Nenhuma conta real foi conectada e nada foi publicado."));
}

// ── avaliação de qualidade: os anúncios lado a lado (antes ficava dentro de Modelos) ─────────────
function secQualidade() {
  return h("section", { id: "qualidade" }, h("h2", {}, "Avaliação de qualidade", h("small", {}, "anúncios terminados lado a lado, com as medidas locais e a sua nota")),
    D.anuncios.length ? h("div", { class: "lado" }, D.anuncios.map(cartaoAnuncio)) : h("p", { class: "suave" }, "Nenhum anúncio de cliente ainda."));
}

// ── topo: configuração e dinheiro (separados: receita simulada, gasto simulado, gasto real, saldo, pendências) ──
function topo() {
  const f = D.financeiro, c = D.config;
  const teto = h("input", { type: "number", min: "0", step: "0.5", value: c.teto_mensal_usd, style: "width:110px", "aria-label": "Teto mensal de gasto real em US$" });
  return h("section", {}, h("h1", {}, "Laboratório de produção"),
    h("p", { class: "sub" }, `Preços conferidos em ${D.conferido}. Valores simulados nunca aparecem como desempenho real.`),
    h("dl", { class: "kpis" },
      kpi("Receita simulada", `${brlC(f.receita_simulada_centavos)} (${f.pagamentos} pag.)`),
      kpi("Gasto simulado (tabela)", usdM(f.gasto_simulado_micro)),
      kpi("Gasto real", usdM(f.gasto_real_micro)),
      kpi("Comprometido real no mês", usdM(f.comprometido_real_micro)),
      kpi("Teto mensal de gasto real", usdM(f.teto_mensal_micro, 2)),
      kpi("Pendências no provedor", String(pendRemotas(f).length)),
      kpi("Saldo fal (último lido)", (D.provedores.find((p) => p.id === "fal") || {}).saldo ? `US$ ${D.provedores.find((p) => p.id === "fal").saldo.valor}` : "não lido")),
    h("div", { class: "cartao linha-botoes" },
      h("label", { class: "chave-liga" }, h("input", { type: "checkbox", id: "simulada", checked: c.producao_simulada,
        onchange: (e) => acao(() => api("/api/lab/config", { method: "POST", body: { producao_simulada: e.target.checked } }), "Configuração salva.") }),
        "Produção simulada (vídeo e voz locais, marcados, sem custo)"),
      h("label", { class: "chave-liga" }, h("input", { type: "checkbox", checked: c.vozes_desenvolvimento,
        onchange: (e) => acao(() => api("/api/lab/config", { method: "POST", body: { vozes_desenvolvimento: e.target.checked } }), "Configuração salva.") }),
        "Vozes de desenvolvimento (Gemini, cota gratuita)"),
      h("span", { class: "chave-liga" }, "Teto mensal de gasto real (US$)", teto,
        h("button", { class: "botao pequeno", onclick: () => acao(() => api("/api/lab/config", { method: "POST", body: { teto_mensal_usd: teto.value } }), "Teto salvo.") }, "Salvar"))),
    pendRemotas(f).length ? h("div", { class: "msg atencao" }, h("strong", {}, "Transações sem resultado no provedor: "),
      pendRemotas(f).map((p) => `${p.provedor} ${p.modelo} ${p.id_provedor} (estimado ${usdM(p.estimado_micro)}, desde ${quando(p.criado)})`).join("; ")) : "",
    pendReservas(f).length ? h("div", { class: "msg atencao" }, h("strong", {}, "Chamadas autorizadas ainda sem registro de gasto: "),
      pendReservas(f).map((p) => `pedido ${String(p.pedido || "").slice(0, 8)} (reservado ${usdM(p.estimado_micro)}, desde ${quando(p.criado)})`).join("; "),
      " — normal durante uma produção. Se o pedido já terminou, a chamada foi interrompida antes do registro: confira o consumo no painel do provedor.") : "");
}

// reservas internas (financeiro.AUTORIZACAO) não são transações no provedor: aparecem à parte, com o que significam
function pendReservas(f) { return f.pendencias.filter((p) => p.provedor === "autorizacao"); }
function pendRemotas(f) { return f.pendencias.filter((p) => p.provedor !== "autorizacao"); }

// ── A. provedores ───────────────────────────────────────────────────────────────────────
function secProvedores() {
  const CH = { validada: ["validada", "ok"], nao_testada: ["não testada", "demo"], recusada: ["recusada", "erro"], sem_chave: ["sem chave", ""] };
  return h("section", { id: "provedores" }, h("h2", {}, "Provedores", h("small", {}, "uma conta paga principal (fal.ai); as outras são alternativas administrativas, sem troca automática")),
    tabela(["Provedor", "Papel", "Uso", "Chave", "Saldo (último lido)", ""], D.provedores.map((p) => h("tr", {},
      h("td", {}, h("strong", {}, p.nome), p.obrigatorio ? h("div", { class: "mini" }, "obrigatório para produção") : ""),
      h("td", {}, p.papel), h("td", {}, p.uso),
      h("td", {}, h("span", { class: "etiqueta " + (CH[p.chave] || CH.sem_chave)[1] }, (CH[p.chave] || CH.sem_chave)[0])),
      h("td", {}, p.saldo ? `${p.saldo.valor} ${p.saldo.unidade} · ${quando(p.saldo.lido)}` : "desconhecido"),
      h("td", {}, p.id === "fal" ? h("button", { class: "botao pequeno", onclick: () => acao(() => api("/api/lab/saldo/fal", { method: "POST" }), "Saldo lido.") }, "Ler saldo (grátis)") : "")))));
}

// ── B. modelos de vídeo e comparação lado a lado ───────────────────────────────────────────
function secModelos() {
  const etapas = (e) => h("div", { class: "etapas" }, D.etapas.map((k, i) => h("span", { class: e[k].ok ? "ok" : "", title: `${D.rotulos[k]}: ${e[k].motivo}` }, String(i + 1))));
  return h("section", { id: "modelos" }, h("h2", {}, "Modelos de vídeo", h("small", {}, "8 etapas: " + D.etapas.map((k, i) => `${i + 1} ${D.rotulos[k].toLowerCase()}`).join(" · "))),
    tabela(["Modelo", "Resolução nativa", "Preço publicado", "US$/s (clipe 5 s)", "Clipe 10 s", "Durações", "Etapas", "Planos", ""],
      D.modelos.map((m) => h("tr", {},
        h("td", {}, h("strong", {}, m.nome), h("div", { class: "mini" }, m.endpoint), m.faixa_economica ? h("span", { class: "etiqueta ok" }, "faixa econômica") : "",
          h("div", { class: "mini" }, m.notas)),
        h("td", {}, m.resolucao, h("div", { class: "mini" }, "exporta 1080×1920"), h("div", { class: "mini" }, m.vertical)),
        h("td", { class: "n" }, `US$ ${m.preco} / ${m.unidade}`), h("td", { class: "n" }, usd(m.por_segundo)),
        h("td", { class: "n" }, usd(m.custo_clipe), h("div", { class: "mini" }, `cobra ${m.cobrado_clipe_s} s`)),
        h("td", {}, Array.isArray(m.duracoes) ? m.duracoes.join(", ") + " s" : m.duracoes, h("div", { class: "mini" }, `máx. ${m.max_s} s por clipe`)),
        h("td", {}, etapas(m.estado), m.estado.pronto_para_producao ? h("span", { class: "etiqueta ok" }, "pronto") : ""),
        h("td", {}, m.planos.join(", ") || "—"),
        h("td", {}, (() => { const prova = (D.evidencia_piloto || {})[m.id] || [], ja = (D.aprovacoes || {})[m.id] || [];
          return [ja.length ? h("div", { class: "mini" }, "aprovado em: " + ja.join(", ")) : "",
            prova.length ? h("div", { class: "mini" }, "entregou no piloto: " + prova.join(", ")) : "",
            h("button", { class: "botao pequeno", disabled: !prova.length && !ja.length,
              title: prova.length ? "" : "Só depois de um anúncio real entregue no piloto, por modo",
              onclick: () => acao(() => api(`/api/lab/modelos/${m.id}/aprovar`, { method: "POST", body: ja.length ? { aprovado: false } : { aprovado: true, modos: prova } }), "Salvo.") },
              ja.length ? "Retirar aprovação" : "Aprovar nos modos testados")]; })())))),
    h("p", { class: "mini" }, "Marca d'água: o fal não anuncia nestes endpoints (conferir no piloto). Latência: não medida (sem geração real). Fonte: tabela pública de cada modelo no fal."));
}
function cartaoAnuncio(a) {
  const prod = a.producao || {};
  const CRIT = ["realismo", "fidelidade", "movimento", "nitidez", "apelo", "preferencia"];
  const campos = CRIT.map((k) => h("input", { type: "number", min: "0", max: "5", value: (a.avaliacao || {})[k] ?? "", "data-k": k }));
  const obs = h("input", { type: "text", placeholder: "observação", "aria-label": "Observação da avaliação", value: (a.avaliacao || {}).obs || "" });
  return h("div", { class: "cartao" },
    a.video ? h("video", { src: a.video, poster: a.capa || null, controls: true, preload: "none" }) : h("div", { class: "msg" }, "Sem vídeo"),
    h("strong", {}, a.nome || a.id.slice(0, 8)),
    h("div", {}, prod.simulado ? h("span", { class: "etiqueta demo" }, "SIMULADO") : h("span", { class: "etiqueta vivo" }, "real"),
      " ", h("span", { class: "etiqueta" }, a.pedido || "sem pedido")),
    h("div", { class: "mini" }, `${prod.modelo_video || "—"} · voz ${prod.voz_id || "—"} (${prod.voz_modelo || "—"})`),
    h("div", { class: "mini" }, `Gerado por IA: ${a.gerado_s ?? "—"} s${a.gerado_simulado_s ? ` (simulado ${a.gerado_simulado_s} s)` : ""} · ${a.dur ? a.dur.toFixed(1) + " s" : ""}`),
    h("div", { class: "mini" }, `Gasto registrado: ${usdM(a.gasto_micro)}${prod.simulado ? " (tabela, simulado)" : ""}`),
    a.erro_interno ? h("div", { class: "msg erro", style: "margin:0;font-size:12.5px" }, a.erro_interno) : "",
    h("details", {}, h("summary", { class: "mini" }, "Cenas e medidas locais"), h("ul", { class: "mini" }, a.cenas.map((c) =>
      h("li", {}, `${c.tipo}${c.modelo ? " · " + c.modelo : ""}${c.simulado ? " · simulado" : ""}${c.local ? " · " + c.local : ""}`)))),
    h("div", { class: "notas" }, CRIT.map((k, i) => h("label", {}, k, campos[i]))), obs,
    h("button", { class: "botao pequeno", onclick: () => {
      const body = { obs: obs.value }; campos.forEach((c) => { if (c.value !== "") body[c.dataset.k] = Number(c.value); });
      acao(() => api(`/api/lab/anuncios/${a.id}/avaliacao`, { method: "POST", body }), "Avaliação salva.");
    } }, "Salvar avaliação"));
}

// ── C. vozes ────────────────────────────────────────────────────────────────────────────
// rubrica da avaliação de voz (vozes.RUBRICA): ouvir a prévia REAL antes de aprovar; nada disso foi executado ainda
const RUBRICA_VOZ = [["pronuncia", "pronúncia pt-BR"], ["naturalidade", "natural"], ["emocao", "emoção"], ["persuasao", "persuasão"],
  ["precos_e_nomes", "preços e nomes"], ["inteligibilidade", "clareza"], ["cabe_em_10s", "cabe em 10 s"]];
function secVozes() {
  return h("section", { id: "vozes" }, h("h2", {}, "Biblioteca de vozes", h("small", {}, `frase das prévias: “${D.frase}”`)),
    tabela(["Voz", "No provedor", "Estado", "Prévia", "Notas (0–5)", "Ações"], D.vozes.map((v) => {
      const notas = RUBRICA_VOZ.map(([k]) => k).map((k) => h("input", { type: "number", min: "0", max: "5", value: v.notas[k] ?? "", "data-k": k }));
      return h("tr", {},
        h("td", {}, h("strong", {}, v.nome), v.desenvolvimento ? h("span", { class: "etiqueta demo", style: "margin-left:6px" }, "desenvolvimento") : "",
          h("div", { class: "mini" }, `${v.genero} · ${v.estilo}`)),
        h("td", {}, `${v.provedor} · ${v.voz}`, h("div", { class: "mini" }, v.modelo), h("div", { class: "mini" }, v.uso_comercial)),
        h("td", {}, h("span", { class: "etiqueta " + (v.aprovada ? "ok" : v.previa && v.previa.origem === "teste" ? "demo" : "") }, v.estado),
          v.visivel ? h("div", { class: "mini" }, "visível ao cliente") : h("div", { class: "mini" }, "oculta")),
        h("td", {}, v.previa ? h("audio", { src: `/api/lab/vozes/${v.id}/previa?${v.previa.gerado_em}`, controls: true, preload: "none" }) : "—",
          v.previa ? h("div", { class: "mini" }, `${v.previa.origem} · custo ${usd(v.previa.custo_usd)} · ${quando(v.previa.gerado_em)}`) : h("div", { class: "mini" }, `gerar custa ≈ ${usd(v.custo_previa_usd, 5)}`)),
        h("td", {}, h("div", { class: "notas" }, notas.map((n, i) => h("label", {}, RUBRICA_VOZ[i][1], n))),
          h("button", { class: "botao pequeno", style: "margin-top:4px", onclick: () => {
            const body = {}; notas.forEach((n) => { if (n.value !== "") body[n.dataset.k] = Number(n.value); });
            acao(() => api(`/api/lab/vozes/${v.id}`, { method: "POST", body: { notas: body } }), "Notas salvas.");
          } }, "Salvar notas")),
        h("td", {}, h("div", { class: "linha-botoes" },
          h("button", { class: "botao pequeno", disabled: !v.previa, onclick: () => acao(() => api(`/api/lab/vozes/${v.id}`, { method: "POST", body: { visivel: !v.visivel } }), "Salvo.") }, v.visivel ? "Ocultar" : "Mostrar ao cliente"),
          h("button", { class: "botao pequeno", disabled: !(v.previa && v.previa.origem === "real"), onclick: () => acao(() => api(`/api/lab/vozes/${v.id}`, { method: "POST", body: { aprovada: !v.aprovada } }), "Salvo.") }, v.aprovada ? "Retirar aprovação" : "Aprovar"),
          !(v.previa && v.previa.origem === "real") ? h("button", { class: "botao pequeno", onclick: () => gerarPrevia(v) }, v.provedor === "gemini" ? "Gerar prévia (cota grátis)" : "Gerar prévia (paga)") : "",
          !(v.previa && v.previa.origem === "real") ? h("button", { class: "botao pequeno", onclick: () => acao(() => api(`/api/lab/vozes/${v.id}/previa-teste`, { method: "POST" }), "Prévia de teste criada.") }, "Prévia de teste (local)") : "")));
    })));
}
async function gerarPrevia(v) {
  let body = {};
  if (v.provedor !== "gemini") {
    if (!confirm(`Gerar a prévia de ${v.nome} custa cerca de US$ ${Number(v.custo_previa_usd).toFixed(5)} (cobrado na conta fal). Só funciona com teto mensal de gasto real definido. Continuar?`)) return;
    body = { confirmado: true };
  }
  acao(() => api(`/api/lab/vozes/${v.id}/previa`, { method: "POST", body }), "Prévia gerada.");
}

// ── D. estratégias (planos e a produção que cada um usaria agora) ─────────────────────────
function secEstrategias() {
  return h("section", { id: "estrategias" }, h("h2", {}, "Estratégias de produção por plano", h("small", {}, "1 clipe por cena de IA; só as cenas necessárias para o mínimo gerado; sem troca automática para modelo mais caro")),
    h("div", { class: "planos" }, D.planos.map((p) => {
      const campos = { preco_centavos: p.preco_centavos, videos_mes: p.videos_mes, duracao_s: p.duracao_s, min_generativo_s: p.min_generativo_s,
        orcamento_video_usd: p.orcamento_video_usd };
      const inputs = Object.fromEntries(Object.entries(campos).map(([k, v]) => [k, h("input", { type: "text", value: v })]));
      const modelos = h("input", { type: "text", value: p.video_modelos.join(", ") });
      return h("div", { class: "cartao plano" }, h("h3", { style: "margin:0" }, `${p.nome} · ${brlC(p.preco_centavos)}`),
        h("div", { class: "mini" }, `${p.videos_mes} vídeos · ${p.duracao_s} s · mín. ${p.min_generativo_s} s de IA · ${p.qualidade} (${p.resolucao_alvo}) · teto ${usd(p.orcamento_video_usd, 2)}/vídeo · voz ${p.voz_modelo}`),
        h("div", {}, p.modelo_agora ? h("span", { class: "etiqueta ok" }, "produção agora: " + p.modelo_agora) : h("span", { class: "etiqueta erro" }, "sem produção real agora"),
          p.motivo ? h("div", { class: "mini" }, p.motivo) : ""),
        tabela(["Modelo", "Vídeo", "Voz", "Total (teto)"], Object.entries(p.custos).map(([m, c]) => h("tr", {}, h("td", {}, m.split("/").slice(-2).join("/")),
          h("td", { class: "n" }, c.video_usd === "Infinity" ? "não cobre" : usd(c.video_usd)), h("td", { class: "n" }, usd(c.voz_usd)),
          h("td", { class: "n" }, c.total_usd === "Infinity" ? "—" : usd(c.total_usd))))),
        p.simulacao && !p.simulacao.erro ? h("div", { class: "mini" }, `Simulado (1º modelo): anúncio que deu certo ${usd(p.simulacao.anuncio.sucesso_usd)} (${brl(p.simulacao.anuncio.sucesso_brl)}); margem uso médio ${brl(p.simulacao.margem_uso_medio_brl)}, uso máximo ${brl(p.simulacao.margem_uso_maximo_brl)}; máx. sustentável ${p.simulacao.max_videos_sustentaveis} vídeos`) : "",
        h("details", {}, h("summary", { class: "mini" }, "Editar plano"), h("div", { class: "form" },
          Object.entries(inputs).map(([k, i]) => h("label", {}, k, i)), h("label", { style: "grid-column:1/-1" }, "modelos (ordem de preferência)", modelos),
          h("button", { class: "botao pequeno", onclick: () => {
            const body = Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.value]));
            body.video_modelos = modelos.value.split(",").map((s) => s.trim()).filter(Boolean);
            acao(() => api(`/api/lab/planos/${p.id}`, { method: "POST", body }), "Plano salvo.");
          } }, "Salvar"))));
    })));
}

// ── E. simulador ────────────────────────────────────────────────────────────────────────
function secSimulador() {
  const ent = { ...D.simulador_padrao, ...(ULTIMA_SIM ? ULTIMA_SIM.entrada : {}) };
  const inputs = {};
  const campos = Object.keys(D.simulador_padrao).map((k) => {
    let i;
    if (k === "modelo_video") i = h("select", {}, D.modelos.map((m) => h("option", { value: m.id, selected: m.id === ent[k] }, m.nome)));
    else if (k === "modelo_voz") i = h("select", {}, Object.keys(D.modelos_voz).map((m) => h("option", { value: m, selected: m === ent[k] }, m)));
    else i = h("input", { type: "text", value: ent[k] });
    inputs[k] = i;
    return h("label", {}, k, i);
  });
  const usarPlano = (p) => { const s = p.simulacao && p.simulacao.entrada; if (s) { ULTIMA_SIM = p.simulacao; carregar(); } };
  const r = ULTIMA_SIM;
  return h("section", { id: "simulador" }, h("h2", {}, "Simulador de planos", h("small", {}, "margem de contribuição estimada; hipóteses até o piloto real")),
    h("div", { class: "linha-botoes", style: "margin-bottom:10px" }, D.planos.map((p) => h("button", { class: "botao pequeno", onclick: () => usarPlano(p) }, "Carregar " + p.nome))),
    h("div", { class: "cartao", style: "margin-bottom:10px" }, h("h3", {}, "Medido no piloto (razão real)"),
      D.medicoes_piloto.length ? tabela(["Modelo", "Entregues / falhas", "Cenas cobradas / de IA", "Gasto em vídeo", ""], D.medicoes_piloto.map((m) => h("tr", {},
        h("td", {}, m.nome), h("td", { class: "n" }, `${m.entregues} / ${m.falhas}`), h("td", { class: "n" }, `${m.cenas_cobradas} / ${m.cenas_ia}`),
        h("td", { class: "n" }, usd(m.gasto_video_usd)),
        h("td", {}, m.entrada_simulador ? h("button", { class: "botao pequeno", onclick: async () => {
          try { ULTIMA_SIM = await api("/api/lab/simular", { method: "POST", body: { ...Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.value])), ...m.entrada_simulador } }); carregar(); }
          catch (e) { avisar(e.message); } } }, "Simular com o medido") : h("span", { class: "mini" }, "sem anúncio entregue"))))) :
        h("p", { class: "mini" }, "Nada medido ainda: o piloto real não foi executado. Até lá, o custo vem da tabela de preços e a refação é hipótese.")),
    h("div", { class: "cartao" }, h("div", { class: "form" }, campos,
      h("button", { class: "botao principal pequeno", onclick: async () => {
        try { ULTIMA_SIM = await api("/api/lab/simular", { method: "POST", body: Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.value])) }); carregar(); }
        catch (e) { avisar(e.message); }
      } }, "Simular"))),
    r ? h("div", { style: "margin-top:14px" },
      h("p", { class: "mini" }, `Custo do vídeo: ${r.anuncio.fonte_video}. Custo da voz: ${r.anuncio.fonte_voz}. Refação: ${r.entrada.taxa_refacao}.`),
      h("dl", { class: "kpis" }, kpi("Anúncio que deu certo", `${usd(r.anuncio.sucesso_usd)} · ${brl(r.anuncio.sucesso_brl)}`),
        kpi("Cenas de IA / gerado", `${r.anuncio.cenas_ia} cenas · ${r.anuncio.gerado_s} s`),
        kpi("Receita líquida/cliente", brl(r.receita_liquida_cliente_brl)), kpi("Margem (uso médio)", brl(r.margem_uso_medio_brl)),
        kpi("Margem (uso máximo)", brl(r.margem_uso_maximo_brl)), kpi("Máx. vídeos sustentáveis", String(r.max_videos_sustentaveis)),
        kpi("Preço de equilíbrio (máx.)", r.preco_equilibrio_uso_maximo_brl === "inviável" ? "inviável" : brl(r.preco_equilibrio_uso_maximo_brl)),
        kpi("Preço de equilíbrio (médio)", r.preco_equilibrio_uso_medio_brl === "inviável" ? "inviável" : brl(r.preco_equilibrio_uso_medio_brl))),
      h("div", { class: "colunas" },
        tabela(["Aumento do provedor", "Margem uso médio", "Margem uso máximo"], r.sensibilidade.map((s) => h("tr", {}, h("td", {}, `+${s.aumento_pct}%`),
          h("td", { class: "n" }, brl(s.margem_uso_medio_brl)), h("td", { class: "n" }, brl(s.margem_uso_maximo_brl))))),
        tabela(["Clientes", "Anúncios/mês", "Provedor", "Hospedagem", "Contribuição", "Margem", "Núcleos CPU"], r.cenarios.map((c) => h("tr", {},
          h("td", { class: "n" }, c.clientes.toLocaleString("pt-BR")), h("td", { class: "n" }, c.anuncios_mes.toLocaleString("pt-BR")),
          h("td", { class: "n" }, brl(c.provedor_brl)), h("td", { class: "n" }, brl(c.hospedagem_brl)), h("td", { class: "n" }, brl(c.contribuicao_brl)),
          h("td", { class: "n" }, c.margem_pct + "%"), h("td", { class: "n" }, String(c.nucleos_cpu)))))),
      h("p", { class: "mini" }, r.aviso + " " + r.promocao)) : h("p", { class: "suave" }, "Carregue um plano ou ajuste as premissas e clique em Simular."));
}

// ── F. clientes simulados, pedidos e o razão ──────────────────────────────────────────────
function secClientes() {
  const f = D.financeiro;
  const nome = h("input", { type: "text", placeholder: "Nome do cliente simulado", "aria-label": "Nome do cliente simulado" });
  return h("section", { id: "clientes" }, h("h2", {}, "Clientes, pedidos e razão", h("small", {}, "pagamentos simulados; franquia, reservas e gastos no razão")),
    h("div", { class: "linha-botoes", style: "margin-bottom:10px" }, nome,
      h("button", { class: "botao pequeno", onclick: () => acao(() => api("/api/lab/clientes", { method: "POST", body: { nome: nome.value || "Cliente simulado" } }), "Cliente criado.") }, "Criar cliente")),
    tabela(["Cliente", "Plano", "Vídeos", "Pago (simulado)", "Reservado", "Gasto simulado", "Gasto real", ""], f.clientes.map((c) => {
      const sel = h("select", { "aria-label": "Plano" }, D.planos.map((p) => h("option", { value: p.id }, p.nome)));
      return h("tr", {}, h("td", {}, h("strong", {}, c.nome), h("div", { class: "mini" }, c.id), c.simulado ? h("span", { class: "etiqueta demo" }, "simulado") : h("span", { class: "etiqueta vivo" }, "laboratório")),
        h("td", {}, c.plano || "—", c.periodo_fim ? h("div", { class: "mini" }, "até " + quando(c.periodo_fim)) : ""),
        h("td", { class: "n" }, `${c.videos_usados} usados · ${c.videos_em_producao} em produção · ${c.videos_restantes} restantes de ${c.videos_total}`),
        h("td", { class: "n" }, brlC(c.pago_centavos)), h("td", { class: "n" }, usdM(c.reservado_micro)),
        h("td", { class: "n" }, usdM(c.gasto_simulado_micro)), h("td", { class: "n" }, usdM(c.gasto_real_micro)),
        h("td", {}, h("div", { class: "linha-botoes" }, sel,
          h("button", { class: "botao pequeno", onclick: () => acao(() => api(`/api/lab/clientes/${c.id}/pagamento`, { method: "POST", body: { plano: sel.value } }), "Pagamento simulado registrado.") }, "Pagar (simulado)"),
          h("button", { class: "botao pequeno", onclick: () => acao(async () => { await api(`/api/lab/clientes/${c.id}/entrar`, { method: "POST" }); window.open("/", "_blank"); }, "Abrindo a área do cliente.") }, "Entrar como"))));
    })),
    h("h3", { style: "margin-top:18px" }, "Pedidos e gastos (razão)"),
    tabela(["Quando", "Cliente", "Estado", "Orçamento", "Gasto", "Detalhe"], f.pedidos.map((p) => h("tr", {},
      h("td", {}, quando(p.criado)), h("td", {}, p.cliente_nome), h("td", {}, h("span", { class: "etiqueta " + (p.estado === "entregue" ? "ok" : p.estado === "falhou" ? "erro" : "vivo") }, p.estado),
        p.simulado ? h("span", { class: "etiqueta demo", style: "margin-left:4px" }, "simulado") : "", p.motivo ? h("div", { class: "mini" }, p.motivo) : ""),
      h("td", { class: "n" }, usdM(p.orcamento_micro)), h("td", { class: "n" }, usdM(p.gasto_micro)),
      h("td", {}, h("details", {}, h("summary", { class: "mini" }, `${p.gastos.length} lançamentos`), h("ul", { class: "mini" }, p.gastos.map((g) =>
        h("li", {}, `${g.etapa} · ${g.provedor} · ${g.modelo} · ${usdM(g.usd_micro, 5)} (${g.origem}${g.simulado ? ", simulado" : ""}${g.acima_do_orcamento ? ", ACIMA DO ORÇAMENTO" : ""})`)))))))));
}

// ── piloto (preparado e travado) ──────────────────────────────────────────────────────────
function secPiloto() {
  const p = D.piloto, e = p.estimativa;
  let foto = "";
  const arquivo = h("input", { type: "file", accept: "image/*", onchange: async (ev) => {
    const fd = new FormData(); fd.append("file", ev.target.files[0]);
    const r = await fetch("/api/c/envio", { method: "POST", body: fd }); const d = await r.json().catch(() => ({}));
    if (r.ok) { foto = d.url; avisar("Foto enviada."); } else avisar((d.error && d.error.message) || "Falhou.");
  } });
  let embalagem = "";
  const arqEmb = h("input", { type: "file", accept: "image/*", onchange: async (ev) => {
    const fd = new FormData(); fd.append("file", ev.target.files[0]);
    const r = await fetch("/api/c/envio", { method: "POST", body: fd }); const d = await r.json().catch(() => ({}));
    if (r.ok) { embalagem = d.url; avisar("Embalagem enviada."); } else avisar((d.error && d.error.message) || "Falhou.");
  } });
  const fase = h("select", { "aria-label": "Fase do piloto" }, h("option", { value: "1" }, "Fase 1 (720p)"), h("option", { value: "2" }, "Fase 2 (1080p nativo)"));
  const conf = h("input", { type: "text", placeholder: `digite ${e.teto_brl}`, "aria-label": "Confirmação do teto do piloto em reais" });
  const voz = h("select", { "aria-label": "Voz do piloto" }, p.vozes.map((v) => h("option", { value: v }, v)));
  const modo = h("select", { "aria-label": "Modo do piloto" }, p.modos.map((m) => h("option", { value: m }, (D.modos.find((x) => x.id === m) || {}).nome || m)));
  return h("section", { id: "piloto" }, h("h2", {}, "Piloto pago (preparado e travado)", h("small", {}, `esperado ${usd(e.esperado_usd)} ≈ R$ ${e.esperado_brl} · pior caso ${usd(e.total_usd)} + folga = ${usd(e.teto_usd)} ≈ R$ ${e.teto_brl} · ${e.anuncios} anúncios`)),
    h("div", { class: "colunas" },
      h("div", { class: "cartao" }, h("h3", {}, "Custo previsto"), tabela(["Item", "Modelo", "US$"], e.itens.map((i) => h("tr", {}, h("td", {}, i.tipo, h("div", { class: "mini" }, i.detalhe)),
        h("td", {}, i.modelo), h("td", { class: "n" }, usd(i.usd))))),
        h("p", { class: "mini", style: "margin-top:8px" }, `Cotação ${e.cotacao} + IOF ${(Number(e.iof) * 100).toFixed(1)}%. Depósito mínimo: US$ ${e.deposito_minimo_usd} ≈ R$ ${e.deposito_minimo_brl} (${e.deposito_fonte})`)),
      h("div", { class: "cartao" }, h("h3", {}, "Travas"), h("ul", { class: "travas" }, p.travas.map((t) => h("li", { class: t.ok ? "ok" : "nao" }, (t.ok ? "✓ " : "✗ ") + t.trava, t.detalhe ? h("div", { class: "mini" }, t.detalhe) : ""))),
        h("h3", {}, "Sequência"), h("ol", { class: "mini" }, p.sequencia.map((s) => h("li", {}, s))),
        h("h3", {}, "Perguntas que o piloto responde"), h("ul", { class: "mini" }, p.perguntas.map((s) => h("li", {}, s))))),
    h("div", { class: "cartao linha-botoes", style: "margin-top:12px" }, h("label", { class: "mini" }, "Foto do produto ", arquivo),
      h("label", { class: "mini" }, "Embalagem (POV Unboxing) ", arqEmb), modo, fase, voz, conf,
      h("button", { class: "botao principal pequeno", disabled: !p.liberado, onclick: () => acao(() => api("/api/lab/piloto/executar", { method: "POST", body: { foto, embalagem, modo: modo.value, fase: fase.value, voz: voz.value, confirmacao: conf.value } }), "Rodada iniciada.") },
        p.liberado ? "Executar a rodada" : "Travado")),
    secPilotoModa(p, () => foto),
    secOrcamentos(p.orcamentos || []));
}

// Etapa B (Moda): um anúncio de 10 s por estilo, confirmação e orçamento próprios; só depois de um 720p aprovado.
function secPilotoModa(p, foto) {
  const m = p.moda; if (!m) return "";
  const estilo = h("select", { "aria-label": "Estilo da Moda" }, m.estilos.map((x) => h("option", { value: x }, x)));
  const quem = h("select", { "aria-label": "Quem veste" }, h("option", { value: "mulher" }, "mulher"), h("option", { value: "homem" }, "homem"));
  const conf = h("input", { type: "text", placeholder: `digite ${m.teto_brl}`, "aria-label": "Confirmação do teto da Moda em reais" });
  return h("div", { class: "cartao", style: "margin-top:12px" },
    h("h3", {}, "Etapa B · Moda", h("small", {}, ` ${m.anuncios} anúncios · esperado ${usd(m.esperado_usd)} · teto ${usd(m.teto_usd)} ≈ R$ ${m.teto_brl}`)),
    h("p", { class: "mini" }, m.detalhe + ". Use uma foto de peça de roupa (a mesma foto do produto acima)."),
    h("div", { class: "linha-botoes" }, estilo, quem, conf,
      h("button", { class: "botao pequeno", disabled: !p.liberado, onclick: () => acao(() => api("/api/lab/piloto/executar", { method: "POST", body: { foto: foto(), modo: "moda", estilo_moda: estilo.value, pessoa_moda: quem.value, confirmacao: conf.value } }), "Anúncio de Moda iniciado.") },
        p.liberado ? "Executar 1 estilo" : "Travado")));
}

// Três orçamentos para o fundador escolher: depósito (fica como saldo) separado do consumo previsto.
function secOrcamentos(os) {
  if (!os.length) return "";
  return h("div", { class: "cartao", style: "margin-top:12px" }, h("h3", {}, "Orçamentos do piloto (escolha do fundador)"),
    tabela(["Orçamento", "Anúncios", "Moda", "1080p", "Esperado", "Teto", "Depósito fal", "Incerteza"], os.map((o) => h("tr", {},
      h("td", {}, o.nome, h("div", { class: "mini" }, o.perguntas.join(" · "))), h("td", { class: "n" }, String(o.anuncios)),
      h("td", { class: "n" }, String(o.anuncios_moda)), h("td", {}, o.tem_1080p ? "sim" : "não"),
      h("td", { class: "n" }, `${usd(o.esperado_usd)} ≈ R$ ${o.esperado_brl}`), h("td", { class: "n" }, `${usd(o.teto_usd)} ≈ R$ ${o.teto_brl}`),
      h("td", { class: "n" }, `US$ ${o.deposito_usd} ≈ R$ ${o.deposito_brl}`), h("td", { class: "mini" }, o.incerteza)))),
    h("p", { class: "mini" }, "O depósito é a recarga mínima do fal: o que não for consumido fica como saldo. Nenhum orçamento foi executado."));
}

carregar().catch((e) => { tela.replaceChildren(h("div", { class: "msg erro" }, e.message)); });
