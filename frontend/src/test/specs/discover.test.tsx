import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { HomePage } from "@/features/home/HomePage";
import RadarPage from "@/features/radar/RadarPage";
import { account, mockApi, renderRoute, setLanguage } from "../utils";

const fontes = [
  { id: "fastmoss", nome: "FastMoss REST API", disponivel: false, motivo: "termos de redistribuição não encontrados" },
  { id: "demonstracao", nome: "Demonstração (dados fictícios)", disponivel: true, motivo: "" },
];
const produto = (id: string, nome: string, categoria = "casa", comissao = 12) => ({
  id, nome, categoria, categoria_nome: categoria === "moda" ? "Moda" : "Casa e cozinha", preco: "R$ 49,90", preco_num: 49.9,
  comissao_pct: comissao, avaliacao: 4.5, indice_vendas: 30, tendencia: "subindo", demonstracao: true,
});
const analise = {
  suficiente: true, videos: 36, periodo_dias: 60, mediana_views: 1800, engajamento_mediano_pct: 7.1, por_semana: 4.2,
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
  it("demonstração: análise rotulada, com o porquê de cada sugestão", async () => {
    mockApi({ ...home, "GET /perfil/analise": { disponivel: true, demonstracao: true, aviso: "Demonstração: perfil e números fictícios.", analise } });
    renderRoute([{ path: "/", element: <HomePage /> }], "/");
    const card = await screen.findByTestId("profile-insights");
    await waitFor(() => expect(within(card).getByText("Publique mais à noite (18–21 h)")).toBeInTheDocument());
    expect(within(card).getByText("Demonstração")).toBeInTheDocument();
    expect(within(card).getByText(/É correlação/)).toBeInTheDocument();
    expect(within(card).getByText(/números fictícios/)).toBeInTheDocument();
    expect(screen.getByTestId("radar-link")).toHaveAttribute("href", "/radar");
  });

  it("cliente real: nenhum número, só o motivo", async () => {
    mockApi({ ...home, "GET /perfil/analise": { disponivel: false, demonstracao: false, motivo: "Precisa da conexão oficial com o TikTok." } });
    renderRoute([{ path: "/", element: <HomePage /> }], "/");
    expect(await screen.findByTestId("insights-unavailable")).toHaveTextContent("conexão oficial");
    expect(screen.queryByText("Visualizações (mediana)")).toBeNull();
  });

  it("radar: filtra por categoria e o produto vira um rascunho (sem foto inventada)", async () => {
    const calls = mockApi({
      "GET /radar(\\?.*)?": (_b: unknown, path: string) => ({
        disponivel: true, demonstracao: true, aviso: "Demonstração: produtos e números fictícios.", fontes,
        categorias: { casa: "Casa e cozinha", moda: "Moda" }, ordens: { tendencia: "Em alta", comissao: "Maior comissão" },
        produtos: path.includes("categoria=moda") ? [produto("vestido-midi", "Vestido midi", "moda", 16)] : [produto("garrafa", "Garrafa térmica"), produto("vestido-midi", "Vestido midi", "moda", 16)],
      }),
      "GET /radar/:id": { disponivel: true, demonstracao: true, aviso: "Demonstração.", produto: { ...produto("vestido-midi", "Vestido midi", "moda", 16), modo_sugerido: "moda", por_que: "Tendência subindo (números fictícios).", ideias: ["Mostre em uso"] } },
    });
    const user = userEvent.setup();
    const { router } = renderRoute([{ path: "/radar", element: <RadarPage /> }, { path: "/criar", element: <p>criar</p> }], "/radar");
    expect(await screen.findByTestId("radar-demo")).toHaveTextContent("fictícios");
    expect(within(screen.getByTestId("radar-list")).getAllByRole("button")).toHaveLength(2);
    await user.click(screen.getByRole("radio", { name: "Moda" }));
    await waitFor(() => expect(within(screen.getByTestId("radar-list")).getAllByRole("button")).toHaveLength(1));
    expect(calls.some((c) => c.path.includes("categoria=moda"))).toBe(true);
    await user.click(screen.getByRole("button", { name: /Vestido midi/ }));
    await user.click(await screen.findByTestId("radar-create"));
    await waitFor(() => expect(router.state.location.pathname).toBe("/criar"));
    const rascunho = JSON.parse(localStorage.getItem("cenara.rascunho")!);
    expect(rascunho).toMatchObject({ nome: "Vestido midi", preco: "R$ 49,90", mode: "moda", foto: "" });
  });

  it("radar sem fonte licenciada (cliente real): só o motivo", async () => {
    mockApi({ "GET /radar(\\?.*)?": { disponivel: false, demonstracao: false, fontes, motivo: "Depende de uma fonte de dados licenciada." } });
    renderRoute([{ path: "/radar", element: <RadarPage /> }], "/radar");
    expect(await screen.findByTestId("radar-unavailable")).toHaveTextContent("licenciada");
    expect(screen.queryByTestId("radar-list")).toBeNull();
  });
});
