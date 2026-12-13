/* Central de APIs — conecte, teste, troque e remova a chave de cada provedor de IA.
   Tudo vem de /studio/api/hub (hub_routes.py). Testar uma chave usa uma chamada gratuita do provedor (listar modelos
   ou ver a conta): nunca cria nada e nunca cobra. Endereço: /studio/integrations (?p=<provedor> abre um deles). */
(function () {
  "use strict";
  var OH = window.OH, pt = OH.pt, esc = OH.esc;
  function L(a, b) { return pt ? a : b; }
  OH.title(L("Central de APIs", "Connections"));
  OH.mountHeader("settings");
  var main = document.getElementById("conteudo");
  var $ = function (id) { return document.getElementById(id); };
  var S = { list: [], hosted: false, open: new URLSearchParams(location.search).get("p") || "" };

  var CAPS = {
    image: [L("Imagens", "Pictures"), "image"], video: [L("Vídeos", "Videos"), "video"], chat: [L("Texto e assistente", "Text and assistant"), "chat"],
    speech: [L("Texto para fala", "Text to speech"), "audio"], transcribe: [L("Transcrição", "Transcription"), "mic"],
    music: [L("Música", "Music"), "audio"], voice_change: [L("Troca de voz", "Voice change"), "mic"],
    lipsync: [L("Sincronia labial", "Lip sync"), "lips"], face_swap: [L("Troca de rosto", "Face swap"), "face"]
  };
  // o que é grátis e o que é cobrado, em português (o servidor manda em inglês)
  var TIER_PT = {
    videorouter: "Pago por uso com o saldo da sua conta VideoRouter; cada modelo mostra o preço.",
    openrouter: "Modelos de texto marcados “:free” não cobram (com limite diário); imagens e vídeos são pagos.",
    vercel: "Pago por uso com o saldo do AI Gateway da Vercel; contas novas recebem crédito mensal.",
    gemini: "Nível gratuito com limites por minuto e por dia para texto, voz e algumas imagens; Veo e Imagen são pagos.",
    openai: "Pago por uso com o saldo da sua conta OpenAI.",
    elevenlabs: "O plano gratuito tem uma cota mensal de caracteres; música e clonagem de voz exigem plano pago.",
    groq: "Plano gratuito com limite de pedidos por minuto e por dia; não pede cartão.",
    huggingface: "Cada conta recebe poucos créditos grátis por mês; depois disso o uso é cobrado pela Hugging Face.",
    fal: "Pago por uso com o saldo da sua conta fal.ai; cada modelo mostra o preço.",
    replicate: "Pago por uso com o saldo da sua conta Replicate; cada modelo mostra o preço.",
    together: "Pago por uso com o saldo da sua conta Together; cada modelo mostra o preço.",
    runware: "Pago por imagem com o saldo da Runware (contas novas recebem créditos de teste)."
  };

  main.innerHTML =
    '<div class="oh-section-head" style="margin-bottom:8px"><h1 style="flex:1">' + L("Central de APIs", "Connections") + "</h1>" +
    '<a class="oh-btn" href="/settings">' + OH.icon("settings") + L("Configurações", "Settings") + "</a></div>" +
    '<p class="oh-muted">' + L("Conecte suas próprias chaves. Cada modelo da nuvem usa a chave do provedor dele, e o preço aparece antes de criar. Testar uma chave nunca cria nada e nunca cobra.",
      "Connect your own keys. Each cloud model uses its provider's key, and the price shows before you create. Checking a key never creates anything and never charges.") + "</p>" +
    '<p class="oh-muted oh-small" id="where-keys"></p>' +
    '<div class="oh-row" id="sum" style="margin:16px 0" aria-live="polite"></div>' +
    '<div id="list" class="oh-hub-list"><p class="oh-muted">' + L("Carregando…", "Loading…") + "</p></div>" +
    '<dialog class="oh-dialog" id="ask" aria-labelledby="ask-h"></dialog>';

  function load() {
    return OH.api("/studio/api/hub").then(function (d) {
      S.list = d.providers || []; S.hosted = !!d.hosted;
      $("where-keys").textContent = S.hosted
        ? L("Neste servidor compartilhado, as chaves ficam só no seu navegador (cookie protegido).", "On this shared server, keys stay only in your browser (protected cookie).")
        : L("As chaves ficam neste computador, na pasta de dados do app (no Windows, criptografadas com a sua conta do Windows), e só são enviadas ao próprio provedor.",
            "Keys stay on this computer, in the app's data folder (on Windows, encrypted with your Windows account), and are only sent to that provider.");
      render();
    }).catch(function (e) {
      $("list").innerHTML = '<div class="oh-note oh-note--err">' + OH.icon("error") + "<div><strong>" + L("Não foi possível carregar", "Could not load") + "</strong>" + esc(OH.errText(e.message)) + "</div></div>";
    });
  }

  function state(p) {
    if (!p.connected) return ["off", L("Não conectado", "Not connected")];
    if (p.status.ok === true) return ["ok", L("Conectado e funcionando", "Connected and working")];
    if (p.status.ok === false) return ["bad", L("Chave recusada", "Key refused")];
    return ["unk", p.source === "env" ? L("Conectado (variável de ambiente) · não testado", "Connected (environment variable) · not checked") : L("Conectado · não testado", "Connected · not checked")];
  }
  function sourceText(p) {
    var end = p.key_hint ? L(" · termina em ", " · ends in ") + p.key_hint : "";
    if (p.source === "saved") return L("Chave salva neste computador", "Key saved on this computer") + end;
    if (p.source === "cookie") return L("Chave salva neste navegador", "Key saved in this browser") + end;
    if (p.source === "env") return L("Chave vinda de uma variável de ambiente", "Key from an environment variable") + end;
    return "";
  }

  function render() {
    var on = S.list.filter(function (p) { return p.connected; });
    var ok = on.filter(function (p) { return p.status.ok === true; }).length;
    $("sum").innerHTML = '<span class="oh-tag oh-tag--plain">' + on.length + " " + L("de ", "of ") + S.list.length + L(" conectados", " connected") + "</span>" +
      '<span class="oh-tag oh-tag--local">' + ok + L(" funcionando", " working") + "</span>";
    $("list").innerHTML = S.list.map(card).join("");
    S.list.forEach(wire);
  }

  function card(p) {
    var st = state(p), tier = p.free_tier ? OH.costTag("quota", L("Grátis com limites", "Free with limits")) : OH.costTag("paid", L("Pago por uso", "Pay per use"));
    var caps = p.capabilities.map(function (c) { return CAPS[c] ? '<span class="oh-tag oh-tag--plain">' + OH.icon(CAPS[c][1]) + esc(CAPS[c][0]) + "</span>" : ""; }).join("");
    var m = p.models, groups = [["image", L("Imagens", "Pictures")], ["video", L("Vídeos", "Videos")], ["chat", L("Texto", "Text")],
      ["speech", L("Vozes", "Voices")], ["transcribe", L("Transcrição", "Transcription")], ["music", L("Música", "Music")]];
    var count = groups.reduce(function (n, g) { return n + (m[g[0]] || []).length; }, 0);
    var models = groups.filter(function (g) { return (m[g[0]] || []).length; }).map(function (g) {
      return "<dt>" + g[1] + "</dt><dd>" + m[g[0]].map(esc).join(", ") + "</dd>";
    }).join("");
    var id = p.id;
    return '<section class="oh-panel oh-hub" id="hub-' + id + '" aria-labelledby="hub-' + id + '-h">' +
      '<div class="oh-hub-head"><h2 id="hub-' + id + '-h">' + esc(p.name) + "</h2>" +
      '<span class="oh-hub-state oh-hub-state--' + st[0] + '">' + esc(st[1]) + "</span></div>" +
      '<div class="oh-row" style="gap:6px;margin:8px 0">' + tier + (p.default ? '<span class="oh-tag oh-tag--plain">' + L("Principal", "Main") + "</span>" : "") + "</div>" +
      '<p class="oh-muted oh-small">' + esc(pt && TIER_PT[id] || p.tier_note) + "</p>" +
      '<div class="oh-row" style="gap:6px;margin:10px 0">' + caps + "</div>" +
      (count ? '<details class="oh-hub-models"' + (S.open === id ? " open" : "") + "><summary>" + L("Modelos disponíveis", "Available models") + " (" + count + ")</summary><dl>" + models + "</dl></details>"
        : p.capabilities.some(function (c) { return c === "image" || c === "video" || c === "chat"; })
          ? '<p class="oh-muted oh-small">' + L("A lista de modelos é carregada do provedor e não está disponível agora.", "The model list comes from the provider and is not available right now.") + "</p>" : "") +
      (p.connected ? '<p class="oh-small" style="margin-top:10px">' + esc(sourceText(p)) + (p.status.message ? ' — <span class="oh-muted">' + esc(OH.errText(p.status.message)) + "</span>" : "") + "</p>" : "") +
      '<form class="oh-hub-form" data-form' + (p.connected ? " hidden" : "") + ">" +
      '<div class="oh-field"><label class="oh-label" for="k-' + id + '">' + (p.connected ? L("Nova chave de API", "New API key") : L("Chave de API", "API key")) + "</label>" +
      '<input class="oh-input" id="k-' + id + '" type="password" autocomplete="off" spellcheck="false" placeholder="' + esc(p.placeholder || L("Cole sua chave aqui", "Paste your key here")) + '"></div>' +
      '<p class="oh-error-text oh-small" role="alert" data-err></p>' +
      '<div class="oh-row"><button type="submit" class="oh-btn oh-btn--primary">' + OH.icon("check") + L("Testar e salvar", "Check and save") + "</button>" +
      (p.connected ? '<button type="button" class="oh-btn" data-cancel>' + L("Cancelar", "Cancel") + "</button>" : "") +
      (p.key_url ? '<a class="oh-btn oh-btn--ghost" target="_blank" rel="noopener" href="' + esc(p.key_url) + '">' + OH.icon("external") + L("Obter uma chave", "Get a key") + "</a>" : "") + "</div></form>" +
      (p.connected ? '<div class="oh-row" data-actions style="margin-top:12px">' +
        '<button type="button" class="oh-btn oh-btn--sm" data-check>' + OH.icon("refresh") + L("Testar de novo", "Check again") + "</button>" +
        '<button type="button" class="oh-btn oh-btn--sm" data-replace>' + OH.icon("edit") + L("Trocar chave", "Replace key") + "</button>" +
        (p.source !== "env" ? '<button type="button" class="oh-btn oh-btn--sm oh-btn--danger" data-remove>' + OH.icon("trash") + L("Remover", "Remove") + "</button>" : "") +
        (!p.default ? '<button type="button" class="oh-btn oh-btn--sm oh-btn--ghost" data-default>' + L("Tornar principal", "Make main") + "</button>" : "") +
        "</div>" : "") +
      "</section>";
  }

  function wire(p) {
    var box = $("hub-" + p.id), form = box.querySelector("[data-form]"), err = box.querySelector("[data-err]");
    function busy(on) { box.querySelectorAll("button").forEach(function (b) { b.disabled = on; }); }
    function save(force) {
      var input = form.querySelector("input");
      err.textContent = "";
      busy(true);
      return OH.api("/studio/api/hub/key", { json: { provider: p.id, key: input.value, save_unchecked: !!force } }).then(function (r) {
        input.value = "";
        OH.announce(r.checked ? p.name + L(": chave testada e salva.", ": key checked and saved.") : p.name + L(": chave salva sem teste.", ": key saved without a check."));
        return load();
      }).catch(function (e) {
        busy(false);
        if (e.code === "unchecked") return askUnchecked(p, e.message);
        err.textContent = OH.errText(e.message);
        input.focus();
      });
    }
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (form.querySelector("input").value.trim().length < 8) { err.textContent = L("Cole a chave inteira.", "Paste the whole key."); return; }
      save(false);
    });
    S["save_" + p.id] = save;
    var cancel = box.querySelector("[data-cancel]");
    if (cancel) cancel.onclick = function () { form.hidden = true; box.querySelector("[data-actions]").hidden = false; };
    var replace = box.querySelector("[data-replace]");
    if (replace) replace.onclick = function () { form.hidden = false; box.querySelector("[data-actions]").hidden = true; form.querySelector("input").focus(); };
    var check = box.querySelector("[data-check]");
    if (check) check.onclick = function () {
      busy(true);
      OH.api("/studio/api/hub/check", { json: { provider: p.id } }).then(function (r) {
        OH.announce(p.name + ": " + (r.ok ? L("funcionando.", "working.") : r.ok === false ? L("chave recusada.", "key refused.") : L("não foi possível testar agora.", "could not check now.")));
        return load();
      }).catch(function (e) { busy(false); err.textContent = OH.errText(e.message); });
    };
    var remove = box.querySelector("[data-remove]");
    if (remove) remove.onclick = function () { askRemove(p, remove); };
    var main = box.querySelector("[data-default]");
    if (main) main.onclick = function () {
      OH.api("/studio/api/hub/default", { json: { provider: p.id } }).then(load).catch(function (e) { err.textContent = OH.errText(e.message); });
    };
  }

  function dialog(title, text, goLabel, danger, go, opener) {
    var dlg = $("ask");
    dlg.innerHTML = '<div class="oh-dialog-head"><h2 id="ask-h">' + esc(title) + '</h2><button type="button" class="oh-btn oh-btn--ghost oh-btn--sm" data-oh-close aria-label="' + L("Fechar", "Close") + '">' + OH.icon("close") + "</button></div>" +
      '<div class="oh-dialog-body"><p>' + esc(text) + "</p></div>" +
      '<div class="oh-dialog-foot"><button type="button" class="oh-btn" data-oh-close>' + L("Cancelar", "Cancel") + '</button><button type="button" class="oh-btn ' + (danger ? "oh-btn--danger" : "oh-btn--primary") + '" id="ask-go">' + esc(goLabel) + "</button></div>";
    $("ask-go").onclick = function () { dlg.close("ok"); go(); };
    OH.openDialog(dlg, opener);
  }
  function askRemove(p, opener) {
    dialog(L("Remover a chave de ", "Remove the key of ") + p.name + "?",
      L("Os modelos dele deixam de aparecer até você conectar de novo. Suas criações continuam guardadas.", "Its models stop showing until you connect again. Your creations stay saved."),
      L("Remover", "Remove"), true, function () {
        OH.api("/studio/api/hub/key/" + encodeURIComponent(p.id), { method: "DELETE" }).then(function (r) {
          OH.announce(p.name + L(": chave removida.", ": key removed.") + (r.still_from_env ? L(" Ainda há uma chave na variável de ambiente.", " An environment variable still has a key.") : ""));
          return load();
        });
      }, opener);
  }
  function askUnchecked(p, why) {
    dialog(L("Não deu para testar a chave", "The key could not be checked"),
      L("Não foi possível falar com ", "Could not reach ") + p.name + " (" + OH.errText(why) + "). " +
      L("Você pode salvar assim mesmo e testar depois; até lá ela aparece como “não testado”.", "You can save it anyway and check later; until then it shows as “not checked”."),
      L("Salvar sem testar", "Save without checking"), false, function () { S["save_" + p.id](true); });
  }

  load().then(function () {
    if (S.open && $("hub-" + S.open)) $("hub-" + S.open).scrollIntoView({ block: "start" });
  });
})();
