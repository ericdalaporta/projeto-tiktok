/* TikTok Shop Studio — vídeos verticais de venda a partir de um produto (tiktok_shop.py).
   Produto → como produzir (provedor e modelo de cada etapa) → variações (uma estratégia de venda cada) → roteiro, cenas,
   narração e legendas → montagem em 9:16 neste computador → prévia e MP4.
   Cada pedaço pode ser editado ou refeito sozinho. Antes de qualquer etapa paga ou sem preço informado, a tela mostra a
   estimativa e só segue com a sua confirmação (o servidor também recusa sem ela). Endereço: /studio/tiktok-shop?p=<id> */
(function () {
  "use strict";
  var OH = window.OH, pt = OH.pt, esc = OH.esc;
  function L(a, b) { return pt ? a : b; }
  OH.title("TikTok Shop Studio");
  OH.mountHeader("shop");
  var main = document.getElementById("conteudo");
  var $ = function (id) { return document.getElementById(id); };
  var API = "/studio/api/shop";
  var S = { opts: null, list: [], p: null, sel: null, timer: null };
  var KIND_ORDER = ["local", "free", "preview", "quota", "paid", "unknown"];
  var KIND_NAME = { local: L("Neste computador", "On this computer"), free: L("Grátis", "Free"), preview: L("Grátis durante a prévia", "Free during preview"),
    quota: L("Grátis com limite", "Free with a limit"), paid: L("Pago", "Paid"), unknown: L("Preço não informado", "No price given") };

  main.innerHTML =
    '<div class="oh-section-head" style="margin-bottom:4px"><h1 style="flex:1">TikTok Shop Studio</h1>' +
    '<label class="oh-sr" for="proj">' + L("Produto", "Product") + '</label><select id="proj" class="oh-select" style="width:auto;min-width:220px"></select>' +
    '<button type="button" class="oh-btn" id="newp">' + OH.icon("plus") + L("Novo produto", "New product") + "</button></div>" +
    '<p class="oh-muted">' + L("Vídeos verticais de venda a partir do seu produto: roteiro, cenas, narração, legendas e montagem em 9:16. Você escolhe o provedor de cada etapa e vê o custo antes de gerar.",
      "Vertical sales videos from your product: script, scenes, narration, captions and a 9:16 edit. You pick the provider of each step and see the cost before generating.") + "</p>" +
    '<div id="warn"></div><div id="work"></div>' +
    '<dialog class="oh-dialog" id="ask" aria-labelledby="ask-h"></dialog>';

  // ── dados ────────────────────────────────────────────────────────────────────────────
  function api(url, json, method) { return OH.api(API + url, json === undefined ? (method ? { method: method } : undefined) : { json: json, method: method || "POST" }); }
  function loadList() { return api("/projects").then(function (d) { S.list = d.projects; renderPicker(); }); }
  function open(id) {
    return api("/projects/" + id).then(function (p) {
      S.p = p; history.replaceState(null, "", "/studio/tiktok-shop?p=" + p.id);
      if (!S.sel || !p.variants.some(function (v) { return v.id === S.sel; })) S.sel = p.variants.length ? p.variants[0].id : null;
      renderAll(); watch();
    });
  }
  function update(p) { S.p = p; renderVariants(); lock(); watch(); }
  function fail(e, where) {
    var box = where || $("msg");
    if (box) box.innerHTML = '<div class="oh-note oh-note--err" role="alert">' + OH.icon("error") + "<div>" + esc(OH.errText(e.message)) + "</div></div>";
    else OH.announce(OH.errText(e.message), true);
  }
  function running() { return !!(S.p && S.p.job && S.p.job.running); }

  // ── projetos ─────────────────────────────────────────────────────────────────────────
  function renderPicker() {
    $("proj").innerHTML = (S.list.length ? "" : '<option value="">' + L("Nenhum produto ainda", "No product yet") + "</option>") +
      S.list.map(function (p) { return '<option value="' + p.id + '"' + (S.p && S.p.id === p.id ? " selected" : "") + ">" + esc(p.name || L("Produto sem nome", "Unnamed product")) + " (" + p.videos + " " + L("vídeos", "videos") + ")</option>"; }).join("");
  }
  $("proj").onchange = function () { if (this.value) open(this.value); };
  $("newp").onclick = function () {
    api("/projects", { product: { name: "" } }).then(function (p) { S.sel = null; return loadList().then(function () { return open(p.id); }); })
      .then(function () { $("p-name").focus(); }).catch(fail);
  };

  // ── tela ─────────────────────────────────────────────────────────────────────────────
  function renderAll() {
    var p = S.p, pr = p.product, st = p.settings;
    $("work").innerHTML =
      '<section class="oh-panel oh-shop-sec" aria-labelledby="h1"><h2 id="h1"><span class="oh-shop-n">1</span>' + L("Produto", "Product") + "</h2>" +
      '<div class="oh-shop-form">' +
      field("p-name", L("Nome do produto", "Product name"), '<input id="p-name" class="oh-input" maxlength="120" value="' + esc(pr.name) + '">') +
      field("p-offer", L("Oferta ou preço (opcional)", "Offer or price (optional)"), '<input id="p-offer" class="oh-input" maxlength="200" placeholder="' + L("Ex.: frete grátis hoje", "E.g. free shipping today") + '" value="' + esc(pr.offer) + '">') +
      field("p-desc", L("Descrição e diferenciais", "Description and selling points"), '<textarea id="p-desc" class="oh-textarea" rows="4" maxlength="3000" placeholder="' + L("Um diferencial por frase. O roteiro só usa o que estiver aqui.", "One selling point per sentence. The script only uses what is here.") + '">' + esc(pr.description) + "</textarea>", true) +
      field("p-aud", L("Público-alvo", "Target audience"), '<input id="p-aud" class="oh-input" maxlength="300" placeholder="' + L("Ex.: mães que trabalham fora", "E.g. busy working parents") + '" value="' + esc(pr.audience) + '">', true) +
      "</div>" +
      '<div class="oh-label" style="margin-top:12px">' + L("Fotos do produto", "Product photos") + ' <span class="oh-muted oh-small">' + L("(até 8; usadas nas cenas e como referência para a IA)", "(up to 8; used in scenes and as a reference for AI)") + "</span></div>" +
      '<div class="oh-shop-photos" id="photos"></div>' +
      "</section>" +
      '<section class="oh-panel oh-shop-sec" aria-labelledby="h2"><h2 id="h2"><span class="oh-shop-n">2</span>' + L("Como produzir", "How to produce") + "</h2>" +
      '<p class="oh-muted oh-small">' + L("Escolha quem faz cada etapa. Opções “neste computador” e o roteiro pronto do app não cobram. Provedores novos entram pela ", "Choose who does each step. “On this computer” options and the app's ready-made script cost nothing. Add providers in ") + '<a href="/studio/integrations">' + L("Central de APIs", "Connections") + "</a>.</p>" +
      '<div class="oh-shop-form">' +
      pick("s-script", L("Roteiro", "Script"), S.opts.script_models, st.script_model) +
      field("s-visual", L("Visual das cenas", "Scene visuals"), '<select id="s-visual" class="oh-select">' +
        opt("product", L("Fotos do produto com movimento suave (grátis)", "Product photos with a slow zoom (free)"), st.visual) +
        opt("image", L("Imagens geradas por IA", "AI-generated pictures"), st.visual) + opt("video", L("Vídeos gerados por IA (a partir de uma imagem)", "AI-generated videos (from a picture)"), st.visual) + "</select>") +
      pick("s-image", L("Modelo de imagem", "Picture model"), S.opts.image_models, st.image_model, L("Nenhum (só fotos do produto)", "None (product photos only)")) +
      pick("s-video", L("Modelo de vídeo", "Video model"), S.opts.video_models, st.video_model, L("Nenhum (imagens com zoom suave, grátis)", "None (pictures with a slow zoom, free)")) +
      pick("s-voice", L("Narração", "Narration"), S.opts.voices, st.voice, L("Sem narração (só legendas)", "No narration (captions only)")) +
      field("s-dur", L("Duração e idioma", "Length and language"), '<div class="oh-row" style="gap:8px;flex-wrap:nowrap"><select id="s-dur" class="oh-select">' + [15, 30, 45, 60].map(function (d) { return opt(d, d + " s", st.duration); }).join("") + "</select>" +
        '<label class="oh-sr" for="s-lang">' + L("Idioma", "Language") + '</label><select id="s-lang" class="oh-select">' + opt("pt-BR", "Português (Brasil)", st.language) + opt("en-US", "English (US)", st.language) + opt("es", "Español", st.language) + "</select></div>") +
      "</div>" +
      '<div class="oh-row" style="margin-top:12px"><label class="oh-row" style="gap:8px;min-height:44px"><input type="checkbox" id="s-cap"' + (st.captions ? " checked" : "") + ' style="width:20px;height:20px">' + L("Legendas sincronizadas com a fala", "Captions synced to the speech") + "</label>" +
      '<label class="oh-row" style="gap:8px;min-height:44px"><input type="checkbox" id="s-head"' + (st.headline ? " checked" : "") + ' style="width:20px;height:20px">' + L("Títulos na tela", "On-screen headlines") + "</label></div>" +
      "</section>" +
      '<section class="oh-panel oh-shop-sec" aria-labelledby="h3"><h2 id="h3"><span class="oh-shop-n">3</span>' + L("Variações e vídeos", "Variations and videos") + "</h2>" +
      '<fieldset class="oh-shop-strats"><legend class="oh-label">' + L("Estratégias de venda (uma variação por estratégia)", "Sales strategies (one variation each)") + "</legend>" +
      S.opts.strategies.map(function (s) { return '<label class="oh-chip"><input type="checkbox" value="' + s.id + '"><span>' + esc(pt ? s.pt : s.en) + "</span></label>"; }).join("") + "</fieldset>" +
      '<div class="oh-row" style="margin-top:12px"><button type="button" class="oh-btn" id="addv">' + OH.icon("plus") + L("Criar variações", "Create variations") + "</button>" +
      '<button type="button" class="oh-btn oh-btn--primary" id="runall">' + OH.icon("sparkles") + L("Produzir todas", "Produce all") + "</button></div>" +
      '<div id="msg" aria-live="polite"></div><div id="job" aria-live="polite"></div><div id="vars"></div></section>';
    renderPhotos(); wireProduct(); wireSettings(); renderVariants(); lock();
  }
  function field(id, label, control, wide) { return '<div class="oh-field' + (wide ? " oh-shop-wide" : "") + '"><label class="oh-label" for="' + id + '">' + label + "</label>" + control + "</div>"; }
  function opt(v, text, cur) { return '<option value="' + esc(String(v)) + '"' + (String(v) === String(cur) ? " selected" : "") + ">" + esc(text) + "</option>"; }
  function optText(m) {
    var price = m.price ? " — " + OH.priceText(m.price) : "";
    return m.label + (m.provider ? " · " + m.provider : "") + price + (m.ready ? "" : L(" (conecte na Central de APIs)", " (connect in Connections)")) + (/needs setup/i.test(m.price || "") ? L(" (prepare em Criar imagem)", " (set up in Create a picture)") : "");
  }
  function pick(id, label, list, cur, none) {
    var groups = {};
    list.forEach(function (m) { (groups[m.kind] = groups[m.kind] || []).push(m); });
    var html = (none !== undefined ? opt("", none, cur) : "") + KIND_ORDER.filter(function (k) { return groups[k]; }).map(function (k) {
      return '<optgroup label="' + esc(KIND_NAME[k]) + '">' + groups[k].slice(0, 400).map(function (m) {
        return '<option value="' + esc(m.id) + '"' + (m.id === cur ? " selected" : "") + (m.ready || m.id === cur ? "" : " disabled") + ">" + esc(optText(m)) + "</option>";
      }).join("") + "</optgroup>";
    }).join("");
    return field(id, label, '<select id="' + id + '" class="oh-select">' + html + '</select><span class="oh-shop-cost" id="' + id + '-cost"></span>');
  }
  function costOf(id, list) {
    var m = list.filter(function (x) { return x.id === $(id).value; })[0];
    var price = m && m.price && ["paid", "quota", "unknown"].indexOf(m.kind) >= 0 ? ' <span class="oh-muted oh-small">' + esc(OH.priceText(m.price)) + "</span>" : "";
    $(id + "-cost").innerHTML = m ? OH.costTag(m.kind) + price : OH.costTag("local", L("Sem custo", "No cost"));
  }

  function renderPhotos() {
    var imgs = S.p.product.images;
    $("photos").innerHTML = imgs.map(function (u, i) {
      return '<figure class="oh-shop-photo"><img src="' + esc(u) + '" alt="' + L("Foto ", "Photo ") + (i + 1) + '"><figcaption>' + (i + 1) +
        '<button type="button" class="oh-btn oh-btn--ghost oh-btn--sm" data-rm="' + i + '" aria-label="' + L("Remover foto ", "Remove photo ") + (i + 1) + '">' + OH.icon("trash") + "</button></figcaption></figure>";
    }).join("") + (imgs.length < 8 ? '<label class="oh-shop-add">' + OH.icon("plus") + "<span>" + L("Adicionar fotos", "Add photos") + '</span><input type="file" id="pfile" accept="image/*" multiple class="oh-sr"></label>' : "");
    $("photos").querySelectorAll("[data-rm]").forEach(function (b) {
      b.onclick = function () { var list = imgs.slice(); list.splice(+b.dataset.rm, 1); saveProject({ product: { images: list } }).then(renderPhotos); };
    });
    var input = $("pfile");
    if (input) input.onchange = function () {
      var files = Array.prototype.slice.call(input.files, 0, 8 - imgs.length);
      $("msg").innerHTML = '<p class="oh-muted">' + L("Enviando fotos…", "Uploading photos…") + "</p>";
      Promise.all(files.map(upload)).then(function (urls) {
        $("msg").innerHTML = "";
        return saveProject({ product: { images: imgs.concat(urls) } });
      }).then(renderPhotos).catch(fail);
    };
  }
  function upload(file) {
    var fd = new FormData(); fd.append("file", file);
    return OH.api("/studio/api/uploads", { method: "POST", body: fd }).then(function (d) { return d.url; });
  }
  function saveProject(body) {
    return api("/projects/" + S.p.id, body, "PATCH").then(function (p) { S.p = p; renderVariants(); lock(); loadList(); return p; }).catch(function (e) { fail(e); throw e; });
  }
  function wireProduct() {
    [["p-name", "name"], ["p-offer", "offer"], ["p-desc", "description"], ["p-aud", "audience"]].forEach(function (f) {
      $(f[0]).addEventListener("change", function () { var o = {}; o[f[1]] = this.value; saveProject({ product: o }); });
    });
  }
  function wireSettings() {
    var lists = { "s-script": S.opts.script_models, "s-image": S.opts.image_models, "s-video": S.opts.video_models, "s-voice": S.opts.voices };
    var keys = { "s-script": "script_model", "s-image": "image_model", "s-video": "video_model", "s-voice": "voice", "s-visual": "visual", "s-dur": "duration", "s-lang": "language" };
    Object.keys(keys).forEach(function (id) {
      if (lists[id]) costOf(id, lists[id]);
      $(id).addEventListener("change", function () {
        if (lists[id]) costOf(id, lists[id]);
        var o = {}; o[keys[id]] = id === "s-dur" ? +this.value : this.value;
        saveProject({ settings: o });
      });
    });
    $("s-cap").onchange = function () { saveProject({ settings: { captions: this.checked } }); };
    $("s-head").onchange = function () { saveProject({ settings: { headline: this.checked } }); };
    $("addv").onclick = function () {
      var picked = Array.prototype.map.call(document.querySelectorAll(".oh-shop-strats input:checked"), function (c) { return c.value; });
      if (!picked.length) return fail(new Error(L("Marque pelo menos uma estratégia.", "Tick at least one strategy.")));
      api("/projects/" + S.p.id + "/variants", { strategies: picked }).then(function (p) {
        document.querySelectorAll(".oh-shop-strats input").forEach(function (c) { c.checked = false; });
        S.sel = p.variants[p.variants.length - picked.length].id; $("msg").innerHTML = ""; update(p); loadList();
      }).catch(fail);
    };
    $("runall").onclick = function () {
      if (!S.p.variants.length) return fail(new Error(L("Crie pelo menos uma variação: marque estratégias e use “Criar variações”.", "Create a variation first: tick strategies and use “Create variations”.")));
      produce("all", this);
    };
  }

  // ── estimativa, confirmação e execução ───────────────────────────────────────────────
  function produce(tasks, opener) {
    $("msg").innerHTML = "";
    return api("/projects/" + S.p.id + "/plan", { tasks: tasks }).then(function (plan) {
      if (!plan.needs_confirmation) return go(tasks, plan, false);
      confirmPlan(tasks, plan, opener);
    }).catch(function (e) { fail(e); });
  }
  function go(tasks, plan, confirmed) {
    return api("/projects/" + S.p.id + "/run", { tasks: tasks, confirmed: confirmed, max_usd: plan.usd, unknown: plan.unknown })
      .then(update).catch(function (e) { fail(e); });
  }
  function confirmPlan(tasks, plan, opener) {
    var dlg = $("ask"), total = plan.usd > 0 ? OH.money(plan.usd) : null;
    var rows = plan.items.map(function (i) {
      var cost = i.usd === null ? L("sem preço informado", "no price given") : i.usd > 0 ? "≈ " + OH.money(i.usd) : esc(KIND_NAME[i.kind] || "");
      return "<tr><td>" + esc(variantName(i.variant)) + " · " + esc(i.label) + '</td><td>' + esc(i.model ? i.model + (i.provider ? " · " + i.provider : "") : "—") + "</td><td>" + OH.costTag(i.kind, cost) + "</td></tr>";
    }).join("");
    dlg.innerHTML = '<div class="oh-dialog-head"><h2 id="ask-h">' + (plan.usd > 0 ? L("Esta produção é paga", "This production is paid") : L("Confirme antes de produzir", "Confirm before producing")) + "</h2>" +
      '<button type="button" class="oh-btn oh-btn--ghost oh-btn--sm" data-oh-close aria-label="' + L("Fechar", "Close") + '">' + OH.icon("close") + "</button></div>" +
      '<div class="oh-dialog-body"><div class="oh-shop-plan"><table><thead><tr><th>' + L("Etapa", "Step") + "</th><th>" + L("Quem faz", "Who") + "</th><th>" + L("Custo", "Cost") + "</th></tr></thead><tbody>" + rows + "</tbody></table></div>" +
      '<dl class="oh-summary" style="margin-top:12px"><dt>' + L("Total estimado", "Estimated total") + "</dt><dd><strong>" + (total || OH.money(0)) + "</strong>" +
      (plan.unknown ? '<span class="oh-muted"> + ' + plan.unknown + L(" etapa(s) sem preço informado — confira no site do provedor.", " step(s) with no price — check the provider's site.") + "</span>" : "") +
      (plan.quota ? '<span class="oh-muted"> ' + L("Etapas “grátis com limite” podem ser cobradas se passar do limite do provedor.", "“Free with a limit” steps may be charged past the provider's limit.") + "</span>" : "") +
      '</dd></dl><p class="oh-muted oh-small">' + L("É uma estimativa feita com os preços informados pelos provedores; a cobrança é feita por eles na sua conta.", "An estimate from the prices providers publish; they bill your account.") + "</p></div>" +
      '<div class="oh-dialog-foot"><button type="button" class="oh-btn" data-oh-close>' + L("Voltar sem produzir", "Go back without producing") + '</button><button type="button" class="oh-btn oh-btn--primary" id="ask-go">' +
      (total ? L("Produzir e pagar ≈ ", "Produce and pay ≈ ") + total : L("Produzir", "Produce")) + "</button></div>";
    $("ask-go").onclick = function () { dlg.close("ok"); go(tasks, plan, true); };
    OH.openDialog(dlg, opener);
  }
  function variantName(id) {
    var v = (S.p.variants.filter(function (x) { return x.id === id; })[0]) || {};
    var s = S.opts.strategies.filter(function (x) { return x.id === v.strategy; })[0];
    return v.title || (s ? (pt ? s.pt : s.en) : L("Variação", "Variation"));
  }

  // ── andamento ────────────────────────────────────────────────────────────────────────
  function watch() {
    clearTimeout(S.timer);
    var j = S.p.job || {};
    $("job").innerHTML = j.running
      ? '<div class="oh-note oh-note--info">' + OH.icon("clock") + '<div style="flex:1"><strong>' + L("Produzindo… ", "Producing… ") + (j.done || 0) + "/" + (j.total || "?") + "</strong>" + esc(j.label || "") +
        '<progress max="' + (j.total || 1) + '" value="' + (j.done || 0) + '" style="width:100%;margin-top:8px"></progress></div>' +
        '<button type="button" class="oh-btn oh-btn--sm" id="stop">' + L("Parar", "Stop") + "</button></div>"
      : j.error ? '<div class="oh-note oh-note--warn">' + OH.icon("warn") + "<div>" + esc(OH.errText(j.error)) + "</div></div>" : "";
    if ($("stop")) $("stop").onclick = function () { this.disabled = true; api("/projects/" + S.p.id + "/stop", {}); };
    if (j.running) S.timer = setTimeout(function () {
      api("/projects/" + S.p.id).then(function (p) {
        var was = S.p.job && S.p.job.done;
        S.p = p;
        if (!p.job.running || p.job.done !== was) { renderVariants(); lock(); }
        watch();
        if (!p.job.running) { loadList(); OH.announce(L("Produção terminada.", "Production finished.")); }
      }).catch(function () { S.timer = setTimeout(watch, 4000); });
    }, 2000);
  }
  function lock() {
    var on = running();
    ["work"].forEach(function (id) {
      $(id).querySelectorAll("input, textarea, select, button").forEach(function (el) { if (el.id !== "stop") el.disabled = on; });
    });
  }

  // ── variações ────────────────────────────────────────────────────────────────────────
  function renderVariants() {
    var p = S.p, box = $("vars");
    if (!box) return;
    if (!p.variants.length) { box.innerHTML = '<p class="oh-muted" style="margin-top:16px">' + L("Nenhuma variação ainda. Marque uma ou mais estratégias e use “Criar variações”.", "No variations yet. Tick one or more strategies and use “Create variations”.") + "</p>"; return; }
    box.innerHTML = '<div class="oh-tabs" role="tablist" aria-label="' + L("Variações", "Variations") + '" style="margin-top:20px">' + p.variants.map(function (v, i) {
      var on = v.id === S.sel;
      return '<button role="tab" id="vt-' + v.id + '" aria-controls="vp" aria-selected="' + on + '" tabindex="' + (on ? 0 : -1) + '" data-v="' + v.id + '">' +
        OH.icon(v.render ? (v.fresh ? "check" : "refresh") : "video") + (i + 1) + ". " + esc(variantName(v.id)) + "</button>";
    }).join("") + '</div><div role="tabpanel" id="vp" aria-labelledby="vt-' + S.sel + '"></div>';
    var tabs = Array.prototype.slice.call(box.querySelectorAll('[role="tab"]'));
    tabs.forEach(function (t, i) {
      t.onclick = function () { S.sel = t.dataset.v; renderVariants(); lock(); };
      t.onkeydown = function (e) {
        var to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
        if (to === undefined) return;
        e.preventDefault(); S.sel = tabs[(to + tabs.length) % tabs.length].dataset.v; renderVariants(); lock(); $("vt-" + S.sel).focus();
      };
    });
    renderVariant(p.variants.filter(function (v) { return v.id === S.sel; })[0] || p.variants[0]);
  }

  function mediaOf(scene) {
    var imgs = S.p.product.images;
    if (scene.source === "upload" && scene.upload) return scene.upload;
    if (scene.source === "video" && scene.video) return { url: scene.video.url, kind: "video" };
    if (scene.source === "image" && scene.image) return { url: scene.image.url, kind: "image" };
    if (scene.source === "product" && imgs.length) return { url: imgs[scene.product_index % imgs.length], kind: "image" };
    if (scene.image) return { url: scene.image.url, kind: "image", old: true };
    return null;
  }
  var NEED = { image: L("imagem", "picture"), video: L("vídeo", "video"), audio: L("narração", "narration") };

  function renderVariant(v) {
    var r = v.render, st = S.p.settings, imgs = S.p.product.images;
    var preview = r
      ? '<video class="oh-shop-video" controls playsinline preload="metadata" src="' + esc(r.url) + '"></video>' +
        (v.fresh ? "" : '<div class="oh-note oh-note--warn" style="margin-top:8px">' + OH.icon("warn") + "<div>" + L("O roteiro ou as cenas mudaram depois desta montagem.", "The script or scenes changed after this edit.") + "</div></div>") +
        '<div class="oh-row" style="margin-top:8px"><a class="oh-btn oh-btn--primary" href="' + esc(r.url) + '" download="' + esc((S.p.product.name || "video") + " - " + variantName(v.id)) + '.mp4">' + OH.icon("download") + L("Baixar MP4", "Download MP4") + "</a>" +
        '<a class="oh-btn" href="' + API + "/projects/" + S.p.id + "/variants/" + v.id + '/captions.srt">' + OH.icon("download") + L("Legendas (.srt)", "Captions (.srt)") + "</a></div>" +
        '<p class="oh-muted oh-small">' + Math.round(r.secs) + " s · 1080×1920 · " + (r.burned ? L("legendas no vídeo", "captions in the video") : L("legendas só no arquivo .srt (este ffmpeg não grava legendas)", "captions only in the .srt file (this ffmpeg cannot burn them)")) + ' · <a href="/studio/library">' + L("também em Minhas criações", "also in My creations") + "</a></p>"
      : '<div class="oh-shop-video oh-shop-empty">' + OH.icon("video") + "<span>" + (v.scenes.length ? L("Ainda não montado", "Not put together yet") : L("Sem roteiro ainda", "No script yet")) + "</span></div>";
    var scenes = v.scenes.map(function (s, i) {
      var m = mediaOf(s), need = (v.needs[s.id] || []).map(function (k) { return NEED[k]; });
      var thumb = m ? (m.kind === "video" ? '<video src="' + esc(m.url) + '" muted playsinline preload="metadata"></video>' : '<img src="' + esc(m.url) + '" alt="">') : '<span class="oh-muted oh-small">' + L("sem imagem", "no picture") + "</span>";
      var srcOpts = imgs.map(function (_, k) { return opt("product:" + k, L("Foto do produto ", "Product photo ") + (k + 1), s.source === "product" ? "product:" + (s.product_index % imgs.length) : ""); }).join("") +
        opt("image", L("Imagem gerada por IA", "AI picture"), s.source) + opt("video", L("Vídeo gerado por IA", "AI video"), s.source) + (s.upload ? opt("upload", L("Arquivo enviado", "Uploaded file"), s.source) : "");
      var id = "sc-" + s.id;
      return '<li class="oh-shop-scene" data-s="' + s.id + '"><div class="oh-shop-thumb">' + thumb + '<span class="oh-shop-num">' + (i + 1) + "</span></div><div class=\"oh-shop-scene-body\">" +
        field(id + "-n", L("Fala (narração e legenda)", "Line (narration and caption)"), '<textarea id="' + id + '-n" class="oh-textarea" rows="2" maxlength="400" data-f="narration">' + esc(s.narration) + "</textarea>") +
        '<div class="oh-shop-two">' + field(id + "-c", L("Título na tela (opcional)", "On-screen headline (optional)"), '<input id="' + id + '-c" class="oh-input" maxlength="60" data-f="caption" value="' + esc(s.caption) + '">') +
        field(id + "-s", L("Visual", "Visual"), '<select id="' + id + '-s" class="oh-select" data-f="source">' + srcOpts + "</select>") + "</div>" +
        '<details class="oh-shop-more"><summary>' + L("Descrição da imagem para a IA", "Picture description for AI") + "</summary>" +
        '<label class="oh-sr" for="' + id + '-v">' + L("Descrição da imagem", "Picture description") + '</label><textarea id="' + id + '-v" class="oh-textarea" rows="2" maxlength="600" data-f="visual">' + esc(s.visual) + "</textarea></details>" +
        (s.audio && st.voice ? '<audio controls preload="none" src="' + esc(s.audio.url) + '" aria-label="' + L("Narração da cena ", "Scene narration ") + (i + 1) + '"></audio>' : "") +
        (need.length ? '<p class="oh-small"><span class="oh-tag oh-tag--setup">' + L("Falta: ", "Missing: ") + esc(need.join(", ")) + "</span></p>" : "") +
        (s.error ? '<p class="oh-error-text oh-small" role="alert">' + esc(OH.errText(s.error)) + "</p>" : "") +
        '<div class="oh-row oh-shop-acts">' +
        '<button type="button" class="oh-btn oh-btn--sm" data-step="image">' + OH.icon("image") + L("Gerar imagem", "Make picture") + "</button>" +
        '<button type="button" class="oh-btn oh-btn--sm" data-step="video">' + OH.icon("video") + L("Gerar vídeo", "Make video") + "</button>" +
        (st.voice ? '<button type="button" class="oh-btn oh-btn--sm" data-step="audio">' + OH.icon("mic") + L("Gerar narração", "Make narration") + "</button>" : "") +
        '<label class="oh-btn oh-btn--sm">' + OH.icon("reuse") + L("Substituir por arquivo", "Replace with a file") + '<input type="file" accept="image/*,video/*" class="oh-sr" data-up></label>' +
        '<button type="button" class="oh-btn oh-btn--ghost oh-btn--sm" data-move="-1" aria-label="' + L("Subir cena ", "Move scene up ") + (i + 1) + '"' + (i ? "" : " hidden") + ">↑</button>" +
        '<button type="button" class="oh-btn oh-btn--ghost oh-btn--sm" data-move="1" aria-label="' + L("Descer cena ", "Move scene down ") + (i + 1) + '"' + (i < v.scenes.length - 1 ? "" : " hidden") + ">↓</button>" +
        '<button type="button" class="oh-btn oh-btn--ghost oh-btn--sm" data-del aria-label="' + L("Remover cena ", "Remove scene ") + (i + 1) + '">' + OH.icon("trash") + "</button></div></div></li>";
    }).join("");
    $("vp").innerHTML =
      '<div class="oh-row" style="margin:16px 0 8px">' +
      '<button type="button" class="oh-btn oh-btn--primary" id="v-run">' + OH.icon("sparkles") + (v.scenes.length ? L("Produzir o que falta", "Produce what is missing") : L("Produzir esta variação", "Produce this variation")) + "</button>" +
      '<button type="button" class="oh-btn" id="v-script">' + OH.icon("refresh") + (v.scenes.length ? L("Novo roteiro", "New script") : L("Só o roteiro", "Script only")) + "</button>" +
      (v.scenes.length ? '<button type="button" class="oh-btn" id="v-render">' + OH.icon("layers") + L("Montar o vídeo", "Put the video together") + "</button>" : "") +
      '<button type="button" class="oh-btn oh-btn--ghost oh-btn--danger" id="v-del">' + OH.icon("trash") + L("Excluir variação", "Delete variation") + "</button></div>" +
      (v.error ? '<div class="oh-note oh-note--err" role="alert">' + OH.icon("error") + "<div>" + esc(OH.errText(v.error)) + "</div></div>" : "") +
      '<div class="oh-shop-var"><div class="oh-shop-left">' + preview +
      (v.scenes.length ? '<div class="oh-field" style="margin-top:12px"><label class="oh-label" for="v-post">' + L("Texto da publicação", "Post text") + '</label><textarea id="v-post" class="oh-textarea" rows="3" maxlength="600">' + esc(v.post_caption || "") + "</textarea>" +
        '<button type="button" class="oh-btn oh-btn--sm" id="v-copy" style="align-self:flex-start">' + OH.icon("reuse") + L("Copiar", "Copy") + "</button></div>" : "") +
      '</div><div class="oh-shop-right">' + (v.scenes.length ? '<div class="oh-field"><label class="oh-label" for="v-title">' + L("Nome da variação", "Variation name") + '</label><input id="v-title" class="oh-input" maxlength="80" value="' + esc(v.title || "") + '"></div>' +
        '<ol class="oh-shop-scenes">' + scenes + "</ol>" +
        '<button type="button" class="oh-btn oh-btn--sm" id="v-add"' + (v.scenes.length >= 12 ? " disabled" : "") + ">" + OH.icon("plus") + L("Adicionar cena", "Add scene") + "</button>"
        : '<p class="oh-muted">' + L("O roteiro é escrito na primeira produção. Você pode editar cada cena depois.", "The script is written on the first run. You can edit each scene afterwards.") + "</p>") + "</div></div>";
    wireVariant(v);
  }

  function scenesBody(v) {
    return v.scenes.map(function (s) {
      var li = document.querySelector('.oh-shop-scene[data-s="' + s.id + '"]'), o = { id: s.id };
      if (!li) return o;
      li.querySelectorAll("[data-f]").forEach(function (el) {
        if (el.dataset.f !== "source") { o[el.dataset.f] = el.value; return; }
        var val = el.value.split(":");
        o.source = val[0];
        if (val[0] === "product") o.product_index = +val[1];
      });
      return o;
    });
  }
  function saveVariant(v, body) {
    return api("/projects/" + S.p.id + "/variants/" + v.id, body, "PATCH").then(update).catch(function (e) { fail(e); });
  }
  function wireVariant(v) {
    var base = "/projects/" + S.p.id + "/variants/" + v.id;
    $("v-run").onclick = function () { produce([{ variant: v.id, step: "missing" }], this); };
    $("v-script").onclick = function () {
      if (v.scenes.length && !confirm(L("Escrever um roteiro novo substitui as cenas desta variação (imagens e narrações geradas continuam em Minhas criações). Continuar?", "A new script replaces this variation's scenes (generated pictures and narration stay in My creations). Continue?"))) return;
      produce([{ variant: v.id, step: "script" }], this);
    };
    if ($("v-render")) $("v-render").onclick = function () { produce([{ variant: v.id, step: "render" }], this); };
    $("v-del").onclick = function () {
      if (!confirm(L("Excluir esta variação? Os vídeos já montados continuam em Minhas criações.", "Delete this variation? Finished videos stay in My creations."))) return;
      api(base, undefined, "DELETE").then(function (p) { S.sel = null; S.p = p; if (p.variants.length) S.sel = p.variants[0].id; update(p); }).catch(fail);
    };
    if ($("v-title")) $("v-title").onchange = function () { saveVariant(v, { title: this.value }); };
    if ($("v-post")) $("v-post").onchange = function () { saveVariant(v, { post_caption: this.value }); };
    if ($("v-copy")) $("v-copy").onclick = function () {
      var t = $("v-post"); t.select();
      (navigator.clipboard ? navigator.clipboard.writeText(t.value) : Promise.reject()).catch(function () { document.execCommand("copy"); });
      OH.announce(L("Texto copiado.", "Text copied."));
    };
    if ($("v-add")) $("v-add").onclick = function () { saveVariant(v, { scenes: scenesBody(v).concat([{ narration: "", caption: "" }]) }); };
    document.querySelectorAll(".oh-shop-scene").forEach(function (li) {
      var sid = li.dataset.s;
      li.querySelectorAll("[data-f]").forEach(function (el) { el.addEventListener("change", function () { saveVariant(v, { scenes: scenesBody(v) }); }); });
      li.querySelectorAll("[data-step]").forEach(function (b) {
        b.onclick = function () {
          // o que está na tela vale: salva antes de gerar. A cena passa a usar o resultado só se a geração der certo
          // (o servidor troca o visual dela); se falhar, ela continua como estava.
          var body = scenesBody(v);
          saveVariant(v, { scenes: body }).then(function () { produce([{ variant: v.id, scene: sid, step: b.dataset.step }], b); });
        };
      });
      li.querySelector("[data-up]").onchange = function () {
        var f = this.files[0]; if (!f) return;
        upload(f).then(function (url) { return api(base + "/scenes/" + sid + "/media", { url: url }); }).then(update).catch(fail);
      };
      li.querySelector("[data-del]").onclick = function () { saveVariant(v, { scenes: scenesBody(v).filter(function (s) { return s.id !== sid; }) }); };
      li.querySelectorAll("[data-move]").forEach(function (b) {
        b.onclick = function () {
          var list = scenesBody(v), i = list.findIndex(function (s) { return s.id === sid; }), j = i + +b.dataset.move;
          var t = list[i]; list[i] = list[j]; list[j] = t;
          saveVariant(v, { scenes: list });
        };
      });
    });
  }

  // ── início ───────────────────────────────────────────────────────────────────────────
  Promise.all([api("/options"), loadList()]).then(function (r) {
    S.opts = r[0];
    if (!S.opts.ffmpeg) $("warn").innerHTML = '<div class="oh-note oh-note--warn">' + OH.icon("warn") + "<div><strong>" + L("Falta o ffmpeg", "ffmpeg is missing") + "</strong>" + L("Sem ele dá para criar roteiros, imagens e narrações, mas não montar o vídeo final.", "Without it you can make scripts, pictures and narration, but not the final video.") + "</div></div>";
    var want = new URLSearchParams(location.search).get("p");
    var id = want && S.list.some(function (p) { return p.id === want; }) ? want : S.list[0] && S.list[0].id;
    if (id) return open(id);
    return api("/projects", { product: { name: "" } }).then(function (p) { return loadList().then(function () { return open(p.id); }); });
  }).catch(function (e) { $("work").innerHTML = ""; fail(e, $("warn")); });
})();
