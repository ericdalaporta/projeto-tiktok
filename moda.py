"""Modo Moda: vídeo realista de uma pessoa adulta FICTÍCIA vestindo a peça enviada pelo cliente.

Pipeline (B, a mais simples que entrega movimento gerado de verdade — docs/MODA.md):
  1. leitura da peça (o mesmo passo de análise dos outros modos, modelo de texto gratuito);
  2. UM quadro de referência: um modelo de edição de imagem recebe a foto da peça (e, se houver, outra foto da peça e
     a foto de uma pessoa adulta AUTORIZADA) e gera a pessoa vestindo a peça na cena do estilo escolhido;
  3. UMA tomada contínua de vídeo gerado a partir desse quadro (a mesma pessoa do começo ao fim, sem emendas entre
     cenas): 10 s no Essencial, 15 s no Pro, com um modelo 720p nativo que gera a duração inteira num pedido só;
  4. texto promocional opcional gravado localmente (FFmpeg/libass, os mesmos 15 estilos das legendas);
  5. exportação MP4 9:16, na mesma biblioteca e publicação dos outros modos.
Sem narração, sem reconhecimento de fala, sem personagem persistente, sem troca de rosto, sem treino de LoRA.
Nada aqui chama provedor: só monta os pedidos e o roteiro. Os custos entram pela reserva financeira de sempre."""
from __future__ import annotations

import time
from decimal import Decimal

import registro

D = Decimal
QUADRO_MODELO = "fal-ai/flux-2/flash/edit"     # edição com várias referências, US$ 0,005/MP (≈ US$ 0,02 por quadro)
CENAS = 1                                      # uma tomada contínua: a pessoa não muda entre cenas
AUTORIZACAO_VERSAO = "moda-pessoa-v1"
AUTORIZACAO_TEXTO = ("Confirmo que a pessoa da foto de referência é maior de 18 anos e me autorizou, por escrito, a "
                     "usar a imagem dela para criar anúncios com inteligência artificial e publicá-los. Sou responsável "
                     "por essa autorização.")

# estilo: (nome, explicação para o cliente, cena do quadro, movimento da tomada)
ESTILOS: dict[str, tuple[str, str, str, str]] = {
    "espelho": ("Selfie no espelho", "A pessoa se grava no espelho do quarto, mostrando o look de frente e de lado.",
                "a mirror selfie in a tidy, softly lit bedroom: the person stands in front of a full-length mirror holding "
                "a smartphone at chest height; we see their reflection wearing the garment, full outfit visible",
                "The person slowly turns from facing the mirror to a three-quarter side view and back, showing how the "
                "garment fits; the phone stays in their hand and the mirror reflection moves consistently with them."),
    "celular": ("Gravando com o celular", "A pessoa segura o celular com o braço estendido e mostra a roupa.",
                "a casual smartphone selfie video frame at arm's length, natural daylight at home; the garment is "
                "clearly visible from the shoulders to the waist",
                "The person tilts the phone slightly down to show the garment, smiles naturally and steps back a little; "
                "handheld, casual and real-time."),
    "pose": ("Pose natural", "Poses leves e naturais, como numa foto de look do dia.",
             "a natural outfit-of-the-day photo against a clean light wall with soft daylight, full body visible",
             "The person shifts their weight, changes to a relaxed pose and adjusts the garment lightly with one hand; the camera "
             "holds steady with a subtle handheld feel."),
    "apresentacao": ("Apresentação da peça", "A pessoa mostra detalhes da peça: tecido, gola e mangas.",
                     "a waist-up view in a bright room, the garment fully visible and in focus",
                     "The person gently lifts a sleeve and smooths the fabric with one hand to show the texture, neckline and "
                     "finish, without changing the garment."),
    "lookbook": ("Lookbook", "Uma caminhada curta e elegante, como num lookbook.",
                 "a minimal lookbook frame in a bright, neutral studio corner, full body visible",
                 "The person takes two slow steps toward the camera and turns to the side, showing the drape and movement of the "
                 "fabric; smooth, steady camera."),
    "demonstracao": ("Caimento em movimento", "Movimentos simples para mostrar o caimento e o tecido em movimento.",
                     "a full-body frame in a bright living room with natural light",
                     "The person does a slow half turn and a small step so the fabric moves naturally; the garment keeps its "
                     "exact shape, color and print."),
}
PADRAO = "espelho"
# quem veste a peça quando o cliente não envia a foto de uma pessoa (fictícia, criada para cada vídeo)
PESSOAS = {"mulher": "a fictional adult woman in her late twenties with a natural look, average body, natural skin texture",
           "homem": "a fictional adult man in his late twenties with a natural look, average build, natural skin texture"}
PESSOA_PADRAO = "mulher"
HASHTAGS = {"pt-BR": ["#moda", "#look", "#tiktokshop", "#achadinhos"], "en": ["#fashion", "#ootd", "#tiktokshop"],
            "es": ["#moda", "#outfit", "#tiktokshop"]}


def estilo(v: dict) -> str:
    e = str(((v.get("opcoes") or {}).get("estilo_moda")) or PADRAO)
    return e if e in ESTILOS else PADRAO


def pessoa(v: dict) -> str:
    p = str(((v.get("opcoes") or {}).get("pessoa_moda")) or PESSOA_PADRAO)
    return p if p in PESSOAS else PESSOA_PADRAO


def pessoa_autorizada(v: dict) -> bool:
    a = v.get("autorizacao_pessoa") or {}
    return bool(v.get("pessoa_img")) and a.get("versao") == AUTORIZACAO_VERSAO and bool(a.get("em"))


