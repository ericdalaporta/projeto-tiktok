import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import VideoPage from "@/features/video/VideoPage";
import PublishingPage from "@/features/publishing/PublishingPage";
import { account, ad, mockApi, renderRoute, setLanguage } from "../utils";

const conta = { id: "ct1", apelido: "Minha loja (demonstração)", usuario: "minha_loja", simulada: true, privada: false, estado: "conectada", precisa_reconectar: false };
const tiktok = {
  real: false,
  contas: [conta],
  declaracao: "",
  declaracao_marca: "",
  aviso: "",
  privacidades: {},
  posts_por_dia: 15,
  loja: { disponivel: false, simulada: true, motivo: "" },
};
const criador = {
  creator_nickname: "Minha loja",
  creator_username: "minha_loja",
  privacy_level_options: ["PUBLIC_TO_EVERYONE", "SELF_ONLY"],
  privacidades: [
    { id: "PUBLIC_TO_EVERYONE", nome: "Todo mundo" },
    { id: "SELF_ONLY", nome: "Só eu" },
  ],
  comment_disabled: false,
  duet_disabled: true,
  stitch_disabled: false,
  max_video_post_duration_sec: 600,
  pode_publicar: true,
};

beforeEach(async () => {
  await setLanguage("pt-BR");
});

function video(at = "/anuncio/v1") {
  return renderRoute([{ path: "/anuncio/:id", element: <VideoPage /> }, { path: "/meus-videos", element: <p>lista</p> }], at);
}

describe("vídeo pronto", () => {
  it("mostra player 9:16, download e o texto do post editável", async () => {
    const calls = mockApi({
      "GET /anuncios/v1": ad(),
      "PATCH /anuncios/v1": (b: unknown) => ad({ legenda: (b as { legenda: string }).legenda }),
      "GET /tiktok": tiktok,
      "GET /tiktok/contas/ct1/criador": criador,
      "GET /anuncios/v1/publicacoes": { publicacoes: [] },
    });
    const user = userEvent.setup();
    video();
    expect(await screen.findByTestId("player")).toHaveAttribute("src", "/files/v.mp4");
    const dl = screen.getByTestId("download");
    expect(dl).toHaveAttribute("download", "garrafa-azul.mp4");
    expect(dl).toHaveAttribute("href", "/files/v.mp4");
    expect(screen.getByText("Vídeo de demonstração (simulado)")).toBeInTheDocument();
    const txt = screen.getByTestId("post-text");
    await user.clear(txt);
    await user.type(txt, "Novo texto");
    await user.click(screen.getByTestId("post-save"));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
    expect(calls.find((c) => c.method === "PATCH")!.body).toMatchObject({ legenda: "Novo texto", hashtags: ["#tiktokshop"] });
  });

  it("em produção mostra as etapas traduzidas pelo id", async () => {
    mockApi({
      "GET /anuncios/v1": ad({
        estado: "produzindo",
        video: null,
        etapas: [
          { id: "analise", texto: "x", estado: "feito" },
          { id: "quadros", texto: "x", estado: "atual" },
          { id: "montagem", texto: "x", estado: "pendente" },
        ],
      }),
    });
    video();
    const steps = await screen.findByTestId("steps");
    expect(within(steps).getByText("Preparando as cenas em primeira pessoa")).toBeInTheDocument();
    expect(steps.querySelector('[data-step="quadros"]')).toHaveAttribute("data-state", "atual");
  });

  it("falhou: explica que nada foi descontado e tenta de novo com confirmação", async () => {
    const calls = mockApi({
      "GET /anuncios/v1": ad({ estado: "falhou", video: null, erro: "Não conseguimos terminar este vídeo agora." }),
      "POST /anuncios/v1/tentar": ad({ estado: "produzindo", video: null }),
      "GET /conta": account(),
      "GET /anuncios": { anuncios: [], conta: account().conta },
    });
    const user = userEvent.setup();
    video();
    expect(await screen.findByText("Não conseguimos terminar este vídeo agora.")).toBeInTheDocument();
    await user.click(screen.getByTestId("regenerate"));
    expect(await screen.findByText(/descontado só se a nova versão ficar pronta/)).toBeInTheDocument();
    await user.click(screen.getByTestId("regenerate-confirm"));
    await waitFor(() => expect(calls.some((c) => c.path === "/anuncios/v1/tentar")).toBe(true));
    expect(calls.find((c) => c.path === "/anuncios/v1/tentar")!.body).toMatchObject({ confirmado: true });
  });
});

