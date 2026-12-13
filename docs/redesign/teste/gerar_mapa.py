"""Preenche Destino novo / Teste / Evidência do mapa da skill (references/mapa.csv) para o redesign.

Uso: python docs/redesign/teste/gerar_mapa.py <mapa.csv original> docs/redesign/mapa.csv
As regras abaixo foram escritas à mão a partir das telas reais do ramo `redesign`; cada teste citado existe em docs/redesign/teste
e o resultado é o da última execução registrada em docs/redesign/testes.md.
"""
import csv
import sys

SRC, DST = sys.argv[1], sys.argv[2]

P = "percurso_imagem.js (1536×960, 1024×768, 390×844) — passou"
E = "estados_custo.js (estados download, engine, manual) — passou"
K = "teclado_zoom_idioma.js — passou"
R = "regressao.js — passou"
A = "axe-core 4.14, WCAG A/AA, temas escuro e claro — sem violações"
CMP = "capturas/antes/{0}.png × capturas/depois/{0}.png"
T = "capturas/testes/"

FULL_IMG = "Modo completo de imagem, sem mudança de função (Cabeçalho › Imagem › Mais opções › “modo completo”, ou Ferramentas › “Imagem — modo completo”). Ganhou o cabeçalho novo e a linha “Onde / Custo” junto a Gerar."
FULL_VID = "Modo completo de vídeo, sem mudança de função (Cabeçalho › Vídeo). Ganhou o cabeçalho novo e a linha “Onde / Custo” junto a Gerar."
VOICE = "Cabeçalho › Áudio (estúdio de voz, sem mudança de função); também Início › “Criar áudio” e Ferramentas › Áudio e voz."


def tool(path, name, group):
    return f"Ferramentas › {group} › “{name}” (abre {path}, mesmo endereço de antes). Busca do catálogo acha por palavras do dia a dia."


rows = {}
def put(pages, dest, test, ev):
    for p in pages:
        rows[p] = (dest, test, ev)


put([5], "Início (/studio): pergunta “O que você quer criar?”, quatro tarefas (imagem, vídeo, editar, áudio), últimas criações e situação do PC. A antiga área de criação de vídeo segue em Cabeçalho › Vídeo.",
    P + " (passo “Início abre com a pergunta principal”)", CMP.format("01-primeira-abertura"))
put([6], "Cabeçalho, à direita e sempre visível: botão de tema com texto, Configurações e seletor de idioma (antes escondidos no menu do avatar).",
    K + " (troca de idioma e volta; sem laço de tradução)", "capturas/depois/01-primeira-abertura.png")
put([7], "Cabeçalho › botão “Tema claro / Tema escuro” (com texto). Lembrado entre telas novas e antigas.",
    K + " (“Tema claro aplicado e lembrado…”, “Botão do tema troca…”)", CMP.format("12-tema-claro"))
put([8, 9, 10], "Os menus que abriam ao passar o mouse saíram. Imagem / Vídeo / Áudio no cabeçalho abrem a tela da tarefa ao clicar; a lista de modelos foi para o seletor de cada tela (Criar imagem › Trocar; modo completo › botão do modelo) e o catálogo para Ferramentas.",
    R + " (seletor por teclado e por toque)", CMP.format("03-seletor-de-modelo"))
put([11], "Ferramentas (/studio/tools) › “Marketing e redes sociais”: Ads, Marketing, Shorts e Faceless Studio. Antes num painel aberto por “Studios”.",
    R + " (os quatro estúdios abrem com o cabeçalho novo)", CMP.format("05-ferramentas"))
put([12], "Imagem (/studio/create/image): descrição com exemplo editável, formato por nome (Quadrado/Vertical/Horizontal), onde roda, custo e “Criar imagem” visíveis sem rolar. Recomenda Z-Image Turbo neste computador.",
    P, CMP.format("02-criar-imagem"))
put([13, 16, 17, 18, 19], FULL_IMG + " Para levar o texto já escrito: Mais opções › “modo completo (seu texto vai junto)”.",
    R + " (todas as abas do modo completo abrem sem erro); envio de referência não testado (exigiria arquivo do usuário)", "capturas/depois/02-criar-imagem.png")