def registro_autorizacao() -> dict:
    return {"versao": AUTORIZACAO_VERSAO, "texto": AUTORIZACAO_TEXTO, "em": int(time.time())}


def _peca(v: dict) -> str:
    p = v.get("produto") or {}
    return (p.get("aparencia") or p.get("nome") or "the garment").strip()[:160]


def prompt_quadro(v: dict, refs: list[str]) -> str:
    """O quadro de referência: a pessoa vestindo EXATAMENTE a peça da imagem 1, na cena do estilo. `refs` diz o que é
    cada imagem enviada ("peca", "peca2", "pessoa"), na ordem."""
    papeis = []
    for k, r in enumerate(refs, 1):
        if r == "peca":
            papeis.append(f"Image {k} is the exact garment to be worn.")
        elif r == "peca2":
            papeis.append(f"Image {k} is another photo of the same garment: use it only to keep it identical.")
        elif r == "pessoa":
            papeis.append(f"Image {k} shows the adult person who wears the garment (authorized by them): keep their "
                          "face, hair, skin tone and body proportions; do not beautify or change their age.")
    quem = "the adult person from the reference image" if "pessoa" in refs else PESSOAS[pessoa(v)]
    cena = ESTILOS[estilo(v)][2]
    pedido = ((v.get("info") or v.get("fornecido_info") or "").strip())[:300]
    extra = f" Customer's direction (follow it if it does not change the garment): {pedido}." if pedido else ""
    return (f"{' '.join(papeis)} Photorealistic vertical 9:16 smartphone photo: {quem} wearing exactly the garment from "
            f"image 1 ({_peca(v)}), {cena}.{extra} The garment is identical to image 1: same color, fabric, print, "
            "pattern, logo, neckline, sleeves, length and fit; nothing added or removed, no extra garments covering it. "
            "Realistic human anatomy, five fingers on each hand, natural proportions, consistent mirror reflection if "
            "a mirror is present. Natural light, real shadows, no studio retouching. No text, captions, watermark, "
            "brand logos other than those on the garment, and no other people.")[:2000]


def prompt_video(v: dict) -> str:
    """O pedido de animação do quadro: um movimento humano natural, a peça intacta, uma tomada só, sem fala."""
    mov = ESTILOS[estilo(v)][3]
    return " ".join((f"{mov} One continuous real-time take from the first frame, vertical 9:16, authentic smartphone "
                     "footage with natural light. The person and the garment stay exactly as in the first frame: same "
                     "face, hair, body and the same garment color, print, logo, neckline, sleeves and length; the fabric "
                     "moves naturally with the body. Natural human motion and anatomy, five fingers, hands never merge "
                     "with the fabric or the phone; reflections stay consistent. No cuts, nothing appears or "
                     "disappears, nobody speaks, no on-screen text or watermark.").split())[:1800]


def roteiro(v: dict) -> dict:
    """Roteiro determinístico, sem modelo de texto: uma cena contínua; o texto promocional do cliente (opcional) vai na
    tela como a "fala escrita" da cena (sem narração, a legenda mostra o texto da cena). Nada é inventado sobre a peça."""
    texto = " ".join(str((v.get("opcoes") or {}).get("texto_tela") or "").split())[:90]
    nome = ((v.get("produto") or {}).get("nome") or (v.get("fornecido") or {}).get("nome") or "").strip()
    lingua = (v.get("opcoes") or {}).get("idioma") or v.get("idioma") or "pt-BR"
    legenda = " ".join(x for x in (nome + "." if nome else "", texto) if x).strip()
    return {"estilo": "moda", "estrategia": "apresentação da peça", "angulo": ESTILOS[estilo(v)][0],
            "alternativas": [], "continuidade": "One continuous take, same person, same place, same light.",
            "titulo": nome[:80] or "Look", "gancho": texto[:60],
            "cenas": [{"id": "1", "narracao": texto, "texto_tela": "", "ia": True, "tipo": "ia", "quadro": "produto",
                       "enquadramento": "full body", "camera": "estavel", "cena": "", "movimento": prompt_video(v)}],
            "legenda_post": legenda, "hashtags": list(HASHTAGS.get(lingua, HASHTAGS["pt-BR"]))}


# ── economia (projeção; nada medido) ──────────────────────────────────────────────────────
def custo(duracao_s: int, modelo_video: str, refacao: float = 0.30, quadro_refs: int = 2,
          tryon_usd: str = "0", falha_quadro: float = 0.15) -> dict:
    """Custo projetado por vídeo ENTREGUE de Moda (US$): quadro de referência (com refação do quadro), tomada contínua
    (com refação), prova virtual opcional (pipeline C). Sem voz, sem texto pago. Armazenamento e CPU ficam fora (são
    centavos: ver docs/MODA.md)."""
    clipe = registro.custo_clipe(modelo_video, duracao_s)
    if clipe["entregue_s"] + 0.05 < duracao_s:
        return {"viavel": False, "motivo": f"{registro.VIDEO[modelo_video]['nome']} não gera {duracao_s} s num pedido"}
    quadro = registro.custo_quadro(QUADRO_MODELO, quadro_refs) * D(str(1 + falha_quadro))
    tryon = D(tryon_usd) * D(str(1 + falha_quadro))
    video = clipe["usd"] * D(str(1 + refacao))
    total = quadro + tryon + video
    return {"viavel": True, "quadro_usd": quadro.quantize(D("0.0001")), "tryon_usd": tryon.quantize(D("0.0001")),
            "video_usd": video.quantize(D("0.0001")), "total_usd": total.quantize(D("0.0001")),
            "cobrado_s": clipe["cobrado_s"]}