describe("publicação simulada", () => {
  it("só publica com privacidade escolhida e consentimento; tudo rotulado como simulação", async () => {
    const calls = mockApi({
      "GET /anuncios/v1": ad(),
      "GET /tiktok": tiktok,
      "GET /tiktok/contas/ct1/criador": criador,
      "GET /anuncios/v1/publicacoes": { publicacoes: [] },
      "POST /anuncios/v1/publicacoes": { id: "pb1", estado: "agendada" },
    });
    const user = userEvent.setup();
    video();
    const panel = await screen.findByTestId("publish-panel");
    expect(within(panel).getAllByText(/Simula/).length).toBeGreaterThan(0);
    expect(await within(panel).findByText(/exige a API do TikTok Shop/)).toBeInTheDocument();
    const submit = within(panel).getByTestId("publish-submit");
    expect(submit).toHaveTextContent("Publicar (simulação)");
    expect(submit).toBeDisabled();                                      // sem privacidade padrão
    await waitFor(() => expect(within(panel).getByText("@minha_loja")).toBeInTheDocument());
    await user.click(within(panel).getByTestId("privacy"));
    await user.click(await screen.findByRole("option", { name: "Todo mundo" }));
    expect(submit).toBeDisabled();                                      // sem consentimento
    await user.click(within(panel).getByTestId("consent"));
    expect(submit).toBeEnabled();
    await user.click(submit);
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.path === "/anuncios/v1/publicacoes")).toBe(true));
    const body = calls.find((c) => c.method === "POST" && c.path === "/anuncios/v1/publicacoes")!.body as Record<string, unknown>;
    expect(body).toMatchObject({
      conta: "ct1",
      privacidade: "PUBLIC_TO_EVERYONE",
      comentarios: false,
      dueto: false,
      stitch: false,
      comercial: { ativo: false, sua_marca: false, conteudo_de_marca: false },
      quando: "agora",
      consentimento: true,
    });
  });

  it("página de publicações separa post comum de post com produto e mostra o fuso", async () => {
    mockApi({
      "GET /tiktok": tiktok,
      "GET /publicacoes": {
        publicacoes: [
          { id: "p1", conta: "ct1", video: "v1", estado: "publicada", estado_nome: "", agendado: "2026-12-15T10:00:00+00:00", criado: null, publicado_em: "2026-12-15T10:00:05+00:00", erro: "", tentativas: 0, legenda: "Garrafa", hashtags: [], privacidade: "SELF_ONLY", privacidade_nome: "Só eu", comercial: { ativo: false, sua_marca: false, conteudo_de_marca: false }, ia: true, produto: null, cancelavel: false, simulada: true },
        ],
        contas: [conta],
        real: false,
      },
    });
    renderRoute([{ path: "/publicacoes", element: <PublishingPage /> }], "/publicacoes");
    expect(await screen.findByTestId("sim-banner")).toBeInTheDocument();
    expect(screen.getByText("Publicada (simulação)")).toBeInTheDocument();
    expect(screen.getByText("Post com produto")).toBeInTheDocument();
    expect(screen.getByText("Indisponível")).toBeInTheDocument();
    expect(screen.getByText(/Horários em/)).toBeInTheDocument();
  });
});

describe("vídeo que não terminou e avaliação", () => {
  it("vídeo que falhou nunca toca", async () => {
    mockApi({ "GET /anuncios/v1": ad({ estado: "falhou", video: null, capa: null, erro: "Não terminou." }), "GET /conta": account() });
    video();
    expect(await screen.findByText("Não foi possível terminar")).toBeInTheDocument();
    expect(screen.queryByTestId("player")).toBeNull();
    expect(screen.queryByTestId("download")).toBeNull();
  });

  it("avaliação com estrelas e problemas, sem prometer treinar modelos", async () => {
    const calls = mockApi({
      "GET /anuncios/v1": ad(),
      "GET /conta": account(),
      "GET /tiktok": tiktok,
      "GET /tiktok/contas/ct1/criador": criador,
      "GET /anuncios/v1/publicacoes": { publicacoes: [] },
      "POST /anuncios/v1/avaliacao": (b: unknown) => ad({ avaliacao: { ...(b as { estrelas: number; problemas: string[]; comentario: string }) } }),
    });
    const user = userEvent.setup();
    video();
    const box = await screen.findByTestId("rating");
    expect(box).not.toHaveTextContent(/trein/i);
    await user.click(within(box).getByRole("radio", { name: "3 estrelas" }));
    await user.click(await within(box).findByRole("button", { name: "Mãos estranhas" }));
    await user.click(within(box).getByTestId("rating-send"));
    await waitFor(() => expect(calls.some((c) => c.path === "/anuncios/v1/avaliacao")).toBe(true));
    expect(calls.find((c) => c.path === "/anuncios/v1/avaliacao")!.body).toEqual({ estrelas: 3, problemas: ["maos"], comentario: "" });
  });
});