put([14, 20, 21, 22, 23, 24, 25, 26], tool("/studio?kind=image&tab=ai_influencer", "Criar um personagem", "Criar imagens") + " Abas e atributos internos sem mudança.",
    R + " (aba ai_influencer abre sem erro)", "—")
put([15], "Já estava oculto na versão recebida (web/shell.css esconde “Elements”, que depende de conta no site hospedado). Continua oculto; nada foi removido do código.",
    "não testado — função oculta antes do redesign", "—")
put([27, 28], tool("/studio?kind=image&tab=face_swap", "Trocar o rosto em uma foto", "Editar fotos e vídeos") + " Também em Início › Editar um arquivo.",
    R + " (aviso de permissão de uso de rosto presente)", "—")
put([29], tool("/studio?kind=image&tab=upscale_image", "Melhorar a nitidez de uma foto", "Editar fotos e vídeos") + " Marcada como “Indicado para começar”.",
    R + " (aba upscale_image abre sem erro)", "capturas/depois/05-ferramentas.png")
put([30, 31], "Criar imagem › Trocar → janela “Onde criar a imagem”: cada linha é um modelo num lugar (o mesmo modelo aparece neste computador e na nuvem), com etiqueta de custo em texto, cor e símbolo — sem depender do mouse em cima. No modo completo o seletor antigo continua.",
    E + " (“mesmo modelo local × Runware Pago”)", CMP.format("03-seletor-de-modelo") + "; " + T + "seletor-mesmo-modelo.png")
put([32], "Seletor › “Procurar pelo nome”.", E + "; " + R + " (busca por teclado)", T + "seletor-mesmo-modelo.png")
put([33], "Seletor › busca sem resultado mostra “Nenhuma opção encontrada” com botão “Limpar busca e filtros”.", E + " (busca vazia + limpar)", "—")
put([34], "Seletor › filtro “Pago (N opções)”. Escolher um pago pede confirmação com o valor antes de criar.", E + " (confirmação paga; “Voltar sem criar” não envia)", T + "confirmar-pago.png")
put([35], "Seletor › filtro “Grátis”: só quando o provedor anuncia “Free”; ausência de preço nunca vira grátis.", R + " (classificação de custo)", "—")
put([36], "Seletor › filtro “Grátis com limite”. O texto explica que os números entre parênteses contam opções, não créditos, e que o app não recebe o saldo.",
    R + " (cota/crédito que vence: não inventa saldo)", "capturas/depois/03-seletor-de-modelo.png")
put([37], "Seletor › filtro “Neste computador”.", R + " (filtro por toque)", T + "regr-seletor-toque.png")
put([38], "Padrão da tela Criar imagem: Z-Image Turbo neste computador, com “Recomendado” e “Neste computador • sem cobrança por geração”.", P, T + "02-criar-imagem-1536x960.png")
put([39], "Criar imagem já abre com um exemplo editável; “Outro exemplo” e “Apagar o texto” ao lado. O rascunho é guardado.", P + " (rascunho preservado ao voltar)", T + "02-criar-imagem-1536x960.png")
put([40], "Modelo local não pronto: a tela diz o que falta (baixar 6,7 GB / instalar o motor / instalação manual) e pede confirmação antes de baixar. Nunca troca sozinha para um pago.",
    E + " (não troca para pago; criação bloqueada sem envio; confirmação antes de preparar)", T + "estado-download.png; " + T + "estado-engine.png; " + T + "estado-manual.png")
