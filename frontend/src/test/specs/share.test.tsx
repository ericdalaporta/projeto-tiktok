import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import VideoPage from "@/features/video/VideoPage";
import { fetchVideoFile, postText, shareFile } from "@/components/publishing/SharePanel";
import { copyText } from "@/lib/clipboard";
import { ad, mockApi, renderRoute, setLanguage } from "../utils";

const conta = { id: "ct1", apelido: "Minha loja", usuario: "minha_loja", simulada: true, privada: false, estado: "conectada", precisa_reconectar: false };
const tiktok = { real: false, contas: [conta], declaracao: "", declaracao_marca: "", aviso: "", privacidades: {}, posts_por_dia: 15, loja: { disponivel: false, simulada: true, motivo: "" } };
const criador = { creator_nickname: "Minha loja", creator_username: "minha_loja", privacy_level_options: [], privacidades: [], comment_disabled: false, duet_disabled: false, stitch_disabled: false, max_video_post_duration_sec: 600, pode_publicar: true };
const envio = (estado: string) => ({ id: "rs1", conta: "ct1", video: "v1", estado, estado_nome: "", simulado: true, erro: "", criado: 1, atualizado: 1, legenda_transferida: false, ancora_produto: false });
const mp4 = () => new Response(new Uint8Array([0, 0, 0, 24, 102, 116, 121, 112]), { status: 200, headers: { "Content-Type": "video/mp4" } });

function page(routes: Record<string, unknown> = {}) {
  const calls = mockApi({
    "GET /anuncios/v1": ad({ chamada_carrinho: true, texto_editado: true, hashtags: ["#garrafa", "#tiktokshop", "#achadinhos"] }),
    "GET /tiktok": tiktok,
    "GET /tiktok/contas/ct1/criador": criador,
    "GET /anuncios/v1/publicacoes": { publicacoes: [] },
    "GET /anuncios/v1/rascunho-tiktok": { envios: [], real: false, pessoa_real: false },
    "GET /planos-publicacao": { planos: [], real: false },
    "GET /files/v.mp4": () => mp4(),
    ...routes,
  });
  renderRoute([{ path: "/anuncio/:id", element: <VideoPage /> }], "/anuncio/v1");
  return calls;
}

const nav = navigator as unknown as Record<string, unknown>;
beforeEach(async () => {
  await setLanguage("pt-BR");
});
afterEach(() => {
  delete nav.share;
  delete nav.canShare;
  delete nav.userActivation;
});

