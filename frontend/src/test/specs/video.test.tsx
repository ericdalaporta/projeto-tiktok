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
  it("mostra player 9:16, download e só a SUGESTÃO do texto; editar é no planejamento (sem editor concorrente)", async () => {
    const calls = mockApi({
      "GET /anuncios/v1": ad({ hashtags: ["#garrafa", "#casa", "#tiktokshop"], sugestao: { legenda: "Original.", hashtags: ["#garrafa"] } }),
      "GET /anuncios": { anuncios: [ad()], conta: account().conta },
      "GET /tiktok": tiktok,
      "GET /tiktok/contas/ct1/criador": criador,
      "GET /anuncios/v1/publicacoes": { publicacoes: [] },
      "GET /anuncios/v1/rascunho-tiktok": { envios: [], real: false, pessoa_real: false },
      "GET /planos-publicacao": { planos: [], real: false },
      "POST /planos-publicacao": (b: unknown) => ({ id: "pl1", ...(b as object), estado: "planejado" }),
    });
    const user = userEvent.setup();
    video();
    expect(await screen.findByTestId("player")).toHaveAttribute("src", "/files/v.mp4");
    const dl = screen.getByTestId("download");
    expect(dl).toHaveAttribute("download", "garrafa-azul.mp4");
    expect(dl).toHaveAttribute("href", "/files/v.mp4");
    expect(screen.getByText("Vídeo de demonstração (simulado)")).toBeInTheDocument();
    const suggestion = screen.getByTestId("post-suggestion");
    expect(within(suggestion).getByTestId("post-text").tagName).toBe("P");          // não é campo de edição
    expect(within(suggestion).queryByRole("textbox")).toBeNull();
    expect(screen.queryByTestId("post-save")).toBeNull();
    expect(suggestion).toHaveTextContent("Descrição da publicação (sugestão)");
    expect(screen.getByText("Legendas do vídeo")).toBeInTheDocument();             // nomes que não se confundem
    // caminho A: do vídeo para o editor da publicação, já com o texto do vídeo
    await user.click(within(suggestion).getByTestId("plan-from-video"));
    const editor = await screen.findByTestId("plan-editor");
    await waitFor(() => expect(within(editor).getByTestId("plan-text")).toHaveValue("Garrafa azul.\n\nVídeo criado com IA."));
    expect(within(editor).getByTestId("plan-tags")).toHaveValue("#garrafa #casa #tiktokshop");
    expect(within(editor).getByTestId("plan-timezone")).toHaveTextContent("Horário de");
    await user.clear(within(editor).getByTestId("plan-text"));
    await user.type(within(editor).getByTestId("plan-text"), "Só hoje.");
    await user.click(within(editor).getByTestId("plan-save"));
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.path === "/planos-publicacao")).toBe(true));
    const body = calls.find((c) => c.method === "POST" && c.path === "/planos-publicacao")!.body as Record<string, unknown>;
    expect(body).toMatchObject({ video: "v1", legenda: "Só hoje.", hashtags: ["#garrafa", "#casa", "#tiktokshop"], chave: expect.stringMatching(/^plano-/) });
    expect(new Date(body.quando as string).getTime()).toBeGreaterThan(Date.now());
    expect(typeof body.fuso).toBe("string");
    expect(calls.some((c) => c.method === "PATCH" && c.path === "/anuncios/v1")).toBe(false);   // o texto do vídeo não mudou
    expect(calls.some((c) => c.method === "POST" && c.path.startsWith("/anuncios"))).toBe(false); // nada foi produzido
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
      "GET /anuncios/v1/rascunho-tiktok": { envios: [], real: false, pessoa_real: false },
      "GET /planos-publicacao": { planos: [], real: false },
      "POST /anuncios/v1/publicacoes": { id: "pb1", estado: "agendada" },
    });
    const user = userEvent.setup();
    video();
    // a simulação fica recolhida, separada do caminho real (compartilhar e planejar)
    const sim = await screen.findByTestId("sim-section");
    expect(sim).not.toHaveAttribute("open");
    await user.click(within(sim).getByText("Publicação automática (simulação)"));
    expect(sim).toHaveAttribute("open");
    const panel = await within(sim).findByTestId("publish-panel");
    expect(within(panel).getAllByText(/Simula/).length).toBeGreaterThan(0);
    expect(within(panel).queryByText(/TikTok Shop|Produto vinculado/)).toBeNull();      // nada de carrinho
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

  it("página de publicações: planejamento no calendário, simulação recolhida e sem post com produto", async () => {
    mockApi({
      "GET /tiktok": tiktok,
      "GET /planos-publicacao": { planos: [], real: false },
      "GET /publicacoes": {
        publicacoes: [
          { id: "p1", conta: "ct1", video: "v1", estado: "publicada", estado_nome: "", agendado: "2026-12-15T10:00:00+00:00", criado: null, publicado_em: "2026-12-15T10:00:05+00:00", erro: "", tentativas: 0, legenda: "Garrafa", hashtags: [], privacidade: "SELF_ONLY", privacidade_nome: "Só eu", comercial: { ativo: false, sua_marca: false, conteudo_de_marca: false }, ia: true, produto: null, cancelavel: false, simulada: true },
        ],
        contas: [conta],
        real: false,
      },
    });
    renderRoute([{ path: "/publicacoes", element: <PublishingPage /> }], "/publicacoes");
    expect(await screen.findByTestId("calendar")).toBeInTheDocument();
    expect(screen.getByTestId("plans-note")).toHaveTextContent("A Cenara não publica sozinha");
    const sim = screen.getByTestId("sim-section");
    expect(sim).not.toHaveAttribute("open");
    expect(within(sim).getByTestId("sim-banner")).toBeInTheDocument();
    expect(await within(sim).findByText("Publicada (simulação)")).toBeInTheDocument();
    expect(screen.queryByText("Post com produto")).toBeNull();
    expect(screen.queryByText("Indisponível")).toBeNull();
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