put([41, 42], FULL_VID + " O seletor de modelos de vídeo continua lá, com as etiquetas de custo.", A + " (modo completo de vídeo)", CMP.format("06-video"))
put([43, 44], FULL_VID + " Vídeo local mostra mensagem própria quando falta FFmpeg (diferente de “baixar” e de “instalar motor”).", R + " (texto de FFmpeg distinto)", "—")
put([45], "Etiqueta “Preço não informado” (com “?”), em todo seletor; o resumo pede para conferir no site do provedor.", R + " (preço ausente → “unknown”)", "—")
put([46], tool("/studio?kind=video&tab=image_to_video", "Dar movimento a uma foto", "Fazer vídeos") + " Também Início › Fazer um vídeo.", R, "—")
put([47], tool("/studio?kind=video&tab=reference_to_video", "Vídeo com fotos de referência", "Fazer vídeos"), R, "—")
put([48, 49, 50, 51, 52, 53, 54, 55], FULL_VID, R + " (abas de vídeo abrem sem erro); controles internos não testados um a um", "capturas/depois/06-video.png")
put([56], FULL_VID + " A validação de descrição obrigatória do modo completo não mudou; a tela nova Criar imagem mostra o erro junto ao campo, com o próximo passo.",
    P + " (campo vazio mostra erro junto ao campo e não envia)", T + "03-erro-campo-1536x960.png")
put([57, 58], tool("/studio?kind=video&tab=edit_video", "Mudar algo em um vídeo", "Editar fotos e vídeos"), R, "—")
put([59], tool("/studio?kind=video&tab=extend_video", "Continuar um vídeo", "Editar fotos e vídeos"), R, "—")
put([60, 61], tool("/studio?kind=video&tab=upscale_video", "Melhorar a nitidez de um vídeo", "Editar fotos e vídeos") + " O atalho /studio/tools/video-upscale continua.", R, "—")
put([62, 63], tool("/studio?kind=video&tab=remix", "Trocar pessoa ou objeto no vídeo", "Editar fotos e vídeos"), R, "—")
put([64, 65], tool("/studio?kind=video&tab=motion_control", "Copiar um movimento", "Editar fotos e vídeos"), R, "—")
put([66], tool("/studio/tools/face-swap", "Trocar o rosto em um vídeo", "Editar fotos e vídeos"), R, "—")
put([67, 68, 69, 70], tool("/studio?kind=video&tab=lip_sync", "Fazer a boca acompanhar a fala", "Editar fotos e vídeos"), R, "—")
put([71, 72, 73, 74], tool("/studio/tools/pet-lip-sync", "Animal falando ou cantando", "Editar fotos e vídeos"), R, "—")
put([75, 76, 77], VOICE + " Aba “Texto para fala”.", R + " (aba tts abre sem erro)", "—")
put([78, 79], VOICE + " Aba “Trocar voz”.", R + " (aba voicechange abre sem erro)", "—")
put([80], VOICE + " Modo ao vivo sem mudança.", "não testado — o pedido proíbe ativar o microfone", "—")
put([81], "Aba “Traduzir (em breve)”: no lugar do formulário desativado, aviso “Ainda não disponível… Nada aqui é enviado nem cobrado” com atalhos para Trocar voz e Texto para fala. Ferramentas marca “Indisponível nesta versão”.",
    R + " (aviso presente, botão Gerar desativado não aparece)", CMP.format("07-audio-traduzir"))
put([82, 83, 84, 85, 86], VOICE + " Aba “Música”.", R + " (aba music abre sem erro)", "—")
put([87], "Minhas criações (/studio/library), sempre no cabeçalho, separado do resto. A biblioteca antiga (/studio/assets) continua em Ferramentas › Assistente, integrações e ajustes › “Biblioteca completa (pastas e arquivos)” e em Início › Atalhos.",
    P + "; " + R + " (45 itens, nome enorme)", CMP.format("04-biblioteca"))
put([88, 89], "Cartão de Minhas criações: “Baixar” sempre visível (não depende do mouse em cima) e clique abre a visualização. O menu “Mais” da biblioteca completa continua em /studio/assets.",
    P + " (Baixar salva .png)", T + "07-biblioteca-1536x960.png")
put([90], "Minhas criações › visualização ampliada em janela (Escape fecha, foco volta ao cartão), com descrição, data, modelo, Baixar e “Criar de novo com esta descrição”.",
    P + "; " + K + " (Escape devolve o foco)", T + "06-biblioteca-visualizacao-1536x960.png")
