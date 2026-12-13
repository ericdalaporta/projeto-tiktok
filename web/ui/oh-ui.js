/* Open Higgsfield — peças compartilhadas do redesign: textos (pt-BR e inglês), custo honesto, estado dos modelos
   locais, cabeçalho comum, diálogo acessível e anúncio de status. Sem dependências; carregue depois de /js/i18n.js. */
(function () {
  "use strict";
  var OH = window.OH = window.OH || {};
  OH.pt = window.ohLang === "pt" || (!window.ohLang && /^pt/i.test(navigator.language || ""));

  // ── textos ───────────────────────────────────────────────────────────────────────────
  // Cada entrada: [português do Brasil, inglês]. Outros idiomas usam o inglês, como o resto do app.
  var T = {
    brand: ["Open Higgsfield", "Open Higgsfield"],
    skip: ["Pular para o conteúdo", "Skip to content"],
    navHome: ["Início", "Home"], navShop: ["TikTok Shop", "TikTok Shop"], navImage: ["Imagem", "Image"], navVideo: ["Vídeo", "Video"], navAudio: ["Áudio", "Audio"],
    navEdit: ["Editar", "Edit"], navTools: ["Ferramentas", "Tools"], navMine: ["Minhas criações", "My creations"],
    navSettings: ["Configurações", "Settings"], navAgent: ["Assistente", "Assistant"],
    themeToDark: ["Tema escuro", "Dark theme"], themeToLight: ["Tema claro", "Light theme"],
    themeAria: ["Trocar para o tema {0}", "Switch to {0}"],
    language: ["Idioma", "Language"],
    close: ["Fechar", "Close"], cancel: ["Cancelar", "Cancel"], back: ["Voltar", "Back"],
    // custo
    c_local: ["Neste computador", "On this computer"],
    c_free: ["Grátis", "Free"],
    c_quota: ["Grátis com limite", "Free with a limit"],
    c_preview: ["Grátis durante a prévia", "Free during preview"],
    c_paid: ["Pago", "Paid"],
    c_unknown: ["Preço não informado", "Price not given"],
    c_localReady: ["Neste computador • sem cobrança por geração", "On this computer • no charge per generation"],
    c_freeLong: ["O provedor não anuncia tarifa para este modelo. Pode haver limites de uso.", "The provider lists no fee for this model. Usage limits may apply."],
    c_quotaLong: ["Grátis até um limite definido pelo provedor. O app não recebe o seu saldo: ao passar do limite pode haver cobrança ou bloqueio.", "Free up to a limit set by the provider. The app does not see your balance: past the limit you may be charged or blocked."],
    c_previewLong: ["Grátis por enquanto, enquanto o provedor mantém a prévia. Isso pode mudar sem aviso no app.", "Free for now, while the provider keeps the preview. This can change without notice in the app."],
    c_paidLong: ["Cobrado na sua conta {0}.", "Billed to your {0} account."],
    c_unknownLong: ["O provedor não informou o preço. Confira no site do provedor antes de criar.", "The provider gave no price. Check the provider's site before creating."],
    perImage: ["por imagem", "per image"], perSecond: ["por segundo de vídeo", "per second of video"],
    perSong: ["por música", "per song"], perMinute: ["por minuto", "per minute"], perMTokens: ["por milhão de tokens gerados", "per million output tokens"],
    from: ["a partir de", "from"],
    estimate: ["Custo estimado", "Estimated cost"],
    upTo: ["até {0}", "up to {0}"],
    // modelos locais
    l_ready: ["Pronto neste computador", "Ready on this computer"],
    l_download: ["Falta baixar o modelo", "The model still has to be downloaded"],
    l_downloading: ["Baixando o modelo…", "Downloading the model…"],
    l_engine: ["Falta instalar o motor local", "The local engine is not installed"],
    l_engineManual: ["Falta instalar o motor local (instalação manual)", "The local engine is not installed (manual setup)"],
    l_engineInstalling: ["Instalando o motor local…", "Installing the local engine…"],
    l_ffmpeg: ["Falta configurar o vídeo (FFmpeg)", "Video is not set up (FFmpeg)"],
    l_wan2gp: ["Falta indicar onde está o Wan2GP", "Wan2GP location not set"],
    l_unknown: ["Não foi possível verificar este computador", "Could not check this computer"],
    // erros
    e_network: ["O app não respondeu. Verifique se o Open Higgsfield continua aberto e tente de novo.", "The app did not respond. Check that Open Higgsfield is still open and try again."],
    e_generic: ["Algo deu errado. Seu texto foi mantido; tente de novo.", "Something went wrong. Your text was kept; try again."]
  };
  OH.t = function (key, a, b) {
    var row = T[key];
    var s = row ? row[OH.pt ? 0 : 1] : key;
    if (a !== undefined) s = s.replace("{0}", a);
    if (b !== undefined) s = s.replace("{1}", b);
    return s;
  };
  OH.addText = function (more) { Object.keys(more).forEach(function (k) { T[k] = more[k]; }); };

  OH.esc = function (s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  };

  // Mensagens do servidor (em inglês) que a pessoa costuma ver, com o próximo passo.
  var SERVER_PT = [
    [/^Add your API key.*$/i, "Para usar modelos na nuvem, conecte a chave do provedor na Central de APIs. Modelos neste computador não precisam disso."],
    [/^.*\b(API key not valid|invalid api key|incorrect api key|invalid (authentication|token|credentials)|unauthorized)\b.*$/i, "O provedor recusou esta chave. Confira se ela foi copiada inteira e se ainda está ativa."],
    [/^Could not reach (.+)$/i, "Não foi possível falar com $1. Verifique a internet ou tente mais tarde."],
    [/^Connect a provider that can do this.*$/i, "Nenhum provedor conectado faz isto. Conecte um na Central de APIs."],
    [/^None of your connected providers (can clone a voice|has a voice changer)\.?$/i, "Nenhum dos provedores conectados oferece isto. Conecte um na Central de APIs."],
    [/^Download this model first/i, "Falta baixar o modelo. Use o botão “Baixar modelo” e tente de novo."],
    [/^Install the local engine first/i, "Falta instalar o motor local. Veja as instruções no painel do modelo."],
    [/^That local model is not available/i, "Este modelo local não está disponível neste computador."],
    [/^This local model makes pictures from text only/i, "Este modelo local cria imagens só a partir de texto. Remova as fotos de referência."],
    [/^The local model failed/i, "O modelo local falhou. Pode ter faltado memória: feche outros programas e tente de novo."],
    [/^The local model took too long/i, "O modelo local demorou demais e foi interrompido. Tente de novo com menos imagens."],
    [/^Not enough disk space: this needs ([\d.]+) GB free/i, "Espaço insuficiente: são necessários $1 GB livres."],
    [/^The download failed/i, "O download falhou. Verifique a conexão e tente de novo."],
    [/^The download stopped early/i, "O download parou antes do fim. Tente de novo para continuar de onde parou."],
    [/^The downloaded file is damaged/i, "O arquivo baixado veio danificado. Tente de novo."],
    [/^This computer has to build the engine/i, "Neste computador o motor precisa ser compilado manualmente (veja o README)."],
    [/^Could not reach (.+)$/i, "Não foi possível falar com $1. Verifique a conexão; seu texto foi mantido."],
    [/^Add an image, video or audio file/i, "Escolha um arquivo de imagem, vídeo ou áudio."],
    [/^Files can be at most 200 MB/i, "O arquivo pode ter no máximo 200 MB."],
    [/^Generation failed/i, "A criação falhou. Seu texto foi mantido; tente de novo."]
  ];
  OH.errText = function (msg) {
    msg = String(msg || "");
    if (!OH.pt) return msg || OH.t("e_generic");
    for (var i = 0; i < SERVER_PT.length; i++) if (SERVER_PT[i][0].test(msg)) return msg.replace(SERVER_PT[i][0], SERVER_PT[i][1]);
    return msg || OH.t("e_generic");
  };

  // Pedido ao servidor: devolve JSON ou lança um erro com .status, .code e .network.
  OH.api = function (url, opts) {
    opts = opts || {};
    if (opts.json !== undefined) {
      opts.method = opts.method || "POST";
      opts.headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
      opts.body = JSON.stringify(opts.json);
      delete opts.json;
    }
    return fetch(url, opts).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (data) {
        if (r.ok) return data;
        var e = new Error((data.error && data.error.message) || ("HTTP " + r.status));
        e.status = r.status; e.code = data.error && data.error.code;
        throw e;
      });
    }, function () { var e = new Error(OH.t("e_network")); e.network = true; throw e; });
  };

  // ── custo ────────────────────────────────────────────────────────────────────────────
  // Seis situações distintas. Nunca deduz gratuidade de um valor ausente.
  OH.costKind = function (host) {
    if (!host) return "unknown";
    if (String(host.slug || "").indexOf("local/") === 0) return "local";
    var rate = String(host.price || "").trim();
    if (/preview|pr[ée]via/i.test(rate) && (/free|gr[áa]tis/i.test(rate) || host.usd_per_song === 0)) return "preview";
    if (/\b(free trial|limited free|free quota|free tier|free credits)\b|\d+\s+free\b/i.test(rate)) return "quota";
    if (host.price_value > 0 || (/\$\s*\d/.test(rate) && /[1-9]/.test(rate.split("/")[0]))) return "paid";
    if (/^free$/i.test(rate) || /^\$0(?:\.0+)?(?:\s*\/|$)/.test(rate)) return "free";
    return "unknown";
  };
  OH.money = function (usd) {
    var digits = usd > 0 && usd < 0.1 ? 4 : 2;
    try {
      return new Intl.NumberFormat(OH.pt ? "pt-BR" : "en-US", { style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: digits }).format(usd);
    } catch (e) { return "US$ " + usd; }
  };
  // "from $0.04/image" → "a partir de US$ 0,04 por imagem"; o texto original fica se o formato for outro.
  OH.priceText = function (price) {
    var m = /^\s*(from\s+)?\$\s*([\d.]+)\s*\/\s*(image|s|sec|second|song|minute|min|1M output tokens)\s*$/i.exec(String(price || "")) ||
            /^\s*(from\s+)?\$\s*([\d.]+)\s*\/\s*(song|minute)\s*$/i.exec(String(price || "").replace(/\s+/g, " "));
    if (!m) return String(price || "");
    var unit = { image: "perImage", s: "perSecond", sec: "perSecond", second: "perSecond", song: "perSong", minute: "perMinute", min: "perMinute" }[m[3].toLowerCase()] || "perMTokens";
    return (m[1] ? OH.t("from") + " " : "") + OH.money(parseFloat(m[2])) + " " + OH.t(unit);
  };
  OH.costTag = function (kind, label) {
    return '<span class="oh-tag oh-tag--' + kind + '">' + OH.esc(label || OH.t("c_" + kind)) + "</span>";
  };

  // Estado de um modelo local a partir de /studio/api/local/models/<nome>.
  OH.localState = function (s) {
    if (!s || !s.slug) return "unknown";
    var engine = s.engine || {};
    if (s.wan2gp) return s.installed ? "ready" : "wan2gp";
    if (s.kind === "video" && engine.installed && !engine.ffmpeg) return "ffmpeg";
    if (!s.installed) return engine.installing ? "engineInstalling" : engine.installable ? "engine" : "engineManual";
    if (s.downloading) return "downloading";
    return s.ready ? "ready" : "download";
  };
  OH.localText = function (state) {
    return OH.t({ ready: "l_ready", download: "l_download", downloading: "l_downloading", engine: "l_engine",
      engineManual: "l_engineManual", engineInstalling: "l_engineInstalling", ffmpeg: "l_ffmpeg", wan2gp: "l_wan2gp" }[state] || "l_unknown");
  };
  OH.gb = function (bytes) {
    var v = (bytes || 0) / 1e9;
    return (OH.pt ? v.toFixed(1).replace(".", ",") : v.toFixed(1)) + " GB";
  };

  // ── ícones (traço único, 24 px) ──────────────────────────────────────────────────────
  var P = {
    home: '<path d="M3 11 12 4l9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
    bag: '<path d="M5 8h14l-1 12H6z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/><path d="M9.5 13.5 11 15l3.5-3.5"/>',
    image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="m21 17-5-5-9 8"/>',
    video: '<rect x="3" y="5" width="13" height="14" rx="2"/><path d="m16 10 5-3v10l-5-3"/>',
    edit: '<path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
    audio: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
    folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    moon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    download: '<path d="M12 3v12M7 10l5 5 5-5"/><path d="M5 21h14"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    arrowLeft: '<path d="M19 12H5M11 18l-6-6 6-6"/>',
    close: '<path d="M6 6l12 12M18 6 6 18"/>',
    refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    warn: '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
    check: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
    error: '<circle cx="12" cy="12" r="9"/><path d="M15 9l-6 6M9 9l6 6"/>',
    computer: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
    cloud: '<path d="M17.5 19H7a5 5 0 1 1 1-9.9A6 6 0 0 1 19.5 11a4 4 0 0 1-2 8z"/>',
    sparkles: '<path d="M12 3l1.8 4.6L18 9.5l-4.2 1.9L12 16l-1.8-4.6L6 9.5l4.2-1.9z"/><path d="M19 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/>',
    wand: '<path d="m15 4 5 5L9 20H4v-5z"/><path d="M12 7l5 5"/>',
    scissors: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M8.1 8.1 20 20M8.1 15.9 20 4"/>',
    layers: '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>',
    face: '<circle cx="12" cy="12" r="9"/><path d="M9 10h.01M15 10h.01M8.5 15a4.5 4.5 0 0 0 7 0"/>',
    flow: '<rect x="3" y="3" width="6" height="6" rx="1.5"/><rect x="15" y="15" width="6" height="6" rx="1.5"/><path d="M6 9v3a3 3 0 0 0 3 3h6"/>',
    chat: '<path d="M21 15a2 2 0 0 1-2 2H8l-5 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    terminal: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m7 9 3 3-3 3M13 15h4"/>',
    megaphone: '<path d="M3 11v2a1 1 0 0 0 1 1h3l6 4V6L7 10H4a1 1 0 0 0-1 1z"/><path d="M16 9a4 4 0 0 1 0 6M19 6a8 8 0 0 1 0 12"/>',
    upscale: '<path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/>',
    lips: '<path d="M2 12c3-4 6-5 10-2 4-3 7-2 10 2-3 4-6 6-10 6S5 16 2 12z"/><path d="M2 12h20"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
    reuse: '<path d="M4 4v6h6"/><path d="M20 20v-6h-6"/><path d="M20 10A8 8 0 0 0 6 6L4 10M4 14a8 8 0 0 0 14 4l2-4"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    external: '<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>'
  };
  OH.icon = function (name, extra) {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"' + (extra || "") + ">" + (P[name] || "") + "</svg>";
  };

  // ── anúncio de status para leitor de tela (sem repetir o mesmo texto) ──────────────────
  var live, lastSaid = "";
  OH.announce = function (text, assertive) {
    if (!live) {
      live = document.createElement("div");
      live.className = "oh-sr"; live.setAttribute("aria-live", "polite"); live.setAttribute("role", "status");
      document.body.appendChild(live);
    }
    if (text === lastSaid) return;
    lastSaid = text;
    live.setAttribute("aria-live", assertive ? "assertive" : "polite");
    live.textContent = "";
    setTimeout(function () { live.textContent = text; }, 60);
  };

  // ── diálogo: <dialog> nativo prende o foco e fecha com Escape; o foco volta ao acionador ──
  OH.openDialog = function (dlg, opener) {
    var back = opener || document.activeElement;
    if (!dlg.dataset.ohWired) {
      dlg.dataset.ohWired = "1";
      dlg.addEventListener("close", function () {
        var to = dlg._ohBack;
        dlg._ohBack = null;
        if (to && document.contains(to)) to.focus();
      });
      dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close("backdrop"); });
    }
    // content can be replaced between openings: wire the close buttons that are new
    dlg.querySelectorAll("[data-oh-close]").forEach(function (b) {
      if (b.dataset.ohWired) return;
      b.dataset.ohWired = "1";
      b.addEventListener("click", function () { dlg.close("cancel"); });
    });
    dlg._ohBack = back;
    if (!dlg.open) dlg.showModal();
    var first = dlg.querySelector("[autofocus]") || dlg.querySelector("input, textarea, select, button:not([data-oh-close]), [href]") || dlg.querySelector("button");
    if (first) first.focus();
  };

  // ── tema ─────────────────────────────────────────────────────────────────────────────
  OH.theme = function () { return document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark"; };
  OH.setTheme = function (next) {
    document.documentElement.setAttribute("data-theme", next);
    try { localStorage.setItem("llmr-theme", next); } catch (e) {}
    document.querySelectorAll("[data-oh-theme]").forEach(paintThemeButton);
  };
  function paintThemeButton(btn) {
    var toLight = OH.theme() === "dark";
    var label = toLight ? OH.t("themeToLight") : OH.t("themeToDark");
    btn.innerHTML = OH.icon(toLight ? "sun" : "moon") + '<span class="oh-btn-label">' + label + "</span>";
    btn.setAttribute("aria-label", label);
    btn.title = label;
  }

  // ── cabeçalho comum ──────────────────────────────────────────────────────────────────
  // `active`: home | image | video | audio | edit | tools | mine | settings | agent
  OH.NAV = [
    ["home", "/studio", "home", "navHome"],
    ["shop", "/studio/tiktok-shop", "bag", "navShop"],
    ["image", "/studio/create/image", "image", "navImage"],
    ["video", "/studio?kind=video", "video", "navVideo"],
    ["edit", "/studio/tools#editar", "edit", "navEdit"],
    ["audio", "/studio?kind=audio", "audio", "navAudio"],
    ["tools", "/studio/tools", "grid", "navTools"],
    ["mine", "/studio/library", "folder", "navMine"]
  ];
  OH.headerHTML = function (active) {
    function link(n, cls) {
      return '<a href="' + n[1] + '" data-oh-nav="' + n[0] + '"' + (cls ? ' class="' + cls + '"' : "") +
        (n[0] === active ? ' aria-current="page"' : "") + ">" + OH.icon(n[2]) + "<span>" + OH.t(n[3]) + "</span></a>";
    }
    // "Minhas criações" fica fora da faixa que rola: visível em qualquer largura de janela
    var nav = OH.NAV.filter(function (n) { return n[0] !== "mine"; }).map(function (n) { return link(n); }).join("");
    var mine = OH.NAV.filter(function (n) { return n[0] === "mine"; })[0];
    return '<div class="oh-top-in">' +
      '<a class="oh-brand" href="/studio" aria-label="' + OH.t("brand") + " — " + OH.t("navHome") + '"><img src="/assets/logo.png" alt=""><span class="oh-brand-name">' + OH.t("brand") + "</span></a>" +
      '<nav class="oh-nav" aria-label="' + (OH.pt ? "Principal" : "Main") + '">' + nav + "</nav>" +
      '<nav class="oh-nav oh-nav--mine" aria-label="' + OH.t("navMine") + '">' + link(mine, "oh-nav-mine") + "</nav>" +
      '<div class="oh-top-tools">' +
      '<button type="button" class="oh-btn oh-btn--ghost oh-btn--sm" data-oh-theme></button>' +
      '<a class="oh-btn oh-btn--ghost oh-btn--sm" href="/settings"' + (active === "settings" ? ' aria-current="page"' : "") + ">" + OH.icon("settings") + '<span class="oh-btn-label">' + OH.t("navSettings") + "</span></a>" +
      '<label class="oh-sr" for="ohLangPick">' + OH.t("language") + "</label>" +
      '<select id="ohLangPick" class="oh-select oh-btn--sm" style="width:auto;min-height:40px;padding:6px 8px" data-no-i18n></select>' +
      "</div></div>";
  };
  var LANGS = { en: "English", zh: "简体中文", ja: "日本語", ko: "한국어", es: "Español", pt: "Português", fr: "Français", de: "Deutsch", ru: "Русский" };
  OH.wireHeader = function (root) {
    // o degradê da borda some quando não há mais nada a rolar; o item atual fica à vista
    root.querySelectorAll(".oh-nav:not(.oh-nav--mine)").forEach(function (nav) {
      function edge() { nav.classList.toggle("is-end", nav.scrollLeft + nav.clientWidth >= nav.scrollWidth - 2); }
      nav.addEventListener("scroll", edge, { passive: true });
      window.addEventListener("resize", edge);
      var cur = nav.querySelector('[aria-current="page"]');
      if (cur && cur.offsetLeft + cur.offsetWidth > nav.clientWidth) nav.scrollLeft = cur.offsetLeft - 16;
      setTimeout(edge, 0);
    });
    root.querySelectorAll("[data-oh-theme]").forEach(function (btn) {
      paintThemeButton(btn);
      btn.addEventListener("click", function () { OH.setTheme(OH.theme() === "dark" ? "light" : "dark"); });
    });
    var sel = root.querySelector("#ohLangPick");
    if (sel) {
      var cur = window.ohLang || "en";
      sel.innerHTML = Object.keys(LANGS).map(function (c) {
        return '<option value="' + c + '"' + (c === cur ? " selected" : "") + ">" + c.toUpperCase() + " · " + LANGS[c] + "</option>";
      }).join("");
      sel.addEventListener("change", function () {
        if (window.ohSetLang) window.ohSetLang(sel.value);
        else { try { localStorage.setItem("oh_lang", sel.value); } catch (e) {} location.reload(); }
      });
    }
  };
  OH.mountHeader = function (active) {
    var skip = document.createElement("a");
    skip.className = "oh-skip"; skip.href = "#conteudo"; skip.textContent = OH.t("skip");
    var top = document.createElement("header");
    top.className = "oh-top oh-ui"; top.setAttribute("data-no-i18n", "");
    top.innerHTML = OH.headerHTML(active);
    document.body.insertBefore(top, document.body.firstChild);
    document.body.insertBefore(skip, top);
    OH.wireHeader(top);
    return top;
  };

  // Título da aba do navegador/janela.
  OH.title = function (s) { document.title = s + " · Open Higgsfield"; };
})();
