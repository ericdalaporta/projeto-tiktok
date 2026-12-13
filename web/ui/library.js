/* Minhas criações — tudo o que o app guardou neste computador.
   Abas: Criações (imagens, vídeos e áudios), Arquivos enviados (com pastas) e Vozes.
   Só oferece o que o servidor faz: criações não têm exclusão no servidor, então não há botão de excluir para elas;
   arquivos enviados, pastas e vozes podem ser excluídos, sempre com confirmação.
   Endereço: /studio/library (?tab=files|voices, ?open=<id>, ?url=<arquivo>). A visão antiga segue em /studio/assets. */
(function () {
  "use strict";
  var OH = window.OH, pt = OH.pt, esc = OH.esc;
  function L(a, b) { return pt ? a : b; }
  OH.title(L("Minhas criações", "My creations"));
  OH.mountHeader("mine");
  var main = document.getElementById("conteudo");
  var params = new URLSearchParams(location.search);
  var KEY_SIZE = "oh_lib_size";

  main.innerHTML =
    '<div class="oh-section-head" style="margin-bottom:8px"><h1 style="flex:1">' + L("Minhas criações", "My creations") + "</h1>" +
    '<a class="oh-btn oh-btn--primary" href="/studio/create/image">' + OH.icon("plus") + L("Criar uma imagem", "Create a picture") + "</a></div>" +
    '<p class="oh-muted">' + L("Fica guardado neste computador, dentro do app. Para ter um arquivo em outra pasta ou enviar para alguém, use Baixar.",
      "Kept on this computer, inside the app. To get a file in another folder or send it to someone, use Download.") + "</p>" +
    '<div class="oh-tabs" role="tablist" aria-label="' + L("Seções da biblioteca", "Library sections") + '" style="margin-top:20px">' +
    tab("creations", L("Criações", "Creations"), "image") + tab("files", L("Arquivos enviados", "Uploaded files"), "folder") + tab("voices", L("Vozes", "Voices"), "mic") + "</div>" +
    '<div role="tabpanel" id="p-creations" aria-labelledby="t-creations"></div>' +
    '<div role="tabpanel" id="p-files" aria-labelledby="t-files" hidden></div>' +
    '<div role="tabpanel" id="p-voices" aria-labelledby="t-voices" hidden></div>' +
    '<dialog class="oh-dialog oh-dialog--wide" id="viewer" aria-labelledby="viewer-h"></dialog>' +
    '<dialog class="oh-dialog" id="ask" aria-labelledby="ask-h"></dialog>';
  function tab(id, name, icon) {
    return '<button role="tab" id="t-' + id + '" aria-controls="p-' + id + '" aria-selected="false" tabindex="-1" data-tab="' + id + '">' + OH.icon(icon) + esc(name) + "</button>";
  }
  var $ = function (id) { return document.getElementById(id); };

  // ── abas com teclado (setas, Home, End) ───────────────────────────────────────────────
  var tabs = Array.prototype.slice.call(main.querySelectorAll('[role="tab"]'));
  function selectTab(id, focus) {
    tabs.forEach(function (t) {
      var on = t.getAttribute("data-tab") === id;
      t.setAttribute("aria-selected", on); t.tabIndex = on ? 0 : -1;
      $("p-" + t.getAttribute("data-tab")).hidden = !on;
      if (on && focus) t.focus();
    });
    var u = new URL(location.href);
    if (id === "creations") u.searchParams.delete("tab"); else u.searchParams.set("tab", id);
    history.replaceState(null, "", u.pathname + u.search);
    if (id === "files" && !F.loaded) loadFiles();
    if (id === "voices" && !V.loaded) loadVoices();
  }
  tabs.forEach(function (t, i) {
    t.addEventListener("click", function () { selectTab(t.getAttribute("data-tab")); });
    t.addEventListener("keydown", function (e) {
      var to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (to === undefined) return;
      e.preventDefault();
      selectTab(tabs[(to + tabs.length) % tabs.length].getAttribute("data-tab"), true);
    });
  });

  // ── Criações ──────────────────────────────────────────────────────────────────────────
  var C = { kind: "", q: "", items: [], offset: 0, more: false, timer: null, size: localStorage.getItem(KEY_SIZE) || "md" };
  $("p-creations").innerHTML =
    '<div class="oh-lib-tools">' +
    '<div class="oh-search">' + OH.icon("search") + '<label class="oh-sr" for="cq">' + L("Procurar nas criações", "Search creations") + "</label>" +
    '<input id="cq" class="oh-input" type="search" autocomplete="off" placeholder="' + L("Procurar pela descrição ou modelo", "Search by description or model") + '"></div>' +
    '<fieldset class="oh-seg" id="ck"><legend class="oh-sr">' + L("Tipo", "Type") + "</legend>" +
    [["", L("Tudo", "All")], ["image", L("Imagens", "Pictures")], ["video", L("Vídeos", "Videos")], ["audio", L("Áudios", "Audio")]].map(function (k) {
      return '<label><input type="radio" name="ck" value="' + k[0] + '"' + (k[0] === "" ? " checked" : "") + "><span>" + k[1] + "</span></label>";
    }).join("") + "</fieldset>" +
    '<div class="oh-field" style="min-width:150px"><label class="oh-label oh-small" for="csize">' + L("Tamanho das prévias", "Preview size") + "</label>" +
    '<select id="csize" class="oh-select"><option value="sm">' + L("Pequeno", "Small") + '</option><option value="md">' + L("Médio", "Medium") + '</option><option value="lg">' + L("Grande", "Large") + "</option></select></div>" +
    "</div>" +
    '<p id="ccount" class="oh-muted oh-small" aria-live="polite"></p>' +
    '<div id="clist"></div><div class="oh-row" style="justify-content:center;margin-top:16px"><button type="button" class="oh-btn" id="cmore" hidden>' + L("Mostrar mais", "Show more") + "</button></div>";
  $("csize").value = C.size;

  function kindOf(item) {
    if (/^audio/.test(item.mode)) return "audio";
    if (item.mode === "video") return "video";
    return "image";
  }
  function kindLabel(k) { return { image: L("Imagem", "Picture"), video: L("Vídeo", "Video"), audio: L("Áudio", "Audio") }[k]; }
  function when(ts) {
    var d = new Date(ts);
    if (isNaN(d)) return ts || "";
    return d.toLocaleString(pt ? "pt-BR" : undefined, { dateStyle: "short", timeStyle: "short" });
  }
  function modelText(m) {
    if (!m) return "";
    if (m.indexOf("local/") === 0) return (m === "local/z-image-turbo" ? "Z-Image Turbo" : m.slice(6)) + L(" · neste computador", " · this computer");
    return m;
  }
  function card(item, i) {
    var url = (item.media_urls || [])[0], k = kindOf(item), inner;
    if (item.running) inner = '<span class="oh-card-state"><span><span class="oh-spinner" style="margin:0 auto 8px;display:block"></span>' + L("Criando…", "Creating…") + "</span></span>";
    else if (!url) inner = '<span class="oh-card-state"><span>' + OH.icon("error", ' style="width:28px;height:28px"') + "<br>" + L("Não deu certo", "Did not work") + "</span></span>";
    else if (k === "video") inner = '<video src="' + esc(url) + '#t=0.1" muted preload="metadata" playsinline></video>';
    else if (k === "audio") inner = '<span class="oh-card-state">' + OH.icon("audio", ' style="width:40px;height:40px"') + "</span>";
    else inner = '<img src="' + esc(url) + '" alt="" loading="lazy">';
    var title = item.prompt || L("Sem descrição", "No description");
    return '<li class="oh-card"><button type="button" class="oh-card-open" data-i="' + i + '" aria-label="' + esc(kindLabel(k) + " — " + L("abrir: ", "open: ") + title) + '">' + inner +
      '<span class="oh-card-kind"><span class="oh-tag oh-tag--unknown oh-tag--plain" style="background:var(--oh-surface)">' + kindLabel(k) + "</span></span></button>" +
      '<div class="oh-card-body"><p class="oh-card-title">' + esc(title) + '</p><p class="oh-card-meta">' + esc(when(item.ts)) + (item.model ? " · " + esc(modelText(item.model)) : "") + "</p>" +
      (url && !item.running ? '<div class="oh-card-actions"><a class="oh-btn oh-btn--sm oh-btn--ghost" href="' + esc(url) + '" download aria-label="' + esc(L("Baixar: ", "Download: ") + title) + '">' + OH.icon("download") + L("Baixar", "Download") + "</a></div>" : "") +
      "</div></li>";
  }
  function loadCreations(append) {
    if (!append) { C.offset = 0; C.items = []; }
    var qs = "limit=40&offset=" + C.offset + "&audio=1" + (C.kind ? "&kind=" + C.kind : "") + (C.q ? "&q=" + encodeURIComponent(C.q) : "");
    return OH.api("/studio/api/history?" + qs).then(function (d) {
      C.items = C.items.concat(d.items); C.offset += d.items.length; C.more = d.items.length === 40;
      renderCreations();
      clearTimeout(C.timer);
      if (C.items.some(function (x) { return x.running; })) C.timer = setTimeout(function () { refreshRunning(); }, 5000);
    }).catch(function (e) {
      $("clist").innerHTML = '<div class="oh-note oh-note--err">' + OH.icon("error") + "<div><strong>" + L("Não foi possível abrir a biblioteca", "Could not open the library") + "</strong>" + esc(OH.errText(e.message)) +
        '<div class="oh-row"><button type="button" class="oh-btn" id="cretry">' + L("Tentar de novo", "Try again") + "</button></div></div></div>";
      $("cretry").onclick = function () { loadCreations(); };
    });
  }
  // atualiza só os que estavam em andamento, sem perder a rolagem
  function refreshRunning() {
    var ids = C.items.filter(function (x) { return x.running; }).map(function (x) { return x.trace_id; });
    Promise.all(ids.map(function (id) { return OH.api("/studio/api/history?job=" + encodeURIComponent(id)).catch(function () { return { items: [] }; }); })).then(function (rs) {
      var changed = false;
      rs.forEach(function (r) {
        var it = r.items[0];
        if (!it) return;
        C.items.forEach(function (x, i) { if (x.trace_id === it.trace_id && x.running !== it.running) { C.items[i] = it; changed = true; } });
      });
      if (changed) { renderCreations(); OH.announce(L("Uma criação terminou.", "A creation finished.")); }
      if (C.items.some(function (x) { return x.running; })) C.timer = setTimeout(refreshRunning, 5000);
    });
  }
  function renderCreations() {
    var box = $("clist");
    $("cmore").hidden = !C.more;
    if (!C.items.length) {
      var filtered = C.kind || C.q;
      box.innerHTML = '<div class="oh-empty">' + OH.icon(filtered ? "search" : "folder") + "<h3>" +
        (filtered ? L("Nada encontrado com esse filtro", "Nothing matches this filter") : L("Ainda não há criações", "No creations yet")) + "</h3><p>" +
        (filtered ? L("Mude o tipo ou a busca. Suas outras criações continuam aqui.", "Change the type or the search. Your other creations are still here.")
                  : L("Quando você criar uma imagem, vídeo ou áudio, ele aparece aqui automaticamente.", "When you create a picture, video or audio, it shows up here automatically.")) + "</p>" +
        (filtered ? '<button type="button" class="oh-btn" id="cclear">' + L("Limpar filtro e busca", "Clear filter and search") + "</button>"
                  : '<a class="oh-btn oh-btn--primary" href="/studio/create/image">' + L("Criar a primeira imagem", "Create your first picture") + "</a>") + "</div>";
      var c = $("cclear");
      if (c) c.onclick = function () { $("cq").value = ""; C.q = ""; document.querySelector('input[name="ck"][value=""]').checked = true; C.kind = ""; loadCreations(); $("cq").focus(); };
      $("ccount").textContent = "";
      return;
    }
    box.innerHTML = '<ul class="oh-media" data-size="' + C.size + '">' + C.items.map(card).join("") + "</ul>";
    $("ccount").textContent = C.items.length + (C.more ? "+" : "") + (C.items.length === 1 ? L(" criação", " creation") : L(" criações", " creations"));
    box.querySelectorAll("[data-i]").forEach(function (b) { b.onclick = function () { openViewer(C.items[+b.getAttribute("data-i")], b); }; });
  }
  var qTimer;
  $("cq").addEventListener("input", function () { clearTimeout(qTimer); qTimer = setTimeout(function () { C.q = $("cq").value.trim(); loadCreations(); }, 250); });
  $("ck").addEventListener("change", function () { C.kind = document.querySelector('input[name="ck"]:checked').value; loadCreations(); });
  $("csize").addEventListener("change", function () { C.size = $("csize").value; localStorage.setItem(KEY_SIZE, C.size); renderCreations(); });
  $("cmore").addEventListener("click", function () { loadCreations(true); });

  // ── visualização ampliada ─────────────────────────────────────────────────────────────
  function openViewer(item, opener) {
    var url = (item.media_urls || [])[0], k = kindOf(item), dlg = $("viewer");
    var media = !url ? '<p class="oh-muted" style="color:#ddd;padding:24px">' + (item.running ? L("Ainda criando…", "Still creating…") : esc(OH.errText(item.error) || L("Esta criação falhou.", "This creation failed."))) + "</p>"
      : k === "video" ? '<video src="' + esc(url) + '" controls playsinline></video>'
      : k === "audio" ? '<audio src="' + esc(url) + '" controls></audio>'
      : '<img src="' + esc(url) + '" alt="' + esc(item.prompt || "") + '">';
    var reuse = "";
    if (item.prompt && !item.running) {
      reuse = k === "image" ? '<button type="button" class="oh-btn" id="vreuse">' + OH.icon("reuse") + L("Criar de novo com esta descrição", "Create again with this description") + "</button>"
        : k === "video" && item.params ? '<a class="oh-btn" href="/studio?kind=video&tab=text_to_video" id="vreuseV">' + OH.icon("reuse") + L("Usar a descrição em um vídeo novo", "Use the description in a new video") + "</a>" : "";
    }
    var more = (item.media_urls || []).length > 1 ? '<p class="oh-muted oh-small">' + L("Esta criação tem " + item.media_urls.length + " arquivos:", "This creation has " + item.media_urls.length + " files:") + "</p>" +
      item.media_urls.map(function (u, i) { return '<a class="oh-btn oh-btn--sm" href="' + esc(u) + '" download>' + OH.icon("download") + L("Arquivo ", "File ") + (i + 1) + "</a>"; }).join(" ") : "";
    dlg.innerHTML = '<div class="oh-dialog-head"><h2 id="viewer-h">' + kindLabel(k) + "</h2>" +
      '<button type="button" class="oh-btn oh-btn--ghost oh-btn--icon" data-oh-close aria-label="' + OH.t("close") + '">' + OH.icon("close") + "</button></div>" +
      '<div class="oh-viewer"><div class="oh-viewer-media">' + media + "</div>" +
      '<div class="oh-viewer-info"><dl>' +
      "<dt>" + L("Descrição", "Description") + "</dt><dd>" + esc(item.prompt || "—") + "</dd>" +
      "<dt>" + L("Criada em", "Created") + "</dt><dd>" + esc(when(item.ts)) + "</dd>" +
      (item.model ? "<dt>" + L("Modelo", "Model") + "</dt><dd>" + esc(modelText(item.model)) + "</dd>" : "") + "</dl>" +
      '<div class="oh-viewer-actions">' +
      (url ? '<a class="oh-btn oh-btn--primary" href="' + esc(url) + '" download>' + OH.icon("download") + L("Baixar para o computador", "Download to this computer") + "</a>" : "") +
      more + reuse +
      '<button type="button" class="oh-btn oh-btn--ghost" data-oh-close>' + OH.icon("arrowLeft") + L("Voltar para a lista", "Back to the list") + "</button></div>" +
      '<p class="oh-muted oh-small">' + L("“Baixar” salva uma cópia na pasta de downloads. O original continua aqui.", "“Download” saves a copy to your downloads folder. The original stays here.") + "</p></div></div>";
    var rb = $("vreuse");
    if (rb) rb.onclick = function () {
      var draft = {}; try { draft = JSON.parse(localStorage.getItem("oh_img_draft") || "{}"); } catch (e) {}
      draft.prompt = item.prompt;
      localStorage.setItem("oh_img_draft", JSON.stringify(draft));
      location.href = "/studio/create/image";
    };
    var rv = $("vreuseV");
    if (rv) rv.onclick = function () { sessionStorage.setItem("oh_prefill_prompt", item.prompt); };
    OH.openDialog(dlg, opener);
  }

  // ── Arquivos enviados ─────────────────────────────────────────────────────────────────
  var F = { loaded: false, folder: "", folders: [], files: [] };
  $("p-files").innerHTML =
    '<div class="oh-lib-tools"><div class="oh-crumbs" id="crumbs" style="flex:1"></div>' +
    '<label class="oh-btn oh-btn--primary" for="fup" tabindex="0" id="fupl">' + OH.icon("plus") + L("Enviar arquivo", "Upload a file") + "</label>" +
    '<input type="file" id="fup" accept="image/*,video/*,audio/*" class="oh-sr">' +
    '<button type="button" class="oh-btn" id="fnew">' + OH.icon("folder") + L("Nova pasta", "New folder") + "</button></div>" +
    '<p class="oh-muted oh-small" style="margin-bottom:12px">' + L("Fotos, vídeos e áudios que você enviou para usar como referência. Eles ficam só neste computador até você usá-los em um modelo na nuvem.",
      "Photos, videos and audio you uploaded as references. They stay on this computer until you use them with a cloud model.") + "</p>" +
    '<div id="fmsg" aria-live="polite"></div><div id="flist"></div>';
  $("fupl").addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); $("fup").click(); } });
  function loadFiles() {
    F.loaded = true;
    return Promise.all([OH.api("/studio/api/folders"), OH.api("/studio/api/uploads?limit=200" + (F.folder ? "&folder=" + encodeURIComponent(F.folder) : ""))]).then(function (r) {
      F.folders = r[0].folders; F.files = F.folder ? r[1].items : r[1].items.filter(function (x) { return !x.folder_id; });
      renderFiles();
    }).catch(function (e) { $("flist").innerHTML = '<div class="oh-note oh-note--err">' + OH.icon("error") + "<div>" + esc(OH.errText(e.message)) + "</div></div>"; });
  }
  function folderById(id) { return F.folders.filter(function (f) { return f.id === id; })[0]; }
  function renderFiles() {
    var trail = [], f = F.folder && folderById(F.folder);
    while (f) { trail.unshift(f); f = f.parent_id && folderById(f.parent_id); }
    $("crumbs").innerHTML = '<button type="button" class="oh-btn oh-btn--ghost oh-btn--sm" data-go="">' + L("Todos os arquivos", "All files") + "</button>" +
      trail.map(function (t) { return '<span aria-hidden="true">›</span><button type="button" class="oh-btn oh-btn--ghost oh-btn--sm" data-go="' + t.id + '"' + (t.id === F.folder ? ' aria-current="location"' : "") + ">" + esc(t.name) + "</button>"; }).join("");
    $("crumbs").querySelectorAll("[data-go]").forEach(function (b) { b.onclick = function () { F.folder = b.getAttribute("data-go"); loadFiles(); }; });
    var subs = F.folders.filter(function (x) { return (x.parent_id || "") === F.folder; });
    var html = "";
    if (subs.length) html += '<ul class="oh-tools" style="margin-bottom:16px">' + subs.map(function (s) {
      return '<li><button type="button" class="oh-tool" style="width:100%;text-align:left;font:inherit;cursor:pointer" data-open="' + s.id + '">' + OH.icon("folder") +
        "<span><b>" + esc(s.name) + '</b><span class="oh-muted">' + s.uploads + (s.uploads === 1 ? L(" arquivo", " file") : L(" arquivos", " files")) + "</span></span></button></li>";
    }).join("") + "</ul>";
    if (F.files.length) html += '<ul class="oh-files">' + F.files.map(function (x, i) {
      var th = x.media_type === "image" ? '<img src="' + esc(x.url) + '" alt="" loading="lazy">' : x.media_type === "video" ? '<video src="' + esc(x.url) + '#t=0.1" muted preload="metadata"></video>' : OH.icon("audio");
      return '<li class="oh-file"><span class="oh-file-thumb">' + th + '</span><span class="oh-file-name">' + esc(x.filename || L("Arquivo sem nome", "Unnamed file")) +
        '<br><span class="oh-muted oh-small">' + esc(when(x.ts)) + "</span></span>" +
        '<a class="oh-btn oh-btn--sm oh-btn--ghost" href="' + esc(x.url) + '" download aria-label="' + esc(L("Baixar ", "Download ") + (x.filename || "")) + '">' + OH.icon("download") + '<span class="oh-btn-label">' + L("Baixar", "Download") + "</span></a>" +
        '<button type="button" class="oh-btn oh-btn--sm oh-btn--danger" data-del="' + i + '" aria-label="' + esc(L("Excluir ", "Delete ") + (x.filename || "")) + '">' + OH.icon("trash") + '<span class="oh-btn-label">' + L("Excluir", "Delete") + "</span></button></li>";
    }).join("") + "</ul>";
    if (!html) html = '<div class="oh-empty">' + OH.icon("folder") + "<h3>" + (F.folder ? L("Esta pasta está vazia", "This folder is empty") : L("Nenhum arquivo enviado ainda", "No files uploaded yet")) + "</h3><p>" +
      L("Envie uma foto, vídeo ou áudio para usar depois como referência.", "Upload a photo, video or audio to use later as a reference.") + "</p></div>";
    if (F.folder) html += '<div class="oh-row" style="margin-top:16px"><button type="button" class="oh-btn oh-btn--danger oh-btn--sm" id="fdel">' + OH.icon("trash") + L("Excluir esta pasta (os arquivos vão para a pasta de cima)", "Delete this folder (files move up one level)") + "</button></div>";
    $("flist").innerHTML = html;
    $("flist").querySelectorAll("[data-open]").forEach(function (b) { b.onclick = function () { F.folder = b.getAttribute("data-open"); loadFiles(); }; });
    $("flist").querySelectorAll("[data-del]").forEach(function (b) {
      b.onclick = function () {
        var x = F.files[+b.getAttribute("data-del")];
        confirmAsk(L("Excluir este arquivo?", "Delete this file?"), L("“" + (x.filename || "arquivo") + "” será apagado deste computador. Criações feitas com ele não são afetadas.", "“" + (x.filename || "file") + "” will be removed from this computer. Creations made with it are not affected."),
          L("Excluir arquivo", "Delete file"), b, function () {
            return OH.api("/studio/api/uploads/" + x.id, { method: "DELETE" }).then(function () { msg("ok", L("Arquivo excluído.", "File deleted.")); return loadFiles(); });
          });
      };
    });
    var fd = $("fdel");
    if (fd) fd.onclick = function () {
      var cur = folderById(F.folder);
      confirmAsk(L("Excluir a pasta?", "Delete the folder?"), L("A pasta “" + cur.name + "” some; os arquivos dentro dela não são apagados, vão para a pasta de cima.", "The folder “" + cur.name + "” goes away; files inside are not deleted, they move up one level."),
        L("Excluir pasta", "Delete folder"), fd, function () {
          return OH.api("/studio/api/folders/" + cur.id, { method: "DELETE" }).then(function () { F.folder = cur.parent_id || ""; msg("ok", L("Pasta excluída.", "Folder deleted.")); return loadFiles(); });
        });
    };
  }
  function msg(kind, text) {
    $("fmsg").innerHTML = '<div class="oh-note oh-note--' + kind + '" style="margin-bottom:12px">' + OH.icon(kind === "ok" ? "check" : "error") + "<div>" + esc(text) + "</div></div>";
  }
  $("fup").addEventListener("change", function () {
    var file = $("fup").files[0];
    if (!file) return;
    var fd = new FormData();
    fd.append("file", file); fd.append("drive", "true"); if (F.folder) fd.append("folder_id", F.folder);
    msg("info", L("Enviando “" + file.name + "”…", "Uploading “" + file.name + "”…"));
    OH.api("/studio/api/uploads", { method: "POST", body: fd }).then(function () { msg("ok", L("Arquivo enviado.", "File uploaded.")); $("fup").value = ""; return loadFiles(); })
      .catch(function (e) { msg("err", OH.errText(e.message)); $("fup").value = ""; });
  });
  $("fnew").addEventListener("click", function () {
    var dlg = $("ask");
    dlg.innerHTML = '<form method="dialog" id="nf"><div class="oh-dialog-head"><h2 id="ask-h">' + L("Nova pasta", "New folder") + "</h2></div>" +
      '<div class="oh-dialog-body"><div class="oh-field" id="nff"><label class="oh-label" for="nfname">' + L("Nome da pasta", "Folder name") + "</label>" +
      '<input id="nfname" class="oh-input" maxlength="100" autofocus aria-describedby="nferr"><p class="oh-error" id="nferr"></p></div></div>' +
      '<div class="oh-dialog-foot"><button type="button" class="oh-btn" data-oh-close>' + OH.t("cancel") + '</button><button type="submit" class="oh-btn oh-btn--primary">' + L("Criar pasta", "Create folder") + "</button></div></form>";
    OH.openDialog(dlg, $("fnew"));
    $("nf").addEventListener("submit", function (e) {
      e.preventDefault();
      var name = $("nfname").value.trim();
      if (!name) { $("nff").classList.add("is-invalid"); $("nferr").textContent = L("Escreva um nome para a pasta.", "Type a name for the folder."); $("nfname").focus(); return; }
      OH.api("/studio/api/folders", { json: { name: name, parent_id: F.folder || null } }).then(function () { dlg.close(); msg("ok", L("Pasta criada.", "Folder created.")); loadFiles(); })
        .catch(function (er) { $("nff").classList.add("is-invalid"); $("nferr").textContent = OH.errText(er.message); });
    });
  });

  // confirmação genérica: Cancelar mantém tudo como estava
  function confirmAsk(title, text, action, opener, run) {
    var dlg = $("ask");
    dlg.innerHTML = '<div class="oh-dialog-head"><h2 id="ask-h">' + esc(title) + '</h2></div><div class="oh-dialog-body"><p>' + esc(text) + '</p><p class="oh-error" id="askerr"></p></div>' +
      '<div class="oh-dialog-foot"><button type="button" class="oh-btn" data-oh-close autofocus>' + OH.t("cancel") + '</button><button type="button" class="oh-btn oh-btn--danger" id="askgo">' + OH.icon("trash") + esc(action) + "</button></div>";
    OH.openDialog(dlg, opener);
    $("askgo").onclick = function () {
      run().then(function () { dlg.close(); }).catch(function (e) { var er = $("askerr"); er.style.display = "flex"; er.textContent = OH.errText(e.message); });
    };
  }

  // ── Vozes ─────────────────────────────────────────────────────────────────────────────
  var V = { loaded: false };
  function loadVoices() {
    V.loaded = true;
    OH.api("/studio/api/voices").then(function (d) {
      var box = $("p-voices");
      if (!d.voices.length) {
        box.innerHTML = '<div class="oh-empty" style="margin-top:16px">' + OH.icon("mic") + "<h3>" + L("Nenhuma voz salva", "No saved voices") + "</h3><p>" +
          L("Vozes clonadas aparecem aqui. Clonar uma voz usa a nuvem, exige conta e tem o custo mostrado antes de confirmar. O microfone só é ligado se você pedir.",
            "Cloned voices show up here. Cloning uses the cloud, needs an account and shows its cost before you confirm. The microphone turns on only if you ask.") + "</p>" +
          '<a class="oh-btn" href="/studio?kind=audio&tab=tts">' + L("Abrir Narração", "Open Narration") + "</a></div>";
        return;
      }
      box.innerHTML = '<ul class="oh-files" style="margin-top:16px">' + d.voices.map(function (v, i) {
        return '<li class="oh-file"><span class="oh-file-thumb">' + OH.icon("mic") + '</span><span class="oh-file-name"><b>' + esc(v.name) + "</b>" +
          (v.sample_url ? '<br><audio src="' + esc(v.sample_url) + '" controls preload="none" style="max-width:100%"></audio>' : "") + "</span>" +
          '<button type="button" class="oh-btn oh-btn--sm oh-btn--danger" data-vdel="' + i + '">' + OH.icon("trash") + '<span class="oh-btn-label">' + L("Excluir", "Delete") + "</span></button></li>";
      }).join("") + "</ul>";
      box.querySelectorAll("[data-vdel]").forEach(function (b) {
        b.onclick = function () {
          var v = d.voices[+b.getAttribute("data-vdel")];
          confirmAsk(L("Excluir esta voz?", "Delete this voice?"), L("A voz “" + v.name + "” sai da lista deste app.", "The voice “" + v.name + "” is removed from this app's list."), L("Excluir voz", "Delete voice"), b, function () {
            return OH.api("/studio/api/voices/" + v.id, { method: "DELETE" }).then(function () { V.loaded = false; loadVoices(); });
          });
        };
      });
    }).catch(function (e) { $("p-voices").innerHTML = '<div class="oh-note oh-note--err" style="margin-top:16px">' + OH.icon("error") + "<div>" + esc(OH.errText(e.message)) + "</div></div>"; });
  }

  // ── início ────────────────────────────────────────────────────────────────────────────
  var startTab = { files: "files", voices: "voices" }[params.get("tab")] || "creations";
  selectTab(startTab);
  loadCreations().then(function () {
    var want = params.get("open"), wantUrl = params.get("url");
    if (!want && !wantUrl) return;
    var hit = C.items.filter(function (x) { return x.trace_id === want || (wantUrl && (x.media_urls || []).indexOf(wantUrl) >= 0); })[0];
    var go = hit ? Promise.resolve(hit) : want ? OH.api("/studio/api/history?job=" + encodeURIComponent(want)).then(function (d) { return d.items[0]; }) : Promise.resolve(null);
    go.then(function (it) { if (it) openViewer(it, $("t-creations")); });
  });
})();
