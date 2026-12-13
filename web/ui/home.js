/* Início: "O que você quer criar?" — caminhos diretos por tarefa, Minhas criações sempre à vista, estado honesto
   deste computador e da conta, busca por palavras do dia a dia e atalhos para quem já conhece o app. */
(function () {
  "use strict";
  var OH = window.OH, pt = OH.pt, esc = OH.esc;

  // Uma criação que outra tela pediu para abrir (compatível com o antigo /studio, que fazia o mesmo).
  try {
    var want = JSON.parse(localStorage.getItem("llmr_create") || "null");
    localStorage.removeItem("llmr_create");
    if (want && want.url && Date.now() - want.t < 24 * 3600 * 1e3) { location.replace(want.url); return; }
  } catch (e) {}

  OH.title(pt ? "Início" : "Home");
  OH.mountHeader("home");
  var main = document.getElementById("conteudo");

  function L(a, b) { return pt ? a : b; }
  function link(href, icon, text) { return '<a href="' + href + '">' + OH.icon(icon) + "<span>" + esc(text) + "</span></a>"; }
  function task(o) {
    return '<article class="oh-task oh-task--hero has-links">' +
      '<span class="oh-task-icon">' + OH.icon(o.icon) + "</span>" +
      (o.rec ? '<span class="oh-badge-rec">' + L("Bom para começar", "Good place to start") + "</span>" : "") +
      '<h2 class="oh-task-title"><a class="oh-task-main" href="' + o.href + '">' + esc(o.title) + "</a></h2>" +
      '<p class="oh-task-desc">' + esc(o.desc) + "</p>" +
      (o.links ? '<div class="oh-task-links">' + o.links.join("") + "</div>" : "") +
      "</article>";
  }

  main.innerHTML =
    '<section class="oh-hero" aria-labelledby="h-hero">' +
    '<h1 id="h-hero">' + L("O que você quer criar?", "What do you want to create?") + "</h1>" +
    "<p>" + L("Escolha uma tarefa. Ao criar imagens e vídeos, o app mostra antes onde o trabalho será feito e quanto custa, e pede sua confirmação antes de qualquer cobrança.",
              "Pick a task. When you create pictures and videos, the app first shows where the work runs and what it costs, and asks you to confirm before any charge.") + "</p>" +
    "</section>" +
    '<section class="oh-feature" aria-labelledby="h-shop">' +
    '<span class="oh-feature-icon">' + OH.icon("bag") + "</span>" +
    '<div class="oh-feature-text"><h2 id="h-shop">TikTok Shop Studio</h2>' +
    "<p>" + L("Do produto ao vídeo de venda pronto: roteiros com estratégias diferentes, cenas, narração, legendas e montagem vertical 9:16 em MP4. Várias variações do mesmo produto, com o custo mostrado antes.",
              "From product to a finished sales video: scripts with different strategies, scenes, narration, captions and a vertical 9:16 MP4. Several variations of the same product, with the cost shown first.") + "</p></div>" +
    '<a class="oh-btn oh-btn--primary oh-feature-go" href="/studio/tiktok-shop">' + OH.icon("arrow") + L("Criar vídeos de venda", "Create sales videos") + "</a>" +
    "</section>" +
    '<div class="oh-grid oh-grid--4">' +
    task({ icon: "image", rec: true, href: "/studio/create/image", title: L("Criar uma imagem", "Create a picture"),
      desc: L("Descreva o que quer ver. Pode ser feito neste computador, sem cobrança.", "Describe what you want to see. It can run on this computer, at no charge."),
      links: [link("/studio/create/image", "arrow", L("Começar com um exemplo", "Start from an example")),
              link("/studio?kind=image&tab=ai_influencer", "user", L("Criar um personagem", "Create a character"))] }) +
    task({ icon: "video", href: "/studio?kind=video&tab=text_to_video", title: L("Fazer um vídeo", "Make a video"),
      desc: L("A partir de uma descrição ou de uma foto sua.", "From a description or from one of your photos."),
      links: [link("/studio?kind=video&tab=image_to_video", "image", L("Dar movimento a uma foto", "Bring a photo to life")),
              link("/studio/tools#video", "grid", L("Outros jeitos de fazer vídeo", "Other ways to make a video"))] }) +
    task({ icon: "edit", href: "/studio/tools#editar", title: L("Editar um arquivo", "Edit a file"),
      desc: L("Melhorar a nitidez, continuar um vídeo, trocar um objeto ou sincronizar a fala.", "Sharpen, continue a video, replace an object or sync speech."),
      links: [link("/studio?kind=image&tab=upscale_image", "upscale", L("Melhorar a nitidez de uma foto", "Sharpen a photo")),
              link("/studio?kind=video&tab=lip_sync", "lips", L("Fazer a boca acompanhar a fala", "Make the mouth follow speech"))] }) +
    task({ icon: "audio", href: "/studio?kind=audio&tab=tts", title: L("Criar áudio", "Create audio"),
      desc: L("Narração a partir de um texto, troca de voz ou uma música.", "Narration from text, a voice change or a song."),
      links: [link("/studio?kind=audio&tab=music", "audio", L("Criar uma música", "Create a song")),
              link("/studio?kind=audio&tab=voicechange", "mic", L("Trocar a voz de uma gravação", "Change the voice in a recording"))] }) +
    "</div>" +

    '<section class="oh-section" aria-labelledby="h-mine">' +
    '<div class="oh-section-head"><h2 id="h-mine">' + L("Minhas criações", "My creations") + "</h2>" +
    '<a class="oh-btn oh-btn--sm" href="/studio/library">' + OH.icon("folder") + L("Ver todas", "See all") + "</a></div>" +
    '<div id="recent" aria-live="polite"><p class="oh-muted">' + L("Carregando…", "Loading…") + "</p></div>" +
    "</section>" +

    '<section class="oh-section oh-two">' +
    '<div class="oh-panel" aria-labelledby="h-status"><h2 id="h-status">' + L("Este computador e sua conta", "This computer and your account") + "</h2>" +
    '<ul class="oh-status-list" id="status"><li>' + OH.icon("clock") + "<span>" + L("Verificando…", "Checking…") + "</span></li></ul></div>" +
    '<div class="oh-panel" aria-labelledby="h-find"><h2 id="h-find">' + L("Procurar uma ferramenta", "Find a tool") + "</h2>" +
    '<p class="oh-muted oh-small" style="margin:4px 0 12px">' + L("Escreva com suas palavras: “tirar fundo”, “legenda”, “dublar”, “música”…", "Use your own words: “background”, “captions”, “dub”, “music”…") + "</p>" +
    '<div class="oh-search">' + OH.icon("search") + '<label class="oh-sr" for="q">' + L("Procurar uma ferramenta", "Find a tool") + "</label>" +
    '<input id="q" class="oh-input" type="search" autocomplete="off" placeholder="' + L("O que você precisa fazer?", "What do you need to do?") + '"></div>' +
    '<div id="found" style="margin-top:12px" aria-live="polite"></div>' +
    '<a class="oh-btn oh-btn--ghost" style="margin-top:8px" href="/studio/tools">' + OH.icon("grid") + L("Ver todas as ferramentas por finalidade", "See every tool by purpose") + "</a>" +
    "</div></section>" +

    '<section class="oh-section" aria-labelledby="h-fast">' +
    '<div class="oh-section-head"><h2 id="h-fast">' + L("Atalhos para quem já conhece", "Shortcuts for regular users") + "</h2></div>" +
    '<div class="oh-shortcuts">' +
    [["/studio?kind=image&tab=text_to_image", "layers", L("Imagem — modo completo", "Picture — full mode")],
     ["/studio?kind=video", "video", L("Vídeo — modo completo", "Video — full mode")],
     ["/studio/agent", "chat", L("Assistente de IA", "AI Agent")],
     ["/studio/workflows", "flow", L("Fluxos", "Workflows")],
     ["/ads-studio", "megaphone", "Ads Studio"], ["/marketing-studio", "image", "Marketing Studio"],
     ["/shorts-studio", "video", "Shorts Studio"], ["/faceless-studio", "user", "Faceless Studio"],
     ["/studio/assets", "folder", L("Biblioteca completa (pastas)", "Full library (folders)")],
     ["/studio/mcp-cli", "terminal", "CLI e MCP"]].map(function (s) {
      return '<a class="oh-btn oh-btn--sm" href="' + s[0] + '">' + OH.icon(s[1]) + esc(s[2]) + "</a>";
    }).join("") +
    "</div></section>";

  // ── busca ──
  var q = document.getElementById("q"), found = document.getElementById("found");
  q.addEventListener("input", function () {
    var v = q.value.trim();
    if (!v) { found.innerHTML = ""; return; }
    var hits = OH.searchTools(v).slice(0, 5);
    found.innerHTML = hits.length
      ? '<ul class="oh-tools" style="grid-template-columns:1fr">' + hits.map(function (t) { return "<li>" + OH.toolLink(t) + "</li>"; }).join("") + "</ul>"
      : '<p class="oh-muted">' + L("Nada encontrado para “" + esc(v) + "”. Tente outra palavra ou veja todas as ferramentas.", "Nothing found for “" + esc(v) + "”. Try another word or see every tool.") + "</p>";
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) { e.preventDefault(); q.focus(); }
  });

  // ── Minhas criações (as seis mais recentes) ──
  function thumb(item) {
    var url = (item.media_urls || [])[0];
    var label = esc(item.prompt || L("Sem descrição", "No description"));
    var inner;
    if (item.running) inner = '<span class="oh-card-state">' + L("Criando…", "Creating…") + "</span>";
    else if (!url) inner = '<span class="oh-card-state">' + L("Não deu certo", "Did not work") + "</span>";
    else if (/^video/.test(item.mode) || /\.(mp4|webm|mov)$/i.test(url)) inner = '<video src="' + esc(url) + '#t=0.1" muted preload="metadata"></video>';
    else if (/^audio/.test(item.mode)) inner = '<span class="oh-card-state">' + OH.icon("audio") + "</span>";
    else inner = '<img src="' + esc(url) + '" alt="" loading="lazy">';
    return '<li><a href="/studio/library?open=' + encodeURIComponent(item.trace_id) + '" aria-label="' + label + '">' + inner + "</a></li>";
  }
  OH.api("/studio/api/history?limit=6&audio=1").then(function (d) {
    var box = document.getElementById("recent");
    if (!d.items.length) {
      box.innerHTML = '<div class="oh-empty">' + OH.icon("folder") + "<h3>" + L("Ainda não há nada aqui", "Nothing here yet") + "</h3>" +
        "<p>" + L("Tudo o que você criar fica guardado em Minhas criações, neste computador. Para ter uma cópia em outro lugar, use Baixar.",
                  "Everything you create is kept in My creations, on this computer. To keep a copy elsewhere, use Download.") + "</p>" +
        '<a class="oh-btn oh-btn--primary" href="/studio/create/image">' + OH.icon("image") + L("Criar a primeira imagem", "Create your first picture") + "</a></div>";
      return;
    }
    box.innerHTML = '<ul class="oh-recent">' + d.items.map(thumb).join("") + "</ul>";
  }).catch(function (e) {
    document.getElementById("recent").innerHTML = '<div class="oh-note oh-note--err">' + OH.icon("error") + "<div>" + esc(OH.errText(e.message)) + "</div></div>";
  });

  // ── estado deste computador e da conta: só o que o servidor confirma ──
  Promise.all([
    OH.api("/studio/api/local/models/z-image-turbo").catch(function () { return null; }),
    OH.api("/studio/api/providers").catch(function () { return null; })
  ]).then(function (r) {
    var local = r[0], prov = r[1], rows = [];
    var st = local ? OH.localState(local) : "unknown";
    rows.push("<li>" + OH.icon("computer") + "<div><b>" + L("Criar imagens neste computador", "Create pictures on this computer") + "</b>" +
      (st === "ready"
        ? OH.costTag("local", L("Pronto • sem cobrança por geração", "Ready • no charge per generation"))
        : '<span class="oh-tag oh-tag--setup">' + esc(OH.localText(st)) + "</span>" +
          '<p class="oh-muted oh-small" style="margin-top:4px">' + L("Z-Image Turbo funciona sem conta e sem cobrança depois de preparado. ", "Z-Image Turbo works without an account and at no charge once set up. ") +
          '<a href="/studio/create/image">' + L("Ver o que falta", "See what is missing") + "</a></p>") + "</div></li>");
    if (prov) {
      var names = {};
      prov.providers.forEach(function (x) { names[x.id] = x.name; });
      var linked = (prov.connected || (prov.has_key ? [prov.current] : [])).map(function (id) { return names[id] || id; });
      rows.push("<li>" + OH.icon("cloud") + "<div><b>" + L("Contas na nuvem", "Cloud accounts") + "</b>" +
        (linked.length
          ? "<span>" + L("Conectadas: ", "Connected: ") + esc(linked.join(", ")) + "</span>" +
            '<p class="oh-muted oh-small"><a href="/studio/integrations">' + L("Gerenciar na Central de APIs", "Manage in Connections") + "</a></p>" +
            '<p class="oh-muted oh-small">' + L("O saldo e os limites ficam no site do provedor; o app não recebe essa informação.", "Balance and limits are on the provider's site; the app does not receive them.") + "</p>"
          : "<span>" + L("Nenhuma conta conectada.", "No account connected.") + "</span>" +
            '<p class="oh-muted oh-small">' + L("Só é necessária para modelos na nuvem, que são cobrados pelo provedor. ", "Only needed for cloud models, which the provider bills. ") +
            '<a href="/studio/integrations">' + L("Conectar na Central de APIs", "Connect in Connections") + "</a></p>") + "</div></li>");
    }
    document.getElementById("status").innerHTML = rows.join("");
  });
})();
