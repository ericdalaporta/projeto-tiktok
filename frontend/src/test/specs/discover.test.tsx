import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { toast } from "sonner";
import { HomePage } from "@/features/home/HomePage";
import CreatePage from "@/features/create/CreatePage";
import RadarPage from "@/features/radar/RadarPage";
import { account, ad, mockApi, renderRoute, setLanguage } from "../utils";

/** Missão 10, fase E: "Produtos em alta" sem métrica inventada (exemplos rotulados, ilustração própria), a
 *  ilustração vira foto trocável da criação, e importar por link preenche os campos editáveis. */
const fontes = [
  { id: "shopee_afiliados", nome: "Shopee Afiliados — Open API", disponivel: false, motivo: "exige conta de afiliado aprovada" },
  { id: "demonstracao", nome: "Demonstração (dados de exemplo)", disponivel: true, motivo: "" },
];
const produto = (id: string, nome: string, categoria = "casa") => ({
  id, nome, categoria, categoria_nome: categoria === "moda" ? "Moda" : "Casa e cozinha", preco: "R$ 49,90", preco_num: 49.9,
  preco_exemplo: true, descricao: "Descrição de exemplo.", imagem: `/api/c/radar/${id}/imagem.png`, imagem_ilustracao: true,
  fonte: "Demonstração", atualizado: "dados de exemplo", demonstracao: true,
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
const criar = {
  "GET /conta": account(),
  "GET /preferencias": { preferencias: {} },
  "GET /vozes": { vozes: [], frase: "" },
};
const METRICAS = /comiss[aã]o|commission|tend[eê]ncia|subindo|vendid|avalia[cç][aã]o|★/i;
const radarDemo = (path = "") => ({
  disponivel: true, demonstracao: true, aviso: "Demonstração: produtos de exemplo, com ilustração e preço de exemplo.", fontes,
  categorias: { casa: "Casa e cozinha", moda: "Moda" }, ordens: { nome: "Nome (A–Z)", preco: "Menor preço" },
  produtos: path.includes("categoria=moda") ? [produto("vestido-midi", "Vestido midi", "moda")] : [produto("garrafa", "Garrafa térmica"), produto("vestido-midi", "Vestido midi", "moda")],
});

beforeEach(async () => {
  await setLanguage("pt-BR");
});

describe("descobrir", () => {
  it("demonstração: números do mês rotulados e sugestões de exemplo, sem métrica, que abrem a criação com a ilustração", async () => {
    const calls = mockApi({
      ...home,
      "GET /anuncios": { anuncios: [ad({ id: "a1", modo: "pov_review" })], conta: account().conta },
      "GET /perfil/analise": { disponivel: true, demonstracao: true, aviso: "Demonstração: perfil e números fictícios.", seguidores: 12480, analise },
      "GET /radar(\\?.*)?": radarDemo(),
      "POST /radar/:id/foto": { url: "/files/demo-vestido.png", demonstracao: true },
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
    expect(screen.queryByText(/confiança/)).toBeNull();
    expect(screen.queryByText(/Prefira vídeos de/)).toBeNull();
    expect(screen.queryByText(/É correlação/)).toBeNull();
    expect(screen.queryByText("Projetos recentes")).toBeNull();
    // o que criar agora: produtos de exemplo com ilustração e preço de exemplo, sem comissão nem tendência
    const next = await screen.findByTestId("create-next");
    const vestido = within(next).getByTestId("next-product-vestido-midi");
    expect(vestido).toHaveTextContent("Modo sugerido: Moda");
    expect(vestido).toHaveTextContent("R$ 49,90 · preço de exemplo");
    expect(within(vestido).getByRole("img", { name: "Ilustração de exemplo: Vestido midi" })).toHaveAttribute("src", "/api/c/radar/vestido-midi/imagem.png");
    expect(next.textContent).not.toMatch(METRICAS);
    expect(within(next).getAllByTestId(/^next-product-/)).toHaveLength(2);
    expect(within(next).getByText(/Produtos de exemplo/)).toBeInTheDocument();
    expect(screen.getByTestId("radar-link")).toHaveAttribute("href", "/radar");
    await user.click(within(vestido).getByRole("button", { name: "Criar vídeo com Vestido midi" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/criar"));
    expect((router.state.location.state as { start: Record<string, unknown> }).start).toMatchObject({
      mode: "moda", nome: "Vestido midi", foto: "/files/demo-vestido.png", foto_demo: "/files/demo-vestido.png", origem: "demonstracao",
    });
    // só a cópia da ilustração; nenhum pedido de vídeo
    expect(calls.filter((c) => c.method !== "GET").map((c) => `${c.method} ${c.path}`)).toEqual(["POST /radar/vestido-midi/foto"]);
  });

  it("cliente real: nenhum número nem produto inventado, só o motivo e o caminho para importar", async () => {
    mockApi({
      ...home,
      "GET /perfil/analise": { disponivel: false, demonstracao: false, motivo: "Precisa da conexão oficial com o TikTok." },
      "GET /radar(\\?.*)?": { disponivel: false, demonstracao: false, fontes, motivo: "Fonte licenciada." },
    });
    renderRoute([{ path: "/", element: <HomePage /> }], "/");
    expect(await screen.findByTestId("insights-unavailable")).toHaveTextContent("conexão oficial");
    expect(screen.queryByText("Curtidas")).toBeNull();
    expect(await screen.findByTestId("create-next-empty")).toHaveTextContent("Fonte licenciada.");
    expect(screen.getByTestId("radar-link")).toHaveTextContent("Importar um produto pelo link");
    expect(screen.queryByTestId("create-next")).toBeNull();
    expect(screen.queryByText("Demonstração")).toBeNull();
  });

  it("produtos em alta: filtra, cartões rotulados sem métrica e a ilustração vira foto trocável da criação", async () => {
    const calls = mockApi({
      ...criar,
      "GET /radar(\\?.*)?": (_b: unknown, path: string) => radarDemo(path),
      "POST /radar/:id/foto": { url: "/files/demo-vestido.png", demonstracao: true },
    });
    const user = userEvent.setup();
    const { router } = renderRoute([{ path: "/radar", element: <RadarPage /> }, { path: "/criar", element: <CreatePage /> }], "/radar");
    expect(await screen.findByRole("heading", { name: "Produtos em alta" })).toBeInTheDocument();
    expect(screen.getByTestId("radar-demo")).toHaveTextContent("produtos de exemplo");
    const list = screen.getByTestId("radar-list");
    expect(within(list).getAllByTestId("radar-card")).toHaveLength(2);
    expect(list.textContent).not.toMatch(METRICAS);
    const garrafa = within(list).getAllByTestId("radar-card")[0]!;
    expect(within(garrafa).getByRole("img", { name: "Ilustração de exemplo: Garrafa térmica" })).toBeInTheDocument();
    expect(garrafa).toHaveTextContent("Ilustração");
    expect(garrafa).toHaveTextContent("preço de exemplo");
    expect(within(garrafa).getByTestId("radar-source")).toHaveTextContent("Fonte: Demonstração · dados de exemplo");
    await user.click(screen.getByRole("radio", { name: "Moda" }));
    await waitFor(() => expect(within(screen.getByTestId("radar-list")).getAllByTestId("radar-card")).toHaveLength(1));
    expect(calls.some((c) => c.path.includes("categoria=moda"))).toBe(true);
    await user.selectOptions(screen.getByTestId("radar-sort"), "preco");
    await waitFor(() => expect(calls.some((c) => c.path.includes("ordem=preco"))).toBe(true));
    await user.click(screen.getByRole("button", { name: "Criar vídeo com Vestido midi" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/criar"));
    const group = await screen.findByRole("radiogroup", { name: "Escolha o modo" });
    expect(within(group).getByRole("radio", { name: /Moda/ })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByLabelText("Nome")).toHaveValue("Vestido midi");
    expect(screen.getByTestId("upload-photo").querySelector("img")).toHaveAttribute("src", "/files/demo-vestido.png");
    expect(screen.getByTestId("demo-photo-notice")).toHaveTextContent("troque pela foto real do seu produto");
    expect(screen.queryByTestId("import-origin")).toBeNull();
    await waitFor(() => expect(router.state.location.state).toBeNull());   // recarregar não reaplica
  });

  it("se a ilustração não puder ser copiada, a criação abre sem foto e sem aviso de demonstração", async () => {
    mockApi({
      ...criar,
      "GET /radar(\\?.*)?": radarDemo(),
      "POST /radar/:id/foto": { __status: 500, message: "falhou" },
    });
    const user = userEvent.setup();
    const { router } = renderRoute([{ path: "/radar", element: <RadarPage /> }, { path: "/criar", element: <CreatePage /> }], "/radar");
    await user.click(await screen.findByRole("button", { name: "Criar vídeo com Garrafa térmica" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/criar"));
    expect(await screen.findByLabelText("Nome")).toHaveValue("Garrafa térmica");
    expect(screen.getByTestId("upload-photo").querySelector("img")).toBeNull();
    expect(screen.queryByTestId("demo-photo-notice")).toBeNull();
  });

  it("importar pelo link: um pedido só, campos preenchidos e editáveis, e de onde veio", async () => {
    let release: () => void = () => {};
    const calls = mockApi({
      ...criar,
      "GET /radar(\\?.*)?": { disponivel: false, demonstracao: false, fontes, motivo: "Depende de uma fonte de dados licenciada." },
      "POST /importar": () =>
        new Promise((ok) => {
          release = () =>
            ok({
              nome: "Garrafa térmica azul", preco: "R$ 1.299,90", caracteristicas: "Marca: X\nAço inox.", foto: "/files/importada.png",
              origem: { url: "https://loja.com.br/garrafa", site: "loja.com.br" }, avisos: ["A página não tem foto do produto."], demonstracao: false,
            });
        }),
    });
    const user = userEvent.setup();
    const aviso = vi.spyOn(toast, "warning");
    const { router } = renderRoute([{ path: "/radar", element: <RadarPage /> }, { path: "/criar", element: <CreatePage /> }], "/radar");
    // cliente real: a lista de exemplo não aparece, mas importar funciona
    expect(await screen.findByTestId("radar-unavailable")).toHaveTextContent("licenciada");
    expect(screen.queryByTestId("radar-list")).toBeNull();
    await user.click(screen.getByTestId("import-submit"));
    expect(screen.getByTestId("import-error")).toHaveTextContent("Cole o link");
    expect(calls.some((c) => c.method === "POST")).toBe(false);
    await user.type(screen.getByRole("textbox", { name: "Link da página do produto" }), "https://loja.com.br/garrafa");
    await user.click(screen.getByTestId("import-submit"));
    expect(screen.getByTestId("import-submit")).toBeDisabled();             // clique duplo não manda de novo
    await user.click(screen.getByTestId("import-submit"));
    release();
    await waitFor(() => expect(router.state.location.pathname).toBe("/criar"));
    expect(calls.filter((c) => c.method === "POST")).toEqual([{ method: "POST", path: "/importar", body: { url: "https://loja.com.br/garrafa" } }]);
    expect(await screen.findByLabelText("Nome")).toHaveValue("Garrafa térmica azul");
    expect(screen.getByTestId("upload-photo").querySelector("img")).toHaveAttribute("src", "/files/importada.png");
    expect(screen.getByTestId("import-origin")).toHaveTextContent("Importado de loja.com.br");
    expect(screen.queryByTestId("demo-photo-notice")).toBeNull();
    expect(aviso).toHaveBeenCalledWith("A página não tem foto do produto.");   // o que não veio, o cliente vê
  });

  it("importar: o motivo do servidor aparece (TikTok, endereço privado) e a página continua", async () => {
    mockApi({
      "GET /radar(\\?.*)?": radarDemo(),
      "POST /importar": { __status: 422, message: "Links do TikTok não podem ser importados: envie a foto ou o print do produto." },
    });
    const user = userEvent.setup();
    const { router } = renderRoute([{ path: "/radar", element: <RadarPage /> }], "/radar");
    await user.type(await screen.findByTestId("import-url"), "https://www.tiktok.com/@loja/video/1");
    await user.click(screen.getByTestId("import-submit"));
    const erro = await screen.findByRole("alert");
    expect(erro).toHaveTextContent("Links do TikTok não podem ser importados");
    expect(screen.getByTestId("import-url")).toHaveAttribute("aria-invalid", "true");
    expect(router.state.location.pathname).toBe("/radar");
    await user.type(screen.getByTestId("import-url"), "x");
    expect(screen.queryByTestId("import-error")).toBeNull();                // editar limpa o erro
  });
});