describe("levar para o TikTok: compartilhar, baixar, copiar", () => {
  it("sem Web Share: baixar e copiar; passos com a conta certa e o rótulo de IA; nada de vincular produto", async () => {
    const user = userEvent.setup();
    page();
    const panel = await screen.findByTestId("share-panel");
    expect(within(panel).queryByTestId("share-video")).toBeNull();
    expect(within(panel).getByTestId("share-download")).toHaveAttribute("download", "garrafa-azul.mp4");
    // vídeo antigo que cita o carrinho: o limite é explicado, sem pedir para refazer
    const warning = within(panel).getByTestId("share-cart-warning");
    expect(warning).toHaveTextContent("esse convite fica sem destino");
    expect(warning).not.toHaveTextContent(/refa[zç]|gerar de novo|crédito/i);
    const steps = within(panel).getByTestId("share-steps");
    expect(steps).toHaveTextContent("conta certa do TikTok");
    expect(steps).toHaveTextContent("Conteúdo gerado por IA");
    expect(steps).toHaveTextContent("não substitui o rótulo");
    expect(steps).not.toHaveTextContent(/Adicionar link|TikTok Shop|carrinho/);
    await user.click(within(panel).getByTestId("share-copy"));
    expect(await navigator.clipboard.readText()).toBe("Garrafa azul.\n\nVídeo criado com IA.\n\n#garrafa #tiktokshop #achadinhos");
    expect(within(panel).getByTestId("share-copy")).toHaveTextContent("Copiado");
  });

  it("cópia sem permissão: nunca mostra 'Copiado'; mostra o texto selecionado para copiar à mão", async () => {
    const user = userEvent.setup();
    page();
    const panel = await screen.findByTestId("share-panel");
    vi.spyOn(navigator.clipboard, "writeText").mockRejectedValue(new DOMException("negado", "NotAllowedError"));
    (document as unknown as { execCommand: () => boolean }).execCommand = () => false;
    await user.click(within(panel).getByTestId("share-copy"));
    const manual = await within(panel).findByTestId("manual-copy");
    expect(within(panel).getByTestId("share-copy")).not.toHaveTextContent("Copiado");
    expect(within(panel).getByTestId("share-copy")).toHaveAttribute("data-copy-state", "failed");
    expect(within(manual).getByRole("textbox")).toHaveValue("Garrafa azul.\n\nVídeo criado com IA.\n\n#garrafa #tiktokshop #achadinhos");
    expect(manual).toHaveTextContent("Não foi possível copiar automaticamente");
  });

  it("copyText: sem a API de área de transferência usa o caminho antigo; sem nenhum, diz que não há suporte", async () => {
    const original = Object.getOwnPropertyDescriptor(navigator, "clipboard");
    Object.defineProperty(navigator, "clipboard", { value: undefined, configurable: true });
    try {
      (document as unknown as { execCommand: () => boolean }).execCommand = () => true;
      expect(await copyText("oi")).toBe("copied");
      (document as unknown as { execCommand: () => boolean }).execCommand = () => false;
      expect(await copyText("oi")).toBe("unsupported");
    } finally {
      if (original) Object.defineProperty(navigator, "clipboard", original);
      else delete (navigator as unknown as Record<string, unknown>).clipboard;
    }
  });

  it("com Web Share: compartilha o ARQUIVO mp4 com o texto; cancelar não é erro; clique duplo não abre dois menus", async () => {
    let cancelMenu: () => void = () => {};
    const share = vi
      .fn()
      .mockImplementationOnce(() => new Promise<void>((_, reject) => (cancelMenu = () => reject(new DOMException("x", "AbortError")))))
      .mockResolvedValue(undefined);
    nav.share = share;
    nav.canShare = vi.fn(() => true);
    const user = userEvent.setup();
    const calls = page();
    const btn = await screen.findByTestId("share-video");
    expect(btn).toHaveTextContent("Compartilhar vídeo");
    await user.dblClick(btn);                                                // o menu do primeiro clique ainda está aberto
    await waitFor(() => expect(share).toHaveBeenCalledTimes(1));
    await user.click(btn);
    expect(share).toHaveBeenCalledTimes(1);
    expect(calls.filter((c) => c.path === "/files/v.mp4")).toHaveLength(1);
    cancelMenu();
    await waitFor(() => expect(btn).toBeEnabled());
    expect(screen.queryByTestId("share-status")).toBeNull();                 // cancelar o menu: sem mensagem de erro
    await user.click(btn);
    await waitFor(() => expect(share).toHaveBeenCalledTimes(2));
    expect(calls.filter((c) => c.path === "/files/v.mp4")).toHaveLength(1);  // o arquivo baixado é reaproveitado
    const arg = share.mock.calls[1]![0] as { files: File[]; text: string };
    expect(arg.files[0]!.name).toBe("garrafa-azul.mp4");
    expect(arg.files[0]!.type).toBe("video/mp4");
    expect(arg.text).toContain("#tiktokshop");
  });

  it("link vencido ou sem permissão (403): explica e não abre o menu", async () => {
    nav.share = vi.fn();
    nav.canShare = vi.fn(() => true);
    const user = userEvent.setup();
    page({ "GET /files/v.mp4": () => new Response("nao", { status: 403 }) });
    await user.click(await screen.findByTestId("share-video"));
    expect(await screen.findByTestId("share-status")).toHaveTextContent("expirou");
    expect(nav.share).not.toHaveBeenCalled();
  });

  it("resposta que não é vídeo, vazia ou sem rede: falha sem criar o arquivo", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("<html>", { status: 200, headers: { "Content-Type": "text/html" } }));
    expect(await fetchVideoFile("/x", "a.mp4")).toBe("failed");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(new Uint8Array(0), { status: 200, headers: { "Content-Type": "video/mp4" } }));
    expect(await fetchVideoFile("/x", "a.mp4")).toBe("failed");                  // arquivo vazio
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("x", { status: 500 }));
    expect(await fetchVideoFile("/x", "a.mp4")).toBe("failed");
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("rede"));
    expect(await fetchVideoFile("/x", "a.mp4")).toBe("failed");
    // a conexão cai no meio do arquivo (revisão da Missão 10): falha tratada, sem rejeição solta
    const caiu = new Response("x", { status: 200, headers: { "Content-Type": "video/mp4" } });
    vi.spyOn(caiu, "blob").mockRejectedValue(new TypeError("conexão perdida"));
    vi.spyOn(globalThis, "fetch").mockResolvedValue(caiu);
    expect(await fetchVideoFile("/x", "a.mp4")).toBe("failed");
  });

  it("toque perdido durante o download: pede um segundo toque em 'Compartilhar agora'", async () => {
    const share = vi.fn().mockResolvedValue(undefined);
    nav.share = share;
    nav.canShare = vi.fn(() => true);
    nav.userActivation = { isActive: false };
    const user = userEvent.setup();
    page();
    await user.click(await screen.findByTestId("share-video"));
    expect(await screen.findByTestId("share-status")).toHaveTextContent("Compartilhar agora");
    expect(share).not.toHaveBeenCalled();
    nav.userActivation = { isActive: true };
    await user.click(screen.getByTestId("share-now"));
    await waitFor(() => expect(share).toHaveBeenCalledTimes(1));
    expect(await screen.findByTestId("share-status")).toHaveTextContent("finalize no app");
  });

  it("navegador que não aceita o arquivo: explica e oferece baixar", async () => {
    nav.share = vi.fn();
    nav.canShare = vi.fn(() => false);
    const user = userEvent.setup();
    page();
    await user.click(await screen.findByTestId("share-video"));
    expect(await screen.findByTestId("share-status")).toHaveTextContent("Baixe o vídeo e copie a descrição");
    expect(nav.share).not.toHaveBeenCalled();
  });

  it("shareFile: erro de permissão pede outro toque; erro desconhecido não vira sucesso", async () => {
    const f = new File([new Uint8Array([1])], "a.mp4", { type: "video/mp4" });
    nav.canShare = vi.fn(() => true);
    nav.share = vi.fn().mockRejectedValue(new DOMException("x", "NotAllowedError"));
    expect(await shareFile(f, "t")).toBe("needs-tap");
    nav.share = vi.fn().mockRejectedValue(new Error("??"));
    expect(await shareFile(f, "t")).toBe("failed");
    nav.canShare = vi.fn(() => {
      throw new TypeError("x");
    });
    expect(await shareFile(f, "t")).toBe("unsupported");
  });
});

