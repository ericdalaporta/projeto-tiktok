/* Criar uma imagem — o primeiro percurso para quem nunca usou IA.
   Regras: recomenda o Z-Image Turbo neste computador quando está pronto; se não está, explica o que falta e não troca
   sozinho para um modelo pago. Toda troca do computador para a nuvem pede decisão explícita. O custo mostrado é o do
   lugar realmente escolhido. Nada de saldo, tempo restante, progresso ou gratuidade inventados.
   Usa as rotas que já existiam: /studio/api/catalog, /local/models, /estimate, /generate/image e /providers. */
(function () {
  "use strict";
  var OH = window.OH, pt = OH.pt, esc = OH.esc;
  function L(a, b) { return pt ? a : b; }

  var RECOMMENDED = { key: "tongyimaizimageturbo", slug: "local/z-image-turbo" };
  var EXAMPLES = pt ? [
    "Uma praia tranquila ao entardecer, com coqueiros, areia clara e o mar calmo, em estilo de fotografia",
    "Um gato laranja dormindo em uma poltrona perto da janela, luz suave da manhã",
    "Uma xícara de café sobre uma mesa de madeira, com um caderno aberto, foto aconchegante",
    "Uma cidade pequena nas montanhas coberta de neve, à noite, com janelas iluminadas",
    "Ilustração colorida de um foguete subindo entre nuvens, estilo livro infantil"
  ] : [
    "A quiet beach at sunset, with palm trees, pale sand and a calm sea, photographic style",
    "An orange cat asleep on an armchair by the window, soft morning light",
    "A cup of coffee on a wooden table next to an open notebook, cozy photo",
    "A small mountain town covered in snow at night, with lit windows",
    "Colorful illustration of a rocket rising through clouds, children's book style"
  ];
  var RATIOS = [
    { v: "1:1", w: 18, h: 18, n: L("Quadrado", "Square"), d: L("posts e perfis", "posts and profiles") },
    { v: "9:16", w: 12, h: 20, n: L("Vertical", "Vertical"), d: L("tela do celular, stories", "phone screen, stories") },
    { v: "16:9", w: 22, h: 13, n: L("Horizontal", "Horizontal"), d: L("tela do computador, vídeo", "computer screen, video") }
  ];
  var KEY_DRAFT = "oh_img_draft", KEY_CHOICE = "oh_img_choice", KEY_OK_PAID = "oh_img_paid_ok";

  OH.title(L("Criar uma imagem", "Create a picture"));
  OH.mountHeader("image");
  var main = document.getElementById("conteudo");

  // ── estado ───────────────────────────────────────────────────────────────────────────
  var S = {
    models: [], ready: false, account: null, choice: null, local: {}, busy: false, estSeq: 0, estimate: null,
    draft: load(KEY_DRAFT) || { prompt: EXAMPLES[0], ratio: "1:1", n: 1, example: 0 }
  };
  var saved = load(KEY_CHOICE);
  S.choice = saved && saved.slug ? saved : RECOMMENDED;
  function load(k) { try { return JSON.parse(localStorage.getItem(k) || "null"); } catch (e) { return null; } }
  function save(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }

  // ── estrutura da tela ─────────────────────────────────────────────────────────────────
  main.innerHTML =
    '<form class="oh-create-form" id="form" novalidate>' +
    '<div><h1>' + L("Criar uma imagem", "Create a picture") + "</h1>" +
    '<p class="oh-muted" style="margin-top:4px">' + L("O exemplo abaixo pode ser editado à vontade.", "Edit the example as much as you like.") + "</p></div>" +

    '<div class="oh-field" id="f-prompt">' +
    '<label class="oh-label" for="prompt">' + L("Descreva a imagem", "Describe the picture") + "</label>" +
    '<textarea id="prompt" class="oh-textarea" aria-describedby="prompt-help prompt-err" maxlength="4000"></textarea>' +
    '<p class="oh-help" id="prompt-help">' + L("Diga o que aparece, o lugar, a luz e o estilo (foto, desenho, pintura).", "Say what appears, the place, the light and the style (photo, drawing, painting).") + "</p>" +
    '<p class="oh-error" id="prompt-err" role="alert"></p>' +
    '<div class="oh-row"><button type="button" class="oh-btn oh-btn--sm" id="another">' + OH.icon("refresh") + L("Outro exemplo", "Another example") + "</button>" +
    '<button type="button" class="oh-btn oh-btn--sm oh-btn--ghost" id="clearText">' + OH.icon("close") + L("Apagar o texto", "Clear the text") + "</button></div>" +
    "</div>" +

    '<fieldset class="oh-seg oh-ratio" id="ratio"><legend>' + L("Formato", "Shape") + "</legend>" +
    RATIOS.map(function (r) {
      return '<label title="' + r.v + '"><input type="radio" name="ratio" value="' + r.v + '"><span class="oh-ratio-name"><span class="oh-shape" style="width:' + r.w + "px;height:" + r.h + 'px" aria-hidden="true"></span>' +
        r.n + '</span><span class="oh-ratio-sub">' + r.d + "</span></label>";
    }).join("") + "</fieldset>" +

    '<section class="oh-where" id="where" aria-labelledby="where-h" aria-live="polite"><p class="oh-muted">' + L("Verificando este computador…", "Checking this computer…") + "</p></section>" +

    '<details class="oh-more" id="more"><summary>' + L("Mais opções", "More options") + ' <span class="oh-muted oh-small" id="moreSum"></span></summary><div class="oh-more-body">' +
    '<fieldset class="oh-seg" id="count"><legend>' + L("Quantas imagens", "How many pictures") + "</legend>" +
    [1, 2, 3, 4].map(function (n) { return '<label><input type="radio" name="n" value="' + n + '"><span>' + n + "</span></label>"; }).join("") + "</fieldset>" +
    '<div class="oh-field"><span class="oh-label">' + L("Modelo e local de processamento", "Model and where it runs") + "</span>" +
    '<button type="button" class="oh-btn" id="pick2">' + OH.icon("layers") + L("Escolher outro modelo", "Choose another model") + "</button>" +
    '<p class="oh-help">' + L("Para usar fotos de referência, menções com @, câmera, resolução ou formato de arquivo, use o ", "For reference photos, @ mentions, camera, resolution or file format, use ") +
    '<a href="#" id="toFull">' + L("modo completo", "full mode") + "</a>" + L(" (seu texto vai junto).", " (your text comes along).") + "</p></div>" +
    '<button type="button" class="oh-btn oh-btn--ghost" id="reset">' + OH.icon("refresh") + L("Restaurar padrões (mantém o texto)", "Restore defaults (keeps the text)") + "</button>" +
    "</div></details>" +

    '<dl class="oh-summary oh-summary--compact" id="summary" aria-label="' + L("Resumo antes de criar", "Summary before creating") + '"></dl>' +
    '<div class="oh-create-go">' +
    '<p class="oh-error" id="go-err" role="alert" style="display:none"></p>' +
    '<button type="submit" class="oh-btn oh-btn--primary oh-btn--lg" id="go">' + OH.icon("sparkles") + "<span>" + L("Criar imagem", "Create picture") + "</span></button>" +
    '<p class="oh-go-note" id="goNote">' + L("O resultado aparece ao lado e fica guardado em Minhas criações.", "The result shows beside this and is kept in My creations.") + "</p>" +
    "</div></form>" +

    '<section class="oh-create-out" aria-labelledby="out-h"><h2 id="out-h" class="oh-sr">' + L("Resultado", "Result") + "</h2>" +
    '<div class="oh-out-stage" id="stage"></div><div class="oh-out-bar" id="outbar" hidden></div></section>' +

    // seletor de modelo
    '<dialog class="oh-dialog oh-dialog--wide" id="picker" aria-labelledby="picker-h"><div class="oh-dialog-head"><h2 id="picker-h">' + L("Onde criar a imagem", "Where to create the picture") + "</h2>" +
    '<button type="button" class="oh-btn oh-btn--ghost oh-btn--icon" data-oh-close aria-label="' + OH.t("close") + '">' + OH.icon("close") + "</button></div>" +
    '<div class="oh-dialog-body"><p class="oh-muted">' + L("Cada linha é um modelo em um lugar específico. O mesmo modelo pode ser grátis neste computador e pago na nuvem. Os números entre parênteses contam opções, não créditos.",
      "Each row is a model in a specific place. The same model can be free on this computer and paid in the cloud. Numbers in brackets count options, not credits.") + "</p>" +
    '<div class="oh-search" style="margin-top:12px">' + OH.icon("search") + '<label class="oh-sr" for="pq">' + L("Procurar modelo", "Search models") + "</label>" +
    '<input id="pq" class="oh-input" type="search" autocomplete="off" placeholder="' + L("Procurar pelo nome (ex.: z-image, flux)", "Search by name (e.g. z-image, flux)") + '"></div>' +
    '<div class="oh-pick-filters" id="pf" role="group" aria-label="' + L("Filtrar por custo", "Filter by cost") + '"></div>' +
    '<p class="oh-muted oh-small" id="pnote"></p>' +
    '<div id="pconfirm"></div><ul class="oh-pick-list" id="plist"></ul></div></dialog>' +

    // confirmação de criação paga / incerta
    '<dialog class="oh-dialog" id="confirm" aria-labelledby="confirm-h"><div class="oh-dialog-head"><h2 id="confirm-h"></h2></div>' +
    '<div class="oh-dialog-body" id="confirm-body"></div><div class="oh-dialog-foot">' +
    '<button type="button" class="oh-btn" data-oh-close>' + L("Voltar sem criar", "Go back without creating") + "</button>" +
    '<button type="button" class="oh-btn oh-btn--primary" id="confirm-go"></button></div></dialog>' +

    // confirmação de download/instalação
    '<dialog class="oh-dialog" id="prep" aria-labelledby="prep-h"><div class="oh-dialog-head"><h2 id="prep-h"></h2></div>' +
    '<div class="oh-dialog-body" id="prep-body"></div><div class="oh-dialog-foot">' +
    '<button type="button" class="oh-btn" data-oh-close>' + OH.t("cancel") + "</button>" +
    '<button type="button" class="oh-btn oh-btn--primary" id="prep-go"></button></div></dialog>';

  var $ = function (id) { return document.getElementById(id); };
  var prompt = $("prompt");
  prompt.value = S.draft.prompt;
  setRadio("ratio", S.draft.ratio);
  setRadio("n", String(S.draft.n || 1));

  function setRadio(name, v) {
    var el = document.querySelector('input[name="' + name + '"][value="' + v + '"]') || document.querySelector('input[name="' + name + '"]');
    el.checked = true;
  }
  function radio(name) { var el = document.querySelector('input[name="' + name + '"]:checked'); return el ? el.value : ""; }
  function keepDraft() {
    S.draft.prompt = prompt.value; S.draft.ratio = radio("ratio"); S.draft.n = +radio("n") || 1;
    save(KEY_DRAFT, S.draft);
  }

  // ── catálogo: cada host é uma opção (modelo + lugar) ──────────────────────────────────
  function hostOf(choice) {
    for (var i = 0; i < S.models.length; i++) {
      var m = S.models[i];
      if (m.key !== choice.key) continue;
      for (var j = 0; j < m.providers.length; j++) if (m.providers[j].slug === choice.slug) return { model: m, host: m.providers[j] };
    }
    return null;
  }
  function options() {
    var out = [];
    S.models.forEach(function (m) {
      m.providers.forEach(function (h) {
        if ((h.modes || []).indexOf("text_to_image") < 0) return;
        out.push({ model: m, host: h, kind: OH.costKind(h) });
      });
    });
    var order = { local: 0, free: 1, preview: 2, quota: 3, paid: 4, unknown: 5 };
    out.sort(function (a, b) {
      var ra = a.host.slug === RECOMMENDED.slug ? -1 : order[a.kind], rb = b.host.slug === RECOMMENDED.slug ? -1 : order[b.kind];
      if (ra !== rb) return ra - rb;
      if (a.kind === "paid" && b.kind === "paid") return (a.host.price_value || 0) - (b.host.price_value || 0);
      return String(a.model.label).localeCompare(String(b.model.label));
    });
    return out;
  }
  function placeName(h) {
    if (OH.costKind(h) === "local") return h.provider === "Wan2GP" ? L("Neste computador (Wan2GP)", "On this computer (Wan2GP)") : L("Neste computador", "On this computer");
    return h.provider;
  }
  // Central de APIs: cada opção diz de qual provedor é (provider_id); sem ele, é do provedor padrão
  function hostPid(h) { return h.provider_id || (S.account && S.account.current) || ""; }
  function hostReady(h) { return !S.account || S.account.connected.indexOf(hostPid(h)) >= 0; }
  function accountName(h) { return S.account ? S.account.names[hostPid(h)] || S.account.name || "" : ""; }
  function modelName(m) { return m.key === RECOMMENDED.key ? "Z-Image Turbo" : m.label; }

  function localStatus(slug) {
    var name = slug.slice(6);
    return OH.api("/studio/api/local/models/" + encodeURIComponent(name)).then(function (s) { S.local[slug] = s; return s; })
      .catch(function (e) { S.local[slug] = { error: e.message, slug: null }; return S.local[slug]; });
  }

  // ── cartão "onde será criada" ─────────────────────────────────────────────────────────
  var pollTimer = null;
  function renderWhere() {
    var box = $("where"), found = hostOf(S.choice);
    if (!found) {
      box.innerHTML = '<div class="oh-note oh-note--warn">' + OH.icon("warn") + "<div><strong>" + L("A opção escolhida antes não existe mais", "The option chosen before is gone") + "</strong>" +
        L("Escolha onde criar a imagem.", "Choose where to create the picture.") + '<div class="oh-row"><button type="button" class="oh-btn" data-pick>' + L("Escolher", "Choose") + "</button></div></div></div>";
      wirePick(box);
      return;
    }
    var h = found.host, kind = OH.costKind(h), rec = h.slug === RECOMMENDED.slug;
    var head = '<div class="oh-where-head"><span class="oh-sr" id="where-h">' + L("Onde a imagem será criada", "Where the picture will be created") + "</span>" +
      "<b>" + esc(modelName(found.model)) + "</b>" + (rec ? '<span class="oh-badge-rec">' + L("Recomendado", "Recommended") + "</span>" : "") +
      '<span class="oh-spacer"></span><button type="button" class="oh-btn oh-btn--sm" data-pick>' + L("Trocar", "Change") + "</button></div>";
    var body = "";
    if (kind === "local") {
      var s = S.local[h.slug], st = s ? OH.localState(s) : "checking";
      if (st === "checking") body = '<p class="oh-where-sub">' + L("Verificando este computador…", "Checking this computer…") + "</p>";
      else if (st === "ready") body = OH.costTag("local", OH.t("c_localReady")) + '<p class="oh-where-sub">' + L("Nada é enviado para a internet. Não precisa de conta.", "Nothing is sent to the internet. No account needed.") + "</p>";
      else body = localSetup(h, s, st);
    } else {
      body = OH.costTag(kind) + '<p class="oh-where-sub">' + esc(placeName(h)) + (h.price ? " · " + esc(OH.priceText(h.price)) : "") + "</p>" +
        '<p class="oh-where-sub">' + L("Sua descrição será enviada para ", "Your description will be sent to ") + esc(h.provider) +
        (accountName(h) ? L(" por meio da sua conta ", " through your ") + esc(accountName(h)) + L("", " account") : "") + ".</p>";
      if (S.account && !hostReady(h)) body += '<div class="oh-note oh-note--warn">' + OH.icon("warn") + "<div><strong>" + L("Conta ", "Account ") + esc(accountName(h)) + L(" não conectada", " not connected") + "</strong>" +
        L("Para usar esta opção, conecte a chave desse provedor na Central de APIs. Opções neste computador não precisam disso.", "To use this option, connect this provider's key in Connections. Options on this computer don't need one.") +
        '<div class="oh-row"><a class="oh-btn oh-btn--sm" href="/studio/integrations">' + OH.icon("settings") + L("Abrir Central de APIs", "Open Connections") + "</a></div></div></div>";
    }
    box.innerHTML = head + body;
    wirePick(box);
    var dl = box.querySelector("[data-prep]");
    if (dl) dl.addEventListener("click", function () { askPrepare(h, S.local[h.slug], dl.getAttribute("data-prep"), dl); });
    var retry = box.querySelector("[data-recheck]");
    if (retry) retry.addEventListener("click", function () { localStatus(h.slug).then(refresh); });
  }
  function localSetup(h, s, st) {
    var engine = (s && s.engine) || {};
    var left = Math.max(0, (s.total_bytes || 0) - (s.done_bytes || 0));
    var html = '<span class="oh-tag oh-tag--setup">' + esc(OH.localText(st)) + "</span>";
    if (s && s.error) html += '<div class="oh-note oh-note--err">' + OH.icon("error") + "<div>" + esc(OH.errText(s.error)) + "</div></div>";
    if (st === "download") {
      html += '<p class="oh-where-sub">' + L("É um download único de ", "It is a one-time download of ") + OH.gb(s.total_bytes) +
        (s.done_bytes ? L(" (já baixado: ", " (already downloaded: ") + OH.gb(s.done_bytes) + ")" : "") +
        L(". Depois disso, cria imagens sem conta e sem cobrança. Licença: ", ". After that it creates pictures without an account and at no charge. License: ") + esc(s.license) + ".</p>" +
        '<div class="oh-row"><button type="button" class="oh-btn oh-btn--primary" data-prep="model">' + OH.icon("download") + L("Baixar modelo", "Download model") + " (" + OH.gb(left) + ")</button></div>";
    } else if (st === "downloading") {
      var pct = s.total_bytes ? Math.floor(100 * s.done_bytes / s.total_bytes) : 0;
      html += '<div class="oh-progress" role="progressbar" aria-label="' + L("Download do modelo", "Model download") + '" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + pct + '"><span style="width:' + pct + '%"></span></div>' +
        '<p class="oh-where-sub">' + OH.gb(s.done_bytes) + L(" de ", " of ") + OH.gb(s.total_bytes) + ". " + L("Você pode continuar usando o app enquanto baixa.", "You can keep using the app while it downloads.") + "</p>";
    } else if (st === "engine") {
      html += '<p class="oh-where-sub">' + L("O motor que roda os modelos neste computador ainda não está instalado. Download de ", "The engine that runs models on this computer is not installed yet. Download of ") + OH.gb(engine.total_bytes) +
        L(". Depois dele, ainda será preciso baixar o modelo (", ". After it, the model itself still needs to be downloaded (") + OH.gb(s.total_bytes) + ").</p>" +
        '<div class="oh-row"><button type="button" class="oh-btn oh-btn--primary" data-prep="engine">' + OH.icon("download") + L("Instalar o motor", "Install the engine") + " (" + OH.gb(engine.total_bytes) + ")</button></div>";
    } else if (st === "engineInstalling") {
      var p2 = engine.total_bytes ? Math.floor(100 * engine.done_bytes / engine.total_bytes) : 0;
      html += '<div class="oh-progress" role="progressbar" aria-label="' + L("Instalação do motor", "Engine install") + '" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + p2 + '"><span style="width:' + p2 + '%"></span></div>' +
        '<p class="oh-where-sub">' + OH.gb(engine.done_bytes) + L(" de ", " of ") + OH.gb(engine.total_bytes) + "</p>";
    } else if (st === "engineManual") {
      html += '<p class="oh-where-sub">' + L("Neste sistema o motor local não tem instalação automática. Siga “Local models” no README do projeto ou escolha outra opção.",
        "On this system the local engine has no automatic install. Follow “Local models” in the project's README or choose another option.") + "</p>" +
        '<div class="oh-row"><button type="button" class="oh-btn oh-btn--sm" data-recheck>' + OH.icon("refresh") + L("Verificar de novo", "Check again") + "</button></div>";
    } else if (st === "wan2gp") {
      html += '<p class="oh-where-sub">' + L("Este modelo roda pelo Wan2GP instalado por você. Indique a pasta dele no modo completo.", "This model runs through your own Wan2GP. Set its folder in full mode.") + "</p>";
    } else {
      html += '<div class="oh-row"><button type="button" class="oh-btn oh-btn--sm" data-recheck>' + OH.icon("refresh") + L("Verificar de novo", "Check again") + "</button></div>";
    }
    if (st === "downloading" || st === "engineInstalling") {
      clearTimeout(pollTimer);
      pollTimer = setTimeout(function () { localStatus(h.slug).then(refresh); }, 2000);
    }
    return html;
  }
  function wirePick(box) { box.querySelectorAll("[data-pick]").forEach(function (b) { b.addEventListener("click", function () { openPicker(b); }); }); }

  // confirmação antes de qualquer download ou instalação
  function askPrepare(h, s, what, opener) {
    var engine = (s && s.engine) || {};
    $("prep-h").textContent = what === "engine" ? L("Instalar o motor local?", "Install the local engine?") : L("Baixar o modelo?", "Download the model?");
    $("prep-body").innerHTML = what === "engine"
      ? "<p>" + L("Serão baixados ", "This downloads ") + "<b>" + OH.gb(engine.total_bytes) + "</b>" + L(" do GitHub (stable-diffusion.cpp). É preciso ter o dobro disso livre no disco durante a instalação. Nenhum arquivo seu é enviado.",
          " from GitHub (stable-diffusion.cpp). You need twice that free on disk while it installs. None of your files are sent.") + "</p>"
      : "<p>" + L("Serão baixados ", "This downloads ") + "<b>" + OH.gb((s.total_bytes || 0) - (s.done_bytes || 0)) + "</b>" + L(" do Hugging Face, uma única vez. É preciso ter mais 1 GB livre além disso. Nenhum arquivo seu é enviado.",
          " from Hugging Face, once. You need 1 GB free on top of that. None of your files are sent.") + "</p>" +
        '<p class="oh-muted" style="margin-top:8px">' + L("Licença do modelo: ", "Model license: ") + esc(s.license) + "</p>";
    $("prep-go").textContent = what === "engine" ? L("Instalar agora", "Install now") : L("Baixar agora", "Download now");
    $("prep-go").onclick = function () {
      $("prep").close();
      var url = what === "engine" ? "/studio/api/local/engine/install" : "/studio/api/local/models/" + encodeURIComponent(h.slug.slice(6)) + "/download";
      OH.api(url, { method: "POST" }).then(function () { return localStatus(h.slug); }).then(refresh).catch(function (e) {
        S.local[h.slug] = Object.assign({}, S.local[h.slug], { error: e.message });
        refresh();
      });
      OH.announce(what === "engine" ? L("Instalação iniciada.", "Install started.") : L("Download iniciado.", "Download started."));
    };
    OH.openDialog($("prep"), opener);
  }

  // ── resumo: custo do lugar escolhido ───────────────────────────────────────────────────
  function renderSummary() {
    var found = hostOf(S.choice), dl = $("summary"), n = +radio("n") || 1;
    if (!found) { dl.innerHTML = ""; return; }
    var h = found.host, kind = OH.costKind(h), cost, sends;
    if (kind === "local") {
      cost = L("Sem cobrança por geração", "No charge per generation") + '<span class="oh-muted">' + L("Usa a energia e a memória deste computador.", "Uses this computer's power and memory.") + "</span>";
      sends = L("Nada sai deste computador", "Nothing leaves this computer");
    } else {
      sends = L("A descrição vai para ", "The description goes to ") + esc(h.provider);
      if (kind === "paid") {
        var est = S.estimate && S.estimate.slug === h.slug && S.estimate.n === n && S.estimate.ratio === radio("ratio") ? S.estimate.data : null;
        var from = /^from/i.test(h.price || "");
        if (est && est.available) cost = L("Custo estimado: ", "Estimated cost: ") + OH.money(est.total) + (est.max_total && est.max_total > est.total * 1.25 ? " (" + OH.t("upTo", OH.money(est.max_total)) + ")" : "") +
          '<span class="oh-muted">' + L("Calculado pelo provedor para " + n + (n > 1 ? " imagens" : " imagem") + ". Cobrado em dólar na sua conta.", "Quoted by the provider for " + n + (n > 1 ? " pictures" : " picture") + ". Billed in USD to your account.") + "</span>";
        else if (h.price_value > 0) cost = L("Custo estimado: ", "Estimated cost: ") + (from ? OH.t("from") + " " : "") + OH.money(h.price_value * n) +
          '<span class="oh-muted">' + n + " × " + esc(OH.priceText(h.price)) + L(". Preço de tabela do provedor, em dólar; o valor final é o que ele cobrar.", ". Provider's list price in USD; the final amount is what it bills.") + "</span>";
        else cost = esc(OH.priceText(h.price)) + '<span class="oh-muted">' + L("Não foi possível calcular o total.", "The total could not be worked out.") + "</span>";
      } else {
        cost = OH.t("c_" + kind) + '<span class="oh-muted">' + OH.t("c_" + kind + "Long") + "</span>";
      }
    }
    dl.innerHTML =
      "<dt>" + L("Onde", "Where") + "</dt><dd>" + (kind === "local" ? L("Neste computador", "On this computer") : L("Na nuvem · ", "In the cloud · ") + esc(h.provider)) + "</dd>" +
      "<dt>" + L("Custo", "Cost") + "</dt><dd>" + cost + "</dd>" +
      "<dt>" + L("Envio", "Sending") + "</dt><dd>" + sends + "</dd>";
    // linha curta junto ao botão (que fica preso ao rodapé): onde roda, quanto custa e onde o resultado aparece
    var shortCost = kind === "local" ? L("Neste computador · sem cobrança", "On this computer · no charge")
      : (L("Na nuvem · ", "Cloud · ") + OH.t("c_" + kind) + (kind === "paid" && S.estimate && S.estimate.data && S.estimate.data.available && S.estimate.slug === h.slug && S.estimate.n === n
          ? " · " + OH.money(S.estimate.data.total) : kind === "paid" && h.price_value > 0 ? " · " + L("a partir de ", "from ") + OH.money(h.price_value * n) : ""));
    $("goNote").textContent = shortCost + " · " + L("o resultado fica em Minhas criações", "the result is kept in My creations");
    var goLabel = n > 1 ? L("Criar " + n + " imagens", "Create " + n + " pictures") : L("Criar imagem", "Create picture");
    if (!S.busy) $("go").querySelector("span").textContent = goLabel;
    var r = RATIOS.filter(function (x) { return x.v === radio("ratio"); })[0];
    $("moreSum").textContent = "· " + n + (n > 1 ? L(" imagens", " pictures") : L(" imagem", " picture")) + " · " + modelName(found.model);
    if (r) $("go").setAttribute("aria-describedby", "summary");
  }
  function refreshEstimate() {
    var found = hostOf(S.choice), n = +radio("n") || 1, ratio = radio("ratio");
    if (!found || OH.costKind(found.host) !== "paid" || !(S.account && hostReady(found.host))) return;
    var seq = ++S.estSeq, slug = found.host.slug;
    OH.api("/studio/api/estimate?kind=image&model=" + encodeURIComponent(slug) + "&n=" + n + "&aspect_ratio=" + encodeURIComponent(ratio))
      .then(function (d) { if (seq === S.estSeq) { S.estimate = { slug: slug, n: n, ratio: ratio, data: d }; renderSummary(); } })
      .catch(function () {});
  }
  function refresh() { renderWhere(); renderSummary(); }

  // ── seletor de modelo ─────────────────────────────────────────────────────────────────
  var pf = "all";
  function openPicker(opener) {
    $("pq").value = ""; pf = "all"; $("pconfirm").innerHTML = "";
    options().forEach(function (o) { if (o.kind === "local" && !S.local[o.host.slug]) localStatus(o.host.slug).then(renderPicker); });
    renderPicker();
    OH.openDialog($("picker"), opener);
    $("pq").focus();
  }
  function renderPicker() {
    var all = options(), words = $("pq").value.toLowerCase().split(/\s+/).filter(Boolean);
    var matches = all.filter(function (o) {
      var hay = (o.model.label + " " + o.model.creator + " " + o.host.provider + " " + (o.model.key === RECOMMENDED.key ? "z-image turbo zimage" : "")).toLowerCase();
      return words.every(function (w) { return hay.indexOf(w) >= 0; });
    });
    var kinds = ["all", "local", "free", "preview", "quota", "paid", "unknown"];
    $("pf").innerHTML = kinds.map(function (k) {
      var c = k === "all" ? matches.length : matches.filter(function (o) { return o.kind === k; }).length;
      var name = k === "all" ? L("Todas", "All") : OH.t("c_" + k);
      return '<button type="button" class="oh-btn oh-btn--sm" aria-pressed="' + (pf === k) + '" data-k="' + k + '">' + esc(name) +
        ' <span class="oh-pick-count">(' + c + (c === 1 ? L(" opção", " option") : L(" opções", " options")) + ")</span></button>";
    }).join("");
    $("pf").querySelectorAll("button").forEach(function (b) { b.onclick = function () { pf = b.getAttribute("data-k"); renderPicker(); b.focus(); }; });
    var shown = matches.filter(function (o) { return pf === "all" || o.kind === pf; });
    $("pnote").textContent = pf === "all" ? "" : OH.t("c_" + pf + (pf === "local" ? "Ready" : "Long"), L("do provedor", "the provider's"));
    if (!shown.length) {
      $("plist").innerHTML = '<li class="oh-empty">' + OH.icon("search") + "<h3>" + L("Nenhuma opção encontrada", "No option found") + "</h3><p>" +
        (words.length ? L("Confira o nome digitado ou limpe a busca.", "Check the name you typed or clear the search.") : L("Não há opções confirmadas nesta categoria.", "There are no confirmed options in this category.")) +
        '</p><button type="button" class="oh-btn" id="pclear">' + L("Limpar busca e filtro", "Clear search and filter") + "</button></li>";
      $("pclear").onclick = function () { $("pq").value = ""; pf = "all"; renderPicker(); $("pq").focus(); };
      return;
    }
    $("plist").innerHTML = shown.slice(0, 200).map(function (o, i) {
      var h = o.host, sel = h.slug === S.choice.slug && o.model.key === S.choice.key, line;
      if (o.kind === "local") {
        var s = S.local[h.slug];
        line = s ? OH.localText(OH.localState(s)) : L("Verificando…", "Checking…");
      } else line = esc(h.provider) + (h.price ? " · " + esc(OH.priceText(h.price)) : "");
      return '<li><button type="button" class="oh-pick-item" aria-pressed="' + sel + '" data-i="' + i + '">' +
        "<b>" + esc(modelName(o.model)) + (h.slug === RECOMMENDED.slug ? ' <span class="oh-badge-rec">' + L("Recomendado", "Recommended") + "</span>" : "") + "</b>" +
        OH.costTag(o.kind, o.kind === "local" ? placeName(h) : null) + "<small>" + line + "</small></button></li>";
    }).join("");
    $("plist").querySelectorAll("[data-i]").forEach(function (b) {
      b.onclick = function () { choose(shown[+b.getAttribute("data-i")], b); };
    });
  }
  $("pq").addEventListener("input", renderPicker);

  function choose(o, btn) {
    var prev = hostOf(S.choice), prevLocal = prev && OH.costKind(prev.host) === "local";
    if (o.kind !== "local" && prevLocal) {
      // do computador para a nuvem: só com decisão explícita
      var h = o.host;
      $("pconfirm").innerHTML = '<div class="oh-note oh-note--warn" style="margin-bottom:12px">' + OH.icon("warn") + "<div><strong>" +
        L("Trocar deste computador para a nuvem?", "Switch from this computer to the cloud?") + "</strong>" +
        L("Com “", "With “") + esc(modelName(o.model)) + L("” em ", "” on ") + esc(h.provider) + L(", sua descrição será enviada para fora deste computador. Custo: ", ", your description leaves this computer. Cost: ") +
        esc(o.kind === "paid" ? OH.priceText(h.price) : OH.t("c_" + o.kind)) + "." +
        '<div class="oh-row"><button type="button" class="oh-btn oh-btn--primary" id="pyes">' + L("Sim, usar a nuvem", "Yes, use the cloud") + "</button>" +
        '<button type="button" class="oh-btn" id="pno">' + L("Continuar neste computador", "Stay on this computer") + "</button></div></div></div>";
      $("pyes").focus();
      $("pyes").onclick = function () { apply(o); };
      $("pno").onclick = function () { $("pconfirm").innerHTML = ""; btn.focus(); };
      return;
    }
    apply(o);
  }
  function apply(o) {
    S.choice = { key: o.model.key, slug: o.host.slug };
    save(KEY_CHOICE, S.choice);
    S.estimate = null;
    $("picker").close();
    if (o.kind === "local" && !S.local[o.host.slug]) localStatus(o.host.slug).then(refresh);
    refresh(); refreshEstimate();
    OH.announce(L("Selecionado: ", "Selected: ") + modelName(o.model) + ", " + (o.kind === "local" ? placeName(o.host) : o.host.provider + ", " + OH.t("c_" + o.kind)));
  }

  // ── criar ─────────────────────────────────────────────────────────────────────────────
  var stage = $("stage"), outbar = $("outbar"), tick = null;
  function showEmpty() {
    stage.innerHTML = '<div class="oh-empty">' + OH.icon("image") + "<h3>" + L("Sua imagem vai aparecer aqui", "Your picture will appear here") + "</h3>" +
      "<p>" + L("Revise o texto e o resumo ao lado e use “Criar imagem”. A imagem também fica guardada em Minhas criações.", "Review the text and the summary, then use “Create picture”. It is also kept in My creations.") + "</p></div>";
    outbar.hidden = true;
  }
  function fieldError(msg) {
    var f = $("f-prompt");
    f.classList.toggle("is-invalid", !!msg);
    $("prompt-err").textContent = msg || "";
    prompt.setAttribute("aria-invalid", msg ? "true" : "false");
  }
  function goError(html) {
    var e = $("go-err");
    e.style.display = html ? "flex" : "none";
    e.innerHTML = html || "";
  }

  $("form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (S.busy) return;                       // impede o envio duplicado
    goError("");
    var text = prompt.value.trim();
    if (!text) { fieldError(L("Descreva a imagem para continuar. Se preferir, use “Outro exemplo”.", "Describe the picture to continue. Or use “Another example”.")); prompt.focus(); return; }
    fieldError("");
    var found = hostOf(S.choice);
    if (!found) { openPicker($("go")); return; }
    var h = found.host, kind = OH.costKind(h);
    if (kind === "local") {
      var s = S.local[h.slug], st = s ? OH.localState(s) : "checking";
      if (st !== "ready") {
        goError(esc(L("Ainda não dá para criar neste computador: ", "You can't create on this computer yet: ") + OH.localText(st).toLowerCase() + ". ") +
          L("Prepare o modelo no quadro acima ou use “Trocar” para escolher outra opção.", "Set up the model in the box above or use “Change” to pick another option."));
        var act = document.querySelector("#where [data-prep], #where [data-pick]");
        if (act) act.focus();
        return;
      }
      return create(found, text);
    }
    if (S.account && !hostReady(h)) {
      goError(L("Para criar com ", "To create with ") + esc(accountName(h)) + L(", conecte a chave dele na ", ", connect its key in ") + '<a href="/studio/integrations">' + L("Central de APIs", "Connections") + "</a>. " +
        L("Seu texto fica guardado nesta tela.", "Your text stays on this screen."));
      return;
    }
    var okKey = h.slug + "|" + radio("n");
    var ok = load(KEY_OK_PAID) || {};
    if (kind !== "free" && !ok[okKey] && sessionStorage.getItem(KEY_OK_PAID + okKey) !== "1") return confirmCloud(found, text, okKey);
    create(found, text);
  });

  function confirmCloud(found, text, okKey) {
    var h = found.host, kind = OH.costKind(h), n = +radio("n") || 1;
    $("confirm-h").textContent = kind === "paid" ? L("Esta criação é paga", "This creation is paid") : L("Confirme antes de criar", "Confirm before creating");
    var est = S.estimate && S.estimate.slug === h.slug && S.estimate.n === n && S.estimate.data.available ? OH.money(S.estimate.data.total) : null;
    $("confirm-body").innerHTML =
      '<dl class="oh-summary"><dt>' + L("Modelo", "Model") + "</dt><dd>" + esc(modelName(found.model)) + "</dd>" +
      "<dt>" + L("Onde", "Where") + "</dt><dd>" + esc(h.provider) + L(" (nuvem)", " (cloud)") + "</dd>" +
      "<dt>" + L("Custo", "Cost") + "</dt><dd>" + (kind === "paid" ? (est ? L("Estimado: ", "Estimated: ") + est : esc(OH.priceText(h.price)) + (n > 1 ? " × " + n : "")) : esc(OH.t("c_" + kind))) +
      '<span class="oh-muted">' + (kind === "paid" ? OH.t("c_paidLong", accountName(h)) : OH.t("c_" + kind + "Long")) + "</span></dd>" +
      "<dt>" + L("Envio", "Sending") + "</dt><dd>" + L("Sua descrição é enviada para ", "Your description is sent to ") + esc(h.provider) + "</dd></dl>" +
      '<label class="oh-row" style="margin-top:12px;min-height:44px"><input type="checkbox" id="confirm-remember" style="width:20px;height:20px"> ' +
      L("Não perguntar de novo nesta sessão para esta opção", "Don't ask again this session for this option") + "</label>";
    $("confirm-go").textContent = kind === "paid" ? (est ? L("Criar e pagar ", "Create and pay ") + est : L("Criar e pagar", "Create and pay")) : L("Criar", "Create");
    $("confirm-go").onclick = function () {
      if ($("confirm-remember").checked) sessionStorage.setItem(KEY_OK_PAID + okKey, "1");
      $("confirm").close();
      create(found, text);
    };
    OH.openDialog($("confirm"), $("go"));
  }

  function create(found, text) {
    var h = found.host, kind = OH.costKind(h), n = +radio("n") || 1, ratio = radio("ratio");
    S.busy = true;
    var go = $("go");
    go.classList.add("is-loading"); go.setAttribute("aria-disabled", "true");
    go.querySelector("span").textContent = L("Criando…", "Creating…");
    go.querySelector("svg") && (go.querySelector("svg").style.display = "none");
    var started = Date.now();
    stage.innerHTML = '<div class="oh-wait"><div class="oh-progress oh-progress--indeterminate" role="progressbar" aria-label="' + L("Criando a imagem", "Creating the picture") + '"><span></span></div>' +
      "<h3>" + (kind === "local" ? L("Criando neste computador…", "Creating on this computer…") : L("Criando na nuvem (", "Creating in the cloud (") + esc(h.provider) + L(")…", ")…")) + "</h3>" +
      '<p class="oh-muted">' + L("O tempo depende do computador e do modelo. Na primeira vez costuma demorar mais.", "Time depends on the computer and the model. The first time is usually slower.") + "</p>" +
      '<p class="oh-muted">' + L("Tempo decorrido: ", "Time elapsed: ") + '<span id="elapsed">0:00</span></p>' +
      '<p class="oh-small">' + L("Você pode sair desta tela: a criação continua e aparece em ", "You can leave this screen: creation continues and shows up in ") + '<a href="/studio/library">' + L("Minhas criações", "My creations") + "</a>.</p></div>";
    outbar.hidden = true;
    tick = setInterval(function () {
      var s = Math.floor((Date.now() - started) / 1000), el = $("elapsed");
      if (el) el.textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
    }, 1000);
    OH.announce(L("Criação iniciada.", "Creation started."));
    var body = { model: h.slug, prompt: text, n: n, aspect_ratio: ratio };
    OH.api("/studio/api/generate/image", { json: body }).then(function (d) {
      var urls = (d.data || []).map(function (x) { return x.url; }).filter(Boolean);
      done();
      if (!urls.length) throw new Error(L("O provedor não devolveu nenhuma imagem.", "The provider returned no picture."));
      stage.innerHTML = '<div class="oh-out-images" style="--n:' + Math.min(urls.length, 2) + '">' + urls.map(function (u, i) {
        return '<img src="' + esc(u) + '" alt="' + esc(L("Imagem criada: ", "Created picture: ") + text) + (urls.length > 1 ? " (" + (i + 1) + ")" : "") + '">';
      }).join("") + "</div>";
      outbar.hidden = false;
      outbar.innerHTML = '<p class="oh-note oh-note--ok" role="status">' + OH.icon("check") + "<span>" + (urls.length > 1 ? L("Prontas! As imagens já estão em Minhas criações.", "Done! The pictures are in My creations.") : L("Pronta! A imagem já está em Minhas criações.", "Done! The picture is in My creations.")) + "</span></p>" +
        urls.map(function (u, i) {
          return '<a class="oh-btn oh-btn--primary" href="' + esc(u) + '" download="imagem-' + (i + 1) + '.png">' + OH.icon("download") + L("Baixar", "Download") + (urls.length > 1 ? " " + (i + 1) : "") + "</a>";
        }).join("") +
        '<button type="button" class="oh-btn" id="again">' + OH.icon("plus") + L("Criar outra", "Create another") + "</button>" +
        '<a class="oh-btn" href="/studio/library?url=' + encodeURIComponent(urls[0]) + '">' + OH.icon("folder") + L("Ver em Minhas criações", "See in My creations") + "</a>";
      $("again").onclick = function () { prompt.focus(); prompt.select(); };
      OH.announce(L("Imagem pronta.", "Picture ready."));
    }).catch(function (e) {
      done();
      var msg = e.network
        ? L("Perdemos a comunicação com o app. Se a criação já tinha começado, ela pode terminar mesmo assim: confira em Minhas criações antes de tentar de novo.",
            "We lost contact with the app. If creation had started it may still finish: check My creations before trying again.")
        : e.code === "api_key_required" ? L("Para criar na nuvem, conecte uma conta em Configurações. Seu texto foi mantido.", "To create in the cloud, connect an account in Settings. Your text was kept.")
        : OH.errText(e.message);
      stage.innerHTML = '<div class="oh-note oh-note--err" role="alert" style="max-width:520px;text-align:left">' + OH.icon("error") + "<div><strong>" + L("Não foi possível criar a imagem", "The picture could not be created") + "</strong>" + esc(msg) +
        '<div class="oh-row"><button type="button" class="oh-btn" id="retry">' + OH.icon("refresh") + L("Tentar de novo", "Try again") + "</button>" +
        (e.network ? '<a class="oh-btn" href="/studio/library">' + L("Abrir Minhas criações", "Open My creations") + "</a>" : "") +
        (e.code === "api_key_required" ? '<a class="oh-btn" href="/settings">' + L("Abrir Configurações", "Open Settings") + "</a>" : "") + "</div></div></div>";
      $("retry").onclick = function () { $("go").click(); };
      OH.announce(L("A criação falhou.", "Creation failed."), true);
      if (OH.costKind(h) === "local") localStatus(h.slug).then(refresh);
    });
  }
  function done() {
    clearInterval(tick);
    S.busy = false;
    var go = $("go");
    go.classList.remove("is-loading"); go.removeAttribute("aria-disabled");
    if (go.querySelector("svg")) go.querySelector("svg").style.display = "";
    renderSummary();
  }

  // ── controles ─────────────────────────────────────────────────────────────────────────
  prompt.addEventListener("input", function () { keepDraft(); if (prompt.value.trim()) fieldError(""); });
  $("ratio").addEventListener("change", function () { keepDraft(); renderSummary(); refreshEstimate(); });
  $("count").addEventListener("change", function () { keepDraft(); renderSummary(); refreshEstimate(); });
  $("another").addEventListener("click", function () {
    S.draft.example = ((S.draft.example || 0) + 1) % EXAMPLES.length;
    prompt.value = EXAMPLES[S.draft.example];
    keepDraft(); fieldError(""); prompt.focus();
  });
  $("clearText").addEventListener("click", function () { prompt.value = ""; keepDraft(); prompt.focus(); });
  $("pick2").addEventListener("click", function () { openPicker($("pick2")); });
  $("reset").addEventListener("click", function () {
    setRadio("ratio", "1:1"); setRadio("n", "1");
    S.choice = RECOMMENDED; save(KEY_CHOICE, S.choice); keepDraft();
    if (!S.local[RECOMMENDED.slug]) localStatus(RECOMMENDED.slug).then(refresh);
    refresh();
    OH.announce(L("Padrões restaurados. O texto foi mantido.", "Defaults restored. The text was kept."));
  });
  $("toFull").addEventListener("click", function (e) {
    e.preventDefault();
    keepDraft();
    // o modo completo lê o rascunho pela chave que ele já usa para a descrição (ver /js/composer.js, stPrompt)
    try { sessionStorage.setItem("oh_prefill_prompt", prompt.value); } catch (x) {}
    var found = hostOf(S.choice);
    location.href = "/studio?kind=image&tab=text_to_image" + (found ? "&model=" + encodeURIComponent(found.model.key) + "&host=" + encodeURIComponent(found.host.slug) : "");
  });

  // ── início ────────────────────────────────────────────────────────────────────────────
  showEmpty();
  Promise.all([
    OH.api("/studio/api/catalog?kind=image&local=1"),
    OH.api("/studio/api/providers").catch(function () { return null; })
  ]).then(function (r) {
    S.models = r[0].models || [];
    if (r[1]) {
      var p = r[1].providers.filter(function (x) { return x.id === r[1].current; })[0] || {};
      var names = {};
      r[1].providers.forEach(function (x) { names[x.id] = x.name; });
      S.account = { has_key: r[1].has_key, name: p.name || r[1].current, current: r[1].current, names: names,
        connected: r[1].connected || (r[1].has_key ? [r[1].current] : []) };
    }
    if (!hostOf(S.choice)) S.choice = RECOMMENDED;   // uma escolha antiga que sumiu volta para o recomendado, nunca para um pago
    var f = hostOf(S.choice);
    if (f && OH.costKind(f.host) === "local") return localStatus(f.host.slug);
  }).then(function () { refresh(); refreshEstimate(); }).catch(function (e) {
    $("where").innerHTML = '<div class="oh-note oh-note--err">' + OH.icon("error") + "<div><strong>" + L("Não foi possível carregar as opções", "Could not load the options") + "</strong>" + esc(OH.errText(e.message)) +
      '<div class="oh-row"><button type="button" class="oh-btn" onclick="location.reload()">' + OH.icon("refresh") + L("Tentar de novo", "Try again") + "</button></div></div></div>";
  });
  // ao voltar para a aba (ex.: depois de baixar em outra janela), confere de novo o modelo local
  document.addEventListener("visibilitychange", function () {
    var f = hostOf(S.choice);
    if (!document.hidden && f && OH.costKind(f.host) === "local" && !S.busy) localStatus(f.host.slug).then(refresh);
  });
})();
