/* Todas as funções do app, organizadas por finalidade. Cada entrada aponta para a rota que já existia, para que
   nenhuma função desapareça e os endereços diretos continuem válidos. `k` reúne palavras do dia a dia e os nomes
   técnicos antigos, para a busca. `where`: "both" = pode rodar neste computador ou na nuvem; "cloud" = precisa de
   uma conta de provedor. `soon`: aparece, mas está marcada como indisponível. */
(function () {
  "use strict";
  var OH = window.OH;
  OH.GROUPS = [
    { id: "imagem", icon: "image", n: ["Criar imagens", "Create pictures"], d: ["Desenhe a partir de uma descrição ou de fotos.", "Draw from a description or from photos."] },
    { id: "video", icon: "video", n: ["Fazer vídeos", "Make videos"], d: ["Crie um vídeo a partir de texto, de uma foto ou de referências.", "Create a video from text, a photo or references."] },
    { id: "editar", icon: "edit", n: ["Editar fotos e vídeos", "Edit photos and videos"], d: ["Melhore, continue, troque ou sincronize o que você já tem.", "Improve, extend, swap or sync what you already have."] },
    { id: "audio", icon: "audio", n: ["Áudio e voz", "Audio and voice"], d: ["Narração, troca de voz e música.", "Narration, voice change and music."] },
    { id: "marketing", icon: "megaphone", n: ["Marketing e redes sociais", "Marketing and social"], d: ["Estúdios com etapas guiadas para anúncios e vídeos curtos.", "Guided studios for ads and short videos."] },
    { id: "fluxos", icon: "flow", n: ["Fluxos prontos e automação", "Ready-made flows and automation"], d: ["Várias etapas em sequência, prontas para preencher.", "Several steps in a row, ready to fill in."] },
    { id: "mais", icon: "chat", n: ["Assistente, integrações e ajustes", "Assistant, integrations and settings"], d: ["Converse com o assistente ou conecte outros programas.", "Talk to the assistant or connect other programs."] }
  ];

  OH.TOOLS = [
    // ── imagem ──
    { id: "image", g: "imagem", rec: true, where: "both", icon: "image", href: "/studio/create/image",
      n: ["Criar uma imagem", "Create a picture"], d: ["Descreva o que quer ver. Mostra custo e local de processamento antes de criar.", "Describe what you want to see. Shows cost and where it runs before you create."],
      k: "foto desenho ilustração arte imagem picture text to image texto para imagem gerar prompt z-image" },
    { id: "image-full", g: "imagem", where: "both", icon: "layers", href: "/studio?kind=image&tab=text_to_image",
      n: ["Imagem — modo completo", "Picture — full mode"], d: ["Fotos de referência, menções com @, câmera, formato de arquivo e todos os modelos.", "Reference photos, @ mentions, camera, file format and every model."],
      k: "avançado expert referência editar imagem edit image câmera lente @ menção elementos modelo catálogo" },
    { id: "influencer", g: "imagem", where: "cloud", icon: "user", href: "/studio?kind=image&tab=ai_influencer",
      n: ["Criar um personagem", "Create a character"], d: ["Monte a aparência de uma pessoa fictícia e gere retratos dela.", "Build a fictional person's look and make portraits."],
      k: "ai influencer avatar personagem pessoa retrato modelo virtual rosto" },
    // ── vídeo ──
    { id: "t2v", g: "video", rec: true, where: "both", icon: "video", href: "/studio?kind=video&tab=text_to_video",
      n: ["Vídeo a partir de uma descrição", "Video from a description"], d: ["Escreva a cena; escolha duração e formato.", "Write the scene; pick length and shape."],
      k: "text to video texto para vídeo filme clipe animação gerar" },
    { id: "i2v", g: "video", where: "both", icon: "image", href: "/studio?kind=video&tab=image_to_video",
      n: ["Dar movimento a uma foto", "Bring a photo to life"], d: ["Use uma foto como primeiro quadro (e, se quiser, o último).", "Use a photo as the first frame (and, if you like, the last)."],
      k: "image to video imagem para vídeo foto animar quadro inicial final frame start end" },
    { id: "r2v", g: "video", where: "cloud", icon: "layers", href: "/studio?kind=video&tab=reference_to_video",
      n: ["Vídeo com fotos de referência", "Video with reference photos"], d: ["Mantém pessoas, objetos ou estilo de várias referências.", "Keeps people, objects or style from several references."],
      k: "reference to video referência para vídeo personagem consistente mídia" },
    { id: "avatar", g: "video", where: "cloud", icon: "user", href: "/studio/tools/avatar-video",
      n: ["Vídeo com avatar falando", "Talking avatar video"], d: ["Um apresentador lê o seu texto.", "A presenter reads your text."],
      k: "avatar video apresentador falando porta-voz" },
    { id: "act", g: "video", where: "cloud", icon: "face", href: "/studio/tools/act",
      n: ["Animar um personagem", "Animate a character"], d: ["Faça um personagem imitar uma atuação.", "Make a character copy a performance."],
      k: "act atuação animação personagem expressão" },
    { id: "vibe", g: "video", where: "cloud", icon: "sparkles", href: "/studio/vibe-motion",
      n: ["Animação de textos e gráficos", "Motion graphics"], d: ["Descreva uma animação de título, logotipo ou gráfico.", "Describe a title, logo or chart animation."],
      k: "vibe motion motion graphics animação texto título logo gráfico" },
    // ── editar ──
    { id: "edit-photo", g: "editar", rec: true, where: "cloud", icon: "edit", href: "/studio?kind=image&tab=text_to_image",
      n: ["Mudar uma foto com uma descrição", "Change a photo by describing it"], d: ["Envie a foto pelo botão + e diga o que mudar: tirar o fundo, trocar a roupa, mudar a luz.", "Add the photo with the + button and say what to change: remove the background, swap clothes, change the light."],
      k: "editar foto imagem alterar mudar tirar remover apagar fundo cenario trocar roupa objeto pessoa edit image inpaint background remove" },
    { id: "upscale-image", g: "editar", rec: true, where: "cloud", icon: "upscale", href: "/studio?kind=image&tab=upscale_image",
      n: ["Melhorar a nitidez de uma foto", "Sharpen a photo"], d: ["Aumenta a resolução e recupera detalhes.", "Raises the resolution and recovers detail."],
      k: "upscale ampliar resolução 4k nitidez melhorar foto imagem qualidade" },
    { id: "photo-enhance", g: "editar", where: "cloud", icon: "wand", href: "/studio/tools/photo-enhance",
      n: ["Retocar uma foto", "Touch up a photo"], d: ["Melhoria automática de luz e detalhes.", "Automatic light and detail fixes."],
      k: "photo enhance melhorar foto retoque" },
    { id: "face-photo", g: "editar", where: "cloud", icon: "face", href: "/studio?kind=image&tab=face_swap",
      n: ["Trocar o rosto em uma foto", "Swap a face in a photo"], d: ["Só com rostos que você tem direito de usar.", "Only with faces you have the right to use."],
      k: "face swap troca de rosto foto imagem" },
    { id: "edit-video", g: "editar", where: "cloud", icon: "edit", href: "/studio?kind=video&tab=edit_video", alt: "/studio/tools/edit-video",
      n: ["Mudar algo em um vídeo", "Change something in a video"], d: ["Descreva a mudança: cor, estilo, objeto, cenário.", "Describe the change: color, style, object, setting."],
      k: "edit video editar vídeo mudar estilo restyle" },
    { id: "extend-video", g: "editar", where: "cloud", icon: "arrow", href: "/studio?kind=video&tab=extend_video", alt: "/studio/tools/extend-video",
      n: ["Continuar um vídeo", "Continue a video"], d: ["Cria mais segundos a partir do fim de um clipe.", "Adds seconds from the end of a clip."],
      k: "extend video estender vídeo continuar alongar" },
    { id: "upscale-video", g: "editar", where: "cloud", icon: "upscale", href: "/studio?kind=video&tab=upscale_video", alt: "/studio/tools/video-upscale",
      n: ["Melhorar a nitidez de um vídeo", "Sharpen a video"], d: ["Aumenta a resolução de um clipe.", "Raises a clip's resolution."],
      k: "upscale video ampliar vídeo resolução 4k nitidez video-upscale" },
    { id: "video-enhance", g: "editar", where: "cloud", icon: "wand", href: "/studio/tools/video-enhance",
      n: ["Retocar um vídeo", "Touch up a video"], d: ["Melhoria automática de um clipe.", "Automatic clip improvement."],
      k: "video enhance melhorar vídeo" },
    { id: "remix", g: "editar", where: "cloud", icon: "refresh", href: "/studio?kind=video&tab=remix", alt: "/studio/tools/remix",
      n: ["Trocar pessoa ou objeto no vídeo", "Replace a person or object in a video"], d: ["Coloque quem está na sua foto dentro de um clipe.", "Put the person from your photo into a clip."],
      k: "remix troca de objeto substituir pessoa vídeo" },
    { id: "motion", g: "editar", where: "cloud", icon: "user", href: "/studio?kind=video&tab=motion_control",
      n: ["Copiar um movimento", "Copy a movement"], d: ["Um personagem repete os movimentos de um vídeo.", "A character repeats the moves in a video."],
      k: "motion control controle de movimento imitar dança coreografia" },
    { id: "face-video", g: "editar", where: "cloud", icon: "face", href: "/studio/tools/face-swap",
      n: ["Trocar o rosto em um vídeo", "Swap a face in a video"], d: ["Só com rostos que você tem direito de usar.", "Only with faces you have the right to use."],
      k: "face swap troca de rosto vídeo" },
    { id: "lipsync", g: "editar", where: "cloud", icon: "lips", href: "/studio?kind=video&tab=lip_sync", alt: "/studio/tools/lip-sync",
      n: ["Fazer a boca acompanhar a fala", "Make the mouth follow speech"], d: ["Uma foto ou vídeo fala o seu texto ou áudio.", "A photo or video speaks your text or audio."],
      k: "lip sync sincronização labial dublar falar boca" },
    { id: "pet", g: "editar", where: "cloud", icon: "lips", href: "/studio/tools/pet-lip-sync",
      n: ["Animal falando ou cantando", "Pet that talks or sings"], d: ["A foto do seu animal fala ou canta uma música.", "Your pet's photo talks or sings a song."],
      k: "pet lip sync animal cachorro gato cantar" },
    { id: "clipping", g: "editar", where: "cloud", icon: "scissors", href: "/studio/clipping",
      n: ["Cortes curtos de um vídeo longo", "Short clips from a long video"], d: ["Encontra os melhores trechos e corta no formato vertical.", "Finds the best moments and cuts them vertically."],
      k: "ai clipping cortes recortes trechos reels shorts tiktok legenda" },
    // ── áudio ──
    { id: "tts", g: "audio", rec: true, where: "cloud", icon: "mic", href: "/studio?kind=audio&tab=tts",
      n: ["Transformar texto em fala", "Turn text into speech"], d: ["Escolha uma voz e ouça o seu texto narrado.", "Pick a voice and hear your text read aloud."],
      k: "tts texto para fala narração locução voz text to speech clonar voz" },
    { id: "voicechange", g: "audio", where: "cloud", icon: "mic", href: "/studio?kind=audio&tab=voicechange",
      n: ["Trocar a voz de uma gravação", "Change the voice in a recording"], d: ["Mantém o que foi dito com outra voz. O microfone só liga se você pedir.", "Keeps what was said in another voice. The microphone turns on only if you ask."],
      k: "voice changer troca de voz gravação microfone ao vivo" },
    { id: "music", g: "audio", where: "cloud", icon: "audio", href: "/studio?kind=audio&tab=music",
      n: ["Criar uma música", "Create a song"], d: ["Descreva o estilo ou escreva a sua letra.", "Describe the style or write your own lyrics."],
      k: "música song trilha letra instrumental suno" },
    { id: "voice-studio", g: "audio", where: "cloud", icon: "audio", href: "/studio/tools/voice-studio",
      n: ["Estúdio de voz (todas as abas)", "Voice studio (all tabs)"], d: ["Narração, troca de voz e música no mesmo lugar.", "Narration, voice change and music in one place."],
      k: "voice studio estúdio de voz áudio" },
    { id: "translate", g: "audio", where: "cloud", soon: true, icon: "chat", href: "/studio?kind=audio&tab=translate",
      n: ["Traduzir a fala de um vídeo", "Translate a video's speech"], d: ["Ainda não disponível nesta versão.", "Not available in this version yet."],
      k: "traduzir dublagem tradução translate dub idioma" },
    { id: "voices", g: "audio", where: "cloud", icon: "folder", href: "/studio/library?tab=voices",
      n: ["Minhas vozes", "My voices"], d: ["Vozes que você clonou ou salvou.", "Voices you cloned or saved."],
      k: "vozes salvas clonadas biblioteca voices" },
    // ── marketing ──
    { id: "ads", g: "marketing", rec: true, where: "cloud", icon: "megaphone", href: "/ads-studio",
      n: ["Anúncios de produto", "Product ads"], d: ["Briefing, estilo, produto e apresentador em um só lugar.", "Brief, style, product and presenter in one place."],
      k: "ads studio anúncio propaganda produto campanha" },
    { id: "marketing", g: "marketing", where: "cloud", icon: "image", href: "/marketing-studio",
      n: ["Conteúdo para vender um produto", "Content to sell a product"], d: ["Fotos de catálogo, UGC e vídeos para marketplace e TikTok.", "Catalog shots, UGC and videos for marketplaces and TikTok."],
      k: "marketing studio ugc marketplace tiktok catálogo produto" },
    { id: "shorts", g: "marketing", where: "cloud", icon: "video", href: "/shorts-studio",
      n: ["Vídeos curtos guiados", "Guided short videos"], d: ["Comece por um exemplo e siga as etapas.", "Start from an example and follow the steps."],
      k: "shorts studio vídeo curto reels predefinição preset" },
    { id: "faceless", g: "marketing", where: "cloud", icon: "user", href: "/faceless-studio",
      n: ["Canal sem aparecer", "Faceless channel"], d: ["Episódios narrados com roteiro, estilo e voz.", "Narrated episodes with script, style and voice."],
      k: "faceless studio canal youtube narração episódio sem rosto" },
    // ── fluxos ──
    { id: "workflows", g: "fluxos", rec: true, where: "cloud", icon: "flow", href: "/studio/workflows",
      n: ["Criar ou editar um fluxo", "Create or edit a flow"], d: ["Encadeie imagem, alteração e vídeo.", "Chain picture, change and video."],
      k: "workflows fluxo de trabalho automação etapas" },
    { id: "apps", g: "fluxos", where: "cloud", icon: "grid", href: "/studio/apps",
      n: ["Galeria de fluxos prontos", "Ready-made flow gallery"], d: ["Os dez fluxos prontos, com as etapas de cada um.", "The ten ready-made flows, with their steps."],
      k: "apps explorar galeria modelos prontos" },
    { id: "tiktok-shop", g: "video", rec: true, where: "both", icon: "bag", href: "/studio/tiktok-shop",
      n: ["TikTok Shop Studio", "TikTok Shop Studio"], d: ["Vídeos verticais de venda do seu produto, com roteiro, narração e legendas.", "Vertical sales videos for your product, with script, narration and captions."],
      k: "tiktok shop loja vender venda produto anúncio comercial roteiro narração legenda vertical 9:16 reels shorts ugc" },
    // ── mais ──
    { id: "agent", g: "mais", rec: true, where: "cloud", icon: "chat", href: "/studio/agent",
      n: ["Pedir ao assistente", "Ask the assistant"], d: ["Descreva o que quer; ele planeja e pede confirmação antes de criar.", "Describe what you want; it plans and asks before creating."],
      k: "agente de ia ai agent assistente chat conversa habilidade skill" },
    { id: "mcp", g: "mais", where: "both", icon: "terminal", href: "/studio/mcp-cli",
      n: ["Conectar outros programas (CLI e MCP)", "Connect other programs (CLI and MCP)"], d: ["Para desenvolvedores e assistentes como Claude Code.", "For developers and assistants like Claude Code."],
      k: "cli mcp terminal integração api desenvolvedor claude cursor codex" },
    { id: "integrations", g: "mais", rec: true, where: "both", icon: "cloud", href: "/studio/integrations",
      n: ["Central de APIs", "Connections"], d: ["Conecte suas chaves: Gemini, OpenAI, ElevenLabs, Groq, Hugging Face, fal.ai, Replicate e outros.", "Connect your keys: Gemini, OpenAI, ElevenLabs, Groq, Hugging Face, fal.ai, Replicate and more."],
      k: "central de apis integrações conexões chave api key provedor conta gemini google openai elevenlabs groq hugging face fal replicate together openrouter runware vercel videorouter" },
    { id: "settings", g: "mais", where: "both", icon: "settings", href: "/settings",
      n: ["Configurações", "Settings"], d: ["Tema, idioma e provedor principal.", "Theme, language and main provider."],
      k: "configurações chave api key provedor conta openrouter vercel videorouter" },
    { id: "files", g: "mais", where: "both", icon: "folder", href: "/studio/assets",
      n: ["Biblioteca completa (pastas e arquivos)", "Full library (folders and files)"], d: ["A visão anterior da biblioteca, com Meu Drive e pastas.", "The previous library view, with My Drive and folders."],
      k: "assets biblioteca drive pastas arquivos enviados uploads criativos" },
    // estavam na barra antiga (Docs e GitHub); abrem fora do app
    { id: "docs", g: "mais", ext: true, icon: "external", href: "https://videorouter.sh/open-higgsfield/docs",
      n: ["Documentação (site)", "Documentation (website)"], d: ["Guia oficial do Open Higgsfield, em inglês.", "The official Open Higgsfield guide."],
      k: "docs documentação ajuda manual guia help" },
    { id: "source", g: "mais", ext: true, icon: "external", href: "https://github.com/synvia-corp/Open-Higgsfield",
      n: ["Código-fonte (GitHub)", "Source code (GitHub)"], d: ["O projeto aberto, para relatar problemas ou contribuir.", "The open project, to report issues or contribute."],
      k: "github código fonte source issues bug relatar" }
  ];

  // os dez fluxos prontos, pesquisáveis pelo nome do dia a dia
  var FLOWS = [
    ["product-ad", "Do produto ao anúncio", "Product photo to short ad", "produto anúncio loja"],
    ["social-post", "Post quadrado e story vertical", "Square post and vertical story", "instagram post story rede social"],
    ["food-steam", "Prato de comida em movimento", "Food photo that comes alive", "comida prato restaurante cardápio vapor"],
    ["logo-reveal", "Revelação de logotipo", "Logo reveal", "logo marca abertura vinheta"],
    ["album-cover", "Capa de música animada", "Album cover that moves", "capa álbum música spotify"],
    ["storyboard", "Storyboard em três planos", "Three-shot storyboard", "roteiro cena filme planejamento"],
    ["character-sheet", "Personagem em cena", "Character sheet to moving shot", "personagem desenho cena"],
    ["real-estate", "Visita a um ambiente", "Room to walkthrough clip", "imóvel casa sala corretor apartamento"],
    ["fashion-lookbook", "Look de moda", "Fashion look to runway clip", "moda roupa desfile look"],
    ["travel-reel", "Vídeo de viagem", "Destination reel", "viagem turismo destino reels"]
  ];
  FLOWS.forEach(function (f) {
    OH.TOOLS.push({ id: "flow-" + f[0], g: "fluxos", where: "cloud", icon: "flow", href: "/studio/workflows?app=" + f[0], flow: true,
      n: [f[1], f[2]], d: ["Fluxo pronto", "Ready-made flow"], k: f[3] + " fluxo pronto app " + f[0] });
  });

  function fold(s) { return String(s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); }
  OH.toolName = function (t) { return t.n[OH.pt ? 0 : 1]; };
  OH.toolDesc = function (t) { return t.d[OH.pt ? 0 : 1]; };
  // busca por palavras do cotidiano: todas as palavras precisam aparecer no nome, na descrição ou nos sinônimos
  OH.searchTools = function (q) {
    var words = fold(q).split(/\s+/).filter(Boolean);
    if (!words.length) return OH.TOOLS.slice();
    return OH.TOOLS.filter(function (t) {
      var hay = fold(t.n.join(" ") + " " + t.d.join(" ") + " " + t.k + " " + t.href);
      return words.every(function (w) { return hay.indexOf(w) >= 0; });
    });
  };
  OH.whereTag = function (t) {
    if (t.ext) return '<span class="oh-tag oh-tag--unknown oh-tag--plain">' + (OH.pt ? "Abre no navegador · site externo" : "Opens in your browser · external site") + "</span>";
    if (t.soon) return '<span class="oh-tag oh-tag--unknown oh-tag--plain">' + (OH.pt ? "Indisponível nesta versão" : "Not available yet") + "</span>";
    return t.where === "both"
      ? '<span class="oh-tag oh-tag--local">' + (OH.pt ? "Neste computador ou na nuvem" : "On this computer or in the cloud") + "</span>"
      : '<span class="oh-tag oh-tag--paid oh-tag--plain">' + (OH.pt ? "Na nuvem · requer conta" : "Cloud · needs an account") + "</span>";
  };
  OH.toolLink = function (t) {
    return '<a class="oh-tool' + (t.soon ? " is-unavailable" : "") + '" href="' + t.href + '"' + (t.soon ? ' aria-describedby="soon-' + t.id + '"' : "") + (t.ext ? ' target="_blank" rel="noopener"' : "") + ">" +
      OH.icon(t.icon) + "<span><b>" + OH.esc(OH.toolName(t)) + "</b>" +
      '<span class="oh-muted"' + (t.soon ? ' id="soon-' + t.id + '"' : "") + ">" + OH.esc(OH.toolDesc(t)) + "</span>" + OH.whereTag(t) + "</span></a>";
  };
})();
