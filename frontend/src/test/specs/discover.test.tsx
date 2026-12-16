import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { HomePage } from "@/features/home/HomePage";
import CreatePage from "@/features/create/CreatePage";
import RadarPage from "@/features/radar/RadarPage";
import { account, ad, mockApi, renderRoute, setLanguage } from "../utils";

const fontes = [
  { id: "fastmoss", nome: "FastMoss REST API", disponivel: false, motivo: "termos de redistribuição não encontrados" },
  { id: "demonstracao", nome: "Demonstração (dados fictícios)", disponivel: true, motivo: "" },
];
const produto = (id: string, nome: string, categoria = "casa", comissao = 12) => ({
  id, nome, categoria, categoria_nome: categoria === "moda" ? "Moda" : "Casa e cozinha", preco: "R$ 49,90", preco_num: 49.9,
  comissao_pct: comissao, avaliacao: 4.5, indice_vendas: 30, tendencia: "subindo", demonstracao: true,
  modo_sugerido: categoria === "moda" ? "moda" : "pov_review",
});
const analise = {
  suficiente: true, videos: 36, periodo_dias: 60, mediana_views: 1800, engajamento_mediano_pct: 7.1, por_semana: 4.2,
  ultimos_30_dias: { views: 60584, likes: 3194, comments: 176, shares: 385, videos: 19, variacao_views_pct: 15 },
  recomendacoes: [{ titulo: "Publique mais à noite (18–21 h)", confianca: "média", porque: "mediana de 2400 contra 1100 (2,2×). É correlação." }],
};
const home = {
  "GET /conta": account(),
  "GET /anuncios": { anuncios: [], conta: account().conta },
  "GET /publicacoes": { publicacoes: [], contas: [], real: false },
};

beforeEach(async () => {
  await setLanguage("pt-BR");
});