describe("envio como rascunho (simulação) e pessoa real", () => {
  it("enviar rascunho manda a conta e uma chave de clique", async () => {
    const user = userEvent.setup();
    const calls = page({ "POST /anuncios/v1/rascunho-tiktok": envio("upload_iniciado") });
    await user.click(within(await screen.findByTestId("sim-section")).getByText("Publicação automática (simulação)"));
    await user.click(await screen.findByTestId("draft-send"));
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.path === "/anuncios/v1/rascunho-tiktok")).toBe(true));
    const post = calls.find((c) => c.method === "POST" && c.path === "/anuncios/v1/rascunho-tiktok")!;
    expect(post.body).toMatchObject({ conta: "ct1", chave: expect.stringMatching(/^rasc-/) });
  });

  it("lista de envios mostra o estado do rascunho e nunca 'publicado' sem confirmação", async () => {
    page({ "GET /anuncios/v1/rascunho-tiktok": { envios: [envio("aguardando_cliente")], real: false, pessoa_real: false } });
    const st = await screen.findByTestId("draft-state");
    expect(st).toHaveTextContent("Aguardando você finalizar no TikTok");
    expect(st).not.toHaveTextContent(/^Publicado/);
    expect(screen.getByTestId("draft-send")).toBeDisabled();             // já há um envio ativo
  });

  it("pessoa real: sem envio automático, com o motivo; compartilhar manual avisa sem prometer impedir", async () => {
    page({ "GET /anuncios/v1/rascunho-tiktok": { envios: [], real: false, pessoa_real: true } });
    expect(await screen.findByTestId("draft-real-person")).toHaveTextContent("pessoa real");
    expect(screen.queryByTestId("draft-send")).toBeNull();
    const notice = await screen.findByTestId("share-real-person");
    expect(notice).toHaveTextContent("não envia nem publica automaticamente");
    expect(notice).not.toHaveTextContent(/impede|bloqueia o download/);
  });

  it("restaurar o texto sugerido manda só o pedido de restauração", async () => {
    const user = userEvent.setup();
    const calls = page({ "PATCH /anuncios/v1": ad({ texto_editado: false }) });
    await user.click(await screen.findByTestId("post-restore"));
    await waitFor(() => expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({ restaurar_texto: true }));
  });

  it("texto do post = descrição + hashtags", () => {
    expect(postText({ legenda: "Oi.", hashtags: ["#a", "#b"] })).toBe("Oi.\n\n#a #b");
  });
});