put([91], "Minhas criações › busca sem resultado mostra estado vazio com “Mostrar tudo”.", P + " (filtro Vídeos vazio com saída)", "—")
put([92, 93], "Minhas criações › filtro “Tipo” (Tudo, Imagens, Vídeos, Áudios). O filtro do histórico do modo completo continua.", P, T + "07-biblioteca-1536x960.png")
put([94, 95, 96], "Minhas criações › “Tamanho da prévia” (Pequeno, Médio, Grande), lembrado neste computador.", "não testado automaticamente — conferido visualmente", "—")
put([97, 98, 99], "Minhas criações › aba “Arquivos enviados”: pastas com trilha de navegação, “Nova pasta” com validação do nome, enviar arquivo (também por teclado) e excluir com confirmação.",
    R + " (enviar arquivo de demonstração; Cancelar mantém o arquivo)", "—")
put([100], "Minhas criações › aba “Vozes” (ouvir e excluir com confirmação).", K + " (setas trocam de aba até Vozes)", "—")
put(range(101, 109), "Ferramentas › Assistente, integrações e ajustes › “Pedir ao assistente” (/studio/agent); Início › Atalhos; busca sem resultado no catálogo oferece o assistente. Página sem mudança de função, com cabeçalho novo e imagens com texto alternativo.",
    R + "; " + A, "—")
put([109, 110, 111], tool("/studio/clipping", "Cortes curtos de um vídeo longo", "Editar fotos e vídeos"), R + " (abre com cabeçalho novo, sem erro)", "—")
put([112, 113, 114], tool("/studio/vibe-motion", "Animação de textos e gráficos", "Fazer vídeos"), R, "—")
put(range(115, 124), tool("/ads-studio", "Anúncios de produto", "Marketing e redes sociais"), R, "—")
put(range(124, 135), tool("/marketing-studio", "Conteúdo para vender um produto", "Marketing e redes sociais"), R, "—")
put(range(135, 150), tool("/shorts-studio", "Vídeos curtos guiados", "Marketing e redes sociais") + " Assistente todo em português.", R + "; " + A, "—")
put([150, 151, 152], tool("/shorts-studio", "Vídeos curtos guiados", "Marketing e redes sociais") + " Modo “Editar meu vídeo” em português (“Seu vídeo”, “Envie seu vídeo”).", R, CMP.format("08-shorts-arquivo-ausente"))
put([153], "Shorts › “Seu vídeo”: a validação agora é toda em português e diz onde agir: “Envie primeiro o vídeo que você quer editar. Use a área “Enviar um vídeo” acima.” A janela cobre o cabeçalho, como antes.",
    R + " (validação do Shorts em português; janela cobre o cabeçalho)", CMP.format("08-shorts-arquivo-ausente"))
put(range(154, 160), tool("/faceless-studio", "Canal sem aparecer", "Marketing e redes sociais"), R, "—")
put([160, 161], tool("/studio/apps", "Galeria de fluxos prontos", "Fluxos prontos e automação"), R, CMP.format("09-galeria-de-fluxos"))
put(range(162, 171), tool("/studio/workflows", "Criar ou editar um fluxo", "Fluxos prontos e automação"), R, "—")
for p, (app, name) in zip(range(171, 191, 2), [("product-ad", "Do produto ao anúncio"), ("social-post", "Post quadrado e story vertical"), ("food-steam", "Prato de comida em movimento"),
                                                ("logo-reveal", "Revelação de logotipo"), ("album-cover", "Capa de música animada"), ("storyboard", "Storyboard em três planos"),
                                                ("character-sheet", "Personagem em cena"), ("real-estate", "Visita a um ambiente"), ("fashion-lookbook", "Look de moda"),
                                                ("travel-reel", "Vídeo de viagem")]):
    extra = " Descrição corrigida: “Duas imagens de um lugar e uma cena em movimento” (as etapas são 2 imagens + 1 vídeo)." if app == "travel-reel" else ""
    put([p, p + 1], f"Ferramentas › Fluxos prontos › “{name}” (abre /studio/workflows?app={app}, mesmo endereço). Galeria e editor sem mudança de função.{extra}",
        R + f" (fluxo {app} abre direto com o mesmo número de etapas da galeria)", CMP.format("09-galeria-de-fluxos") if app == "travel-reel" else "—")