describe("descobrir", () => {
  it("demonstração: números do mês rotulados, sem duração nem confiança, e sugestões que abrem a criação", async () => {
    const calls = mockApi({
      ...home,
      "GET /anuncios": { anuncios: [ad({ id: "a1", modo: "pov_review" })], conta: account().conta },
      "GET /perfil/analise": { disponivel: true, demonstracao: true, aviso: "Demonstração: perfil e números fictícios.", seguidores: 12480, analise },
      "GET /radar(\\?.*)?": {
        disponivel: true, demonstracao: true, aviso: "Demonstração.", fontes, categorias: {}, ordens: {},
        produtos: [{ ...produto("vestido-midi", "Vestido midi", "moda", 16), modo_sugerido: "moda" }, { ...produto("garrafa", "Garrafa térmica"), modo_sugerido: "pov_review" }],
      },
    });
    const user = userEvent.setup();
    const { router } = renderRoute([{ path: "/", element: <HomePage /> }, { path: "/criar", element: <p>criar</p> }], "/");
    const card = await screen.findByTestId("profile-insights");
    await waitFor(() => expect(within(card).getByText("60.584")).toBeInTheDocument());
    for (const k of ["Visualizações", "Curtidas", "Comentários", "Compartilhamentos", "Seguidores"]) expect(within(card).getByText(k)).toBeInTheDocument();
    expect(within(card).getByText("12.480")).toBeInTheDocument();
    expect(within(card).getByTestId("views-change")).toHaveTextContent("+15% vs. 30 dias antes");
    expect(within(card).getByText("Demonstração")).toBeInTheDocument();
    expect(within(card).getByText(/números fictícios/)).toBeInTheDocument();
    expect(within(card).getByText("Publique mais à noite (18–21 h)")).toBeInTheDocument();
    // nada de duração recomendada, rótulo de confiança, estatística verbosa nem "Projetos recentes"
    expect(screen.queryByText(/confiança/)).toBeNull();
    expect(screen.queryByText(/Prefira vídeos de/)).toBeNull();
    expect(screen.queryByText(/É correlação/)).toBeNull();
    expect(screen.queryByText("Projetos recentes")).toBeNull();
    // o que criar agora: só produtos do radar (rotulados), sem cartões de modo nem miniatura vertical
    const next = await screen.findByTestId("create-next");
    expect(within(next).getByTestId("next-product-vestido-midi")).toHaveTextContent("Modo sugerido: Moda");
    expect(within(next).getByTestId("next-product-vestido-midi")).toHaveTextContent("Moda · R$ 49,90 · comissão 16%");
    expect(within(next).getAllByTestId(/^next-product-/)).toHaveLength(2);       // só os que existem
    expect(within(next).queryAllByTestId(/^next-mode-/)).toHaveLength(0);
    expect(next.querySelector("img")).toBeNull();
    expect(within(next).getByText(/demonstração/)).toBeInTheDocument();
    expect(screen.getByTestId("radar-link")).toHaveAttribute("href", "/radar");
    await user.click(within(screen.getByTestId("next-product-vestido-midi")).getByRole("button", { name: /Criar vídeo/ }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/criar"));
    expect((router.state.location.state as { start: Record<string, unknown> }).start).toMatchObject({ mode: "moda", nome: "Vestido midi", foto: "" });
    expect(calls.some((c) => c.method !== "GET")).toBe(false);                   // sugerir não produz nada
  });

  it("cliente real: nenhum número nem produto inventado, só o motivo", async () => {
    mockApi({
      ...home,
      "GET /perfil/analise": { disponivel: false, demonstracao: false, motivo: "Precisa da conexão oficial com o TikTok." },
      "GET /radar(\\?.*)?": { disponivel: false, demonstracao: false, fontes, motivo: "Fonte licenciada." },
    });
    renderRoute([{ path: "/", element: <HomePage /> }], "/");
    expect(await screen.findByTestId("insights-unavailable")).toHaveTextContent("conexão oficial");
    expect(screen.queryByText("Curtidas")).toBeNull();
    expect(await screen.findByTestId("create-next-empty")).toHaveTextContent("Fonte licenciada.");
    expect(screen.queryByTestId("create-next")).toBeNull();
    expect(screen.queryByText("Demonstração")).toBeNull();
  });

  it("radar: filtra por categoria e o produto vira um rascunho (sem foto inventada)", async () => {
    const calls = mockApi({
      "GET /radar(\\?.*)?": (_b: unknown, path: string) => ({
        disponivel: true, demonstracao: true, aviso: "Demonstração: produtos e números fictícios.", fontes,
        categorias: { casa: "Casa e cozinha", moda: "Moda" }, ordens: { tendencia: "Em alta", comissao: "Maior comissão" },
        produtos: path.includes("categoria=moda") ? [produto("vestido-midi", "Vestido midi", "moda", 16)] : [produto("garrafa", "Garrafa térmica"), produto("vestido-midi", "Vestido midi", "moda", 16)],
      }),
      "GET /conta": account(),
      "GET /preferencias": { preferencias: {} },
      "GET /vozes": { vozes: [], frase: "" },
      "GET /radar/:id": { disponivel: true, demonstracao: true, aviso: "Demonstração.", produto: { ...produto("vestido-midi", "Vestido midi", "moda", 16), modo_sugerido: "moda", por_que: "Tendência subindo (números fictícios).", ideias: ["Mostre em uso"] } },
    });
    const user = userEvent.setup();
    const { router } = renderRoute([{ path: "/radar", element: <RadarPage /> }, { path: "/criar", element: <CreatePage /> }], "/radar");
    expect(await screen.findByTestId("radar-demo")).toHaveTextContent("fictícios");
    expect(within(screen.getByTestId("radar-list")).getAllByRole("button")).toHaveLength(2);
    await user.click(screen.getByRole("radio", { name: "Moda" }));
    await waitFor(() => expect(within(screen.getByTestId("radar-list")).getAllByRole("button")).toHaveLength(1));
    expect(calls.some((c) => c.path.includes("categoria=moda"))).toBe(true);
    await user.click(screen.getByRole("button", { name: /Vestido midi/ }));
    await user.click(await screen.findByTestId("radar-create"));
    await waitFor(() => expect(router.state.location.pathname).toBe("/criar"));
    // a criação abre com o modo sugerido e o nome; a foto continua sendo do cliente (sem seletor de produto antigo)
    const group = await screen.findByRole("radiogroup", { name: "Escolha o modo" });
    expect(within(group).getByRole("radio", { name: /Moda/ })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByLabelText("Nome")).toHaveValue("Vestido midi");
    expect(screen.getByTestId("upload-photo").querySelector("img")).toBeNull();
    expect(screen.getByTestId("next")).toBeDisabled();                      // falta a foto do cliente
    await waitFor(() => expect(router.state.location.state).toBeNull());   // recarregar não reaplica
  });

  it("radar sem fonte licenciada (cliente real): só o motivo", async () => {
    mockApi({ "GET /radar(\\?.*)?": { disponivel: false, demonstracao: false, fontes, motivo: "Depende de uma fonte de dados licenciada." } });
    renderRoute([{ path: "/radar", element: <RadarPage /> }], "/radar");
    expect(await screen.findByTestId("radar-unavailable")).toHaveTextContent("licenciada");
    expect(screen.queryByTestId("radar-list")).toBeNull();
  });
});
