import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import VideoPage from "@/features/video/VideoPage";
import { postText } from "@/components/publishing/SharePanel";
import { ad, mockApi, renderRoute, setLanguage } from "../utils";

const conta = { id: "ct1", apelido: "Minha loja", usuario: "minha_loja", simulada: true, privada: false, estado: "conectada", precisa_reconectar: false };
const tiktok = { real: false, contas: [conta], declaracao: "", declaracao_marca: "", aviso: "", privacidades: {}, posts_por_dia: 15, loja: { disponivel: false, simulada: true, motivo: "" } };
const criador = { creator_nickname: "Minha loja", creator_username: "minha_loja", privacy_level_options: [], privacidades: [], comment_disabled: false, duet_disabled: false, stitch_disabled: false, max_video_post_duration_sec: 600, pode_publicar: true };
const envio = (estado: string) => ({ id: "rs1", conta: "ct1", video: "v1", estado, estado_nome: "", simulado: true, erro: "", criado: 1, atualizado: 1, legenda_transferida: false, ancora_produto: false });

function page(routes: Record<string, unknown> = {}) {
  const calls = mockApi({
    "GET /anuncios/v1": ad({ chamada_carrinho: true, texto_editado: true, hashtags: ["#garrafa", "#tiktokshop", "#achadinhos"] }),
    "GET /tiktok": tiktok,
    "GET /tiktok/contas/ct1/criador": criador,
    "GET /anuncios/v1/publicacoes": { publicacoes: [] },
    "GET /anuncios/v1/rascunho-tiktok": { envios: [], real: false, pessoa_real: false },
    "GET /files/v.mp4": {},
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
});

describe("levar para o TikTok (Missão 9)", () => {
  it("sem Web Share: baixar e copiar; passo a passo com produto e rótulo de IA; aviso do carrinho", async () => {
    const user = userEvent.setup();
    page();
    const panel = await screen.findByTestId("share-panel");
    expect(within(panel).queryByTestId("share-video")).toBeNull();
    expect(within(panel).getByTestId("share-download")).toHaveAttribute("download", "garrafa-azul.mp4");
    expect(within(panel).getByTestId("share-cart-warning")).toHaveTextContent("Adicione o produto");
    const steps = within(panel).getByTestId("share-steps");
    expect(steps).toHaveTextContent("Adicionar link");
    expect(steps).toHaveTextContent("gerado por IA");
    await user.click(within(panel).getByTestId("share-copy"));
    expect(await navigator.clipboard.readText()).toBe("Garrafa azul.\n\nVídeo criado com IA.\n\n#garrafa #tiktokshop #achadinhos");
  });

  it("com Web Share: compartilha o ARQUIVO mp4 com o texto; cancelar não é erro", async () => {
    const share = vi.fn().mockRejectedValueOnce(new DOMException("x", "AbortError")).mockResolvedValue(undefined);
    nav.share = share;
    nav.canShare = vi.fn(() => true);
    const user = userEvent.setup();
    page();
    const btn = await screen.findByTestId("share-video");
    expect(btn).toHaveTextContent("Compartilhar vídeo");
    await user.click(btn);
    await waitFor(() => expect(share).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("status")).toBeNull();
    await user.click(btn);
    await waitFor(() => expect(share).toHaveBeenCalledTimes(2));
    const arg = share.mock.calls[1]![0] as { files: File[]; text: string };
    expect(arg.files[0]!.name).toBe("garrafa-azul.mp4");
    expect(arg.files[0]!.type).toBe("video/mp4");
    expect(arg.text).toContain("#tiktokshop");
  });

  it("navegador que não aceita o arquivo: explica e oferece baixar", async () => {
    nav.share = vi.fn();
    nav.canShare = vi.fn(() => false);
    const user = userEvent.setup();
    page();
    await user.click(await screen.findByTestId("share-video"));
    expect(await screen.findByRole("status")).toHaveTextContent("Baixe o vídeo e copie a descrição");
    expect(nav.share).not.toHaveBeenCalled();
  });

  it("enviar rascunho manda a conta e uma chave de clique", async () => {
    const user = userEvent.setup();
    const calls = page({
      "POST /anuncios/v1/rascunho-tiktok": envio("upload_iniciado"),
    });
    await user.click(await screen.findByTestId("draft-send"));
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.path === "/anuncios/v1/rascunho-tiktok")).toBe(true));
    const post = calls.find((c) => c.method === "POST" && c.path === "/anuncios/v1/rascunho-tiktok")!;
    expect(post.body).toMatchObject({ conta: "ct1", chave: expect.stringMatching(/^rasc-/) });
  });

  it("lista de envios mostra o estado do rascunho", async () => {
    page({ "GET /anuncios/v1/rascunho-tiktok": { envios: [envio("aguardando_cliente")], real: false, pessoa_real: false } });
    const st = await screen.findByTestId("draft-state");
    expect(st).toHaveTextContent("Aguardando você finalizar no TikTok");
    expect(st).not.toHaveTextContent(/^Publicado/);
    expect(screen.getByTestId("draft-send")).toBeDisabled();             // já há um envio ativo
  });

  it("pessoa real: sem botão de envio, com o motivo", async () => {
    page({ "GET /anuncios/v1/rascunho-tiktok": { envios: [], real: false, pessoa_real: true } });
    expect(await screen.findByTestId("draft-real-person")).toHaveTextContent("pessoa real");
    expect(screen.queryByTestId("draft-send")).toBeNull();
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