put([191, 192, 193], "Cabeçalho › Configurações (/settings), sem mudança de função. A janela de chave que aparece ao tentar criar na nuvem foi reescrita: “Conectar sua conta de nuvem”, explica para onde a chave vai e oferece “Criar neste computador, sem conta”.",
    A + "; captura de comparação", CMP.format("10-configuracoes") + "; " + CMP.format("11-janela-de-chave"))
put([194, 195, 196], tool("/studio/mcp-cli", "Conectar outros programas (CLI e MCP)", "Assistente, integrações e ajustes") + " Também em Início › Atalhos.", R, "—")
for p, (path, name, grp) in zip(range(197, 206), [("/studio/tools/avatar-video", "Vídeo com avatar falando", "Fazer vídeos"), ("/studio/tools/act", "Animar um personagem", "Fazer vídeos"),
                                                  ("/studio/tools/remix", "Trocar pessoa ou objeto no vídeo", "Editar fotos e vídeos"), ("/studio/tools/photo-enhance", "Retocar uma foto", "Editar fotos e vídeos"),
                                                  ("/studio/tools/video-enhance", "Retocar um vídeo", "Editar fotos e vídeos"), ("/studio/tools/voice-studio", "Estúdio de voz (todas as abas)", "Áudio e voz"),
                                                  ("/studio/tools/edit-video", "Mudar algo em um vídeo", "Editar fotos e vídeos"), ("/studio/tools/extend-video", "Continuar um vídeo", "Editar fotos e vídeos"),
                                                  ("/studio/tools/lip-sync", "Fazer a boca acompanhar a fala", "Editar fotos e vídeos")]):
    put([p], f"Endereço direto preservado ({path}). " + tool(path, name, grp), "não testado individualmente — rota servida pelo mesmo index.html do modo completo, que passou", "—")
put([206, 207], "Modo completo de vídeo com o cabeçalho novo: “Minhas criações” visível em 1024 e 390 px; itens que não cabem rolam com indicação.",
    "cabecalho_larguras.js (5 larguras) — passou; " + K + " (zoom 200 %)", CMP.format("06-video") + "; " + CMP.format("06-video-390"))
put([208, 209], "Imagem: a tela nova Criar imagem se reorganiza em uma coluna; formatos empilham no celular; botão e custo ficam presos ao rodapé.",
    P + " (1024×768 e 390×844: botão e custo visíveis sem rolar)", CMP.format("02-criar-imagem-390") + "; " + T + "02-criar-imagem-1024x768.png")
put([210, 211], VOICE + " Com o cabeçalho novo nas larguras menores.", "cabecalho_larguras.js — passou; aba Música em 1024/390 não capturada separadamente", "—")
put([212, 213], "Minhas criações em 1024 e 390 px: grade se ajusta, sem rolagem horizontal; a biblioteca completa (/studio/assets) segue com o layout antigo.",
    K + " (zoom 200 % em Minhas criações)", CMP.format("04-biblioteca-390") + "; " + T + "zoom200-_studio_library.png")
put([214, 215], "Shorts Studio com o cabeçalho novo nas larguras menores.", "cabecalho_larguras.js — passou", "—")
put([216, 217], "Configurações com o cabeçalho novo nas larguras menores.", "cabecalho_larguras.js — passou", "—")

with open(SRC, encoding="utf-8-sig") as f:
    reader = list(csv.reader(f, delimiter=";"))
head, body = reader[0], reader[1:]
missing = []
with open(DST, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(head)
    for r in body:
        page = int(r[0])
        if page not in rows:
            missing.append(page)
            w.writerow(r)
            continue
        dest, test, ev = rows[page]
        w.writerow(r[:5] + [dest, test, ev])
print(f"{len(body)} linhas; sem destino: {missing or 'nenhuma'}")
