/* Ferramentas: todas as funções do app por finalidade, com busca por palavras do dia a dia. Endereço: /studio/tools
   (os endereços diretos /studio/tools/<ferramenta> continuam abrindo cada ferramenta). */
(function () {
  "use strict";
  var OH = window.OH, pt = OH.pt, esc = OH.esc;
  function L(a, b) { return pt ? a : b; }
  OH.title(L("Ferramentas", "Tools"));
  OH.mountHeader(location.hash === "#editar" ? "edit" : "tools");
  var main = document.getElementById("conteudo");

  main.innerHTML =
    '<h1 id="h-tools">' + L("Todas as ferramentas", "Every tool") + "</h1>" +
    '<p class="oh-muted" style="margin-top:8px;max-width:70ch">' + L("Organizadas pelo que você quer fazer. A primeira de cada grupo é a mais indicada para começar. Os nomes técnicos também funcionam na busca.",
      "Grouped by what you want to do. The first in each group is the best place to start. Technical names work in the search too.") + "</p>" +
    '<div class="oh-toolbar"><div class="oh-search">' + OH.icon("search") + '<label class="oh-sr" for="q">' + L("Procurar uma ferramenta", "Find a tool") + "</label>" +
    '<input id="q" class="oh-input" type="search" autocomplete="off" placeholder="' + L("Ex.: melhorar foto, legenda, dublar, lip sync", "E.g. sharpen photo, captions, dub, lip sync") + '"></div>' +
    '<button type="button" class="oh-btn" id="clear" hidden>' + OH.icon("close") + L("Limpar busca", "Clear search") + "</button></div>" +
    '<nav class="oh-jump" aria-label="' + L("Grupos", "Groups") + '">' + OH.GROUPS.map(function (g) {
      return '<a class="oh-btn oh-btn--sm" href="#' + g.id + '">' + OH.icon(g.icon) + esc(g.n[pt ? 0 : 1]) + "</a>";
    }).join("") + "</nav>" +
    '<p id="count" class="oh-muted oh-small" aria-live="polite" style="margin-top:12px"></p>' +
    '<div id="groups"></div>';

  var q = document.getElementById("q"), clear = document.getElementById("clear");
  function render() {
    var hits = OH.searchTools(q.value), ids = {};
    hits.forEach(function (t) { ids[t.id] = 1; });
    var html = OH.GROUPS.map(function (g) {
      var items = OH.TOOLS.filter(function (t) { return t.g === g.id && ids[t.id]; });
      if (!items.length) return "";
      return '<section class="oh-group" id="' + g.id + '" aria-labelledby="g-' + g.id + '">' +
        '<div class="oh-group-head"><span class="oh-task-icon">' + OH.icon(g.icon) + '</span><div><h2 id="g-' + g.id + '">' + esc(g.n[pt ? 0 : 1]) + "</h2><p>" + esc(g.d[pt ? 0 : 1]) + "</p></div></div>" +
        '<ul class="oh-tools">' + items.map(function (t) {
          var h = OH.toolLink(t);
          if (t.rec && !q.value.trim()) h = h.replace("</b>", '</b><span class="oh-badge-rec" style="display:inline-block;margin:4px 0">' + L("Indicado para começar", "Best place to start") + "</span>");
          return "<li>" + h + "</li>";
        }).join("") + "</ul></section>";
    }).join("");
    document.getElementById("groups").innerHTML = html ||
      '<div class="oh-empty" style="margin-top:24px">' + OH.icon("search") + "<h3>" + L("Nenhuma ferramenta encontrada", "No tool found") + "</h3>" +
      "<p>" + L("Tente outra palavra, por exemplo “vídeo”, “voz” ou “foto”.", "Try another word, e.g. “video”, “voice” or “photo”.") + "</p>" +
      '<div class="oh-row" style="justify-content:center"><button type="button" class="oh-btn" id="clear2">' + L("Limpar busca", "Clear search") + "</button>" +
      '<a class="oh-btn oh-btn--ghost" href="/studio/agent">' + OH.icon("chat") + L("Descrever ao assistente", "Describe it to the assistant") + "</a></div>" +
      '<p class="oh-muted oh-small" style="margin-top:8px">' + L("O assistente roda na nuvem e pede confirmação antes de criar.", "The assistant runs in the cloud and asks before creating anything.") + "</p></div>";
    var c2 = document.getElementById("clear2");
    if (c2) c2.onclick = reset;
    clear.hidden = !q.value;
    document.getElementById("count").textContent = q.value.trim()
      ? (hits.length === 1 ? L("1 ferramenta encontrada", "1 tool found") : L(hits.length + " ferramentas encontradas", hits.length + " tools found"))
      : "";
  }
  function reset() { q.value = ""; render(); q.focus(); }
  q.addEventListener("input", render);
  clear.addEventListener("click", reset);
  document.addEventListener("keydown", function (e) {
    if (e.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) { e.preventDefault(); q.focus(); }
  });
  var initial = new URLSearchParams(location.search).get("q");
  if (initial) q.value = initial;
  render();
  if (location.hash) { var target = document.getElementById(location.hash.slice(1)); if (target) target.scrollIntoView(); }
})();
