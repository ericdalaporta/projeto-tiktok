import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import LibraryPage from "@/features/library/LibraryPage";
import { filterAds, filterDrafts, readQuery } from "@/features/library/filters";
import type { AdListItem, SavedDraft } from "@/types/api";
import { account, ad, mockApi, renderRoute, setLanguage } from "../utils";

beforeEach(async () => {
  await setLanguage("pt-BR");
});

const lista = () => ({
  anuncios: [
    { ...ad({ id: "a1", nome: "Garrafa", criado: 1_765_000_300 }) },
    { ...ad({ id: "a2", nome: "Fone", estado: "falhou", capa: null, video: null, criado: 1_765_000_200, modo: "cinematico" }) },
    { ...ad({ id: "a3", nome: "Lâmpada", estado: "produzindo", capa: null, video: null, criado: 1_765_000_100 }) },
  ],
  conta: account().conta,
});
const rascunho = (over: Partial<SavedDraft> = {}): SavedDraft => ({
  id: "r1", etapa: 1, modo: "moda", foto: "", nome: "Vestido midi", titulo: "", criado: 1, atualizado: 1_765_800_000, ...over,
});

function library(at = "/meus-videos") {
  return renderRoute([{ path: "/meus-videos", element: <LibraryPage /> }, { path: "/criar", element: <p>criar</p> }], at);
}

describe("Meus vídeos: duas abas que nunca se misturam", () => {
  it("1 vídeo e 1 rascunho: exatamente um em cada aba, com contagem, e nunca empilhados", async () => {
    mockApi({
      "GET /anuncios": { anuncios: [ad({ id: "a1", nome: "Garrafa" })], conta: account().conta },
      "GET /rascunhos": { rascunhos: [rascunho()] },
    });
    const user = userEvent.setup();
    const { router } = library();
    const grid = await screen.findByTestId("library-grid");
    expect(within(grid).getAllByTestId("ad-thumb")).toHaveLength(1);
    expect(screen.getAllByRole("tab")).toHaveLength(2);
    await waitFor(() => expect(screen.getByTestId("tab-count-rascunhos")).toHaveTextContent("1"));
    expect(screen.getByTestId("tab-count-videos")).toHaveTextContent("1");
    expect(screen.queryAllByTestId("draft-card")).toHaveLength(0);          // rascunho não aparece junto dos vídeos
    await user.click(screen.getByTestId("tab-rascunhos"));
    const drafts = await screen.findByTestId("drafts-grid");
    expect(within(drafts).getAllByTestId("draft-card")).toHaveLength(1);
    expect(screen.queryAllByTestId("ad-thumb")).toHaveLength(0);
    expect(router.state.location.search).toBe("?aba=rascunhos");          // a aba fica na URL
  });

  it("busca sem acento, filtro de situação e de modo, e ordem por nome, guardados na URL", async () => {
    mockApi({ "GET /anuncios": lista(), "GET /rascunhos": { rascunhos: [] } });
    const user = userEvent.setup();
    const { router } = library();
    const grid = await screen.findByTestId("library-grid");
    expect(within(grid).getAllByTestId("ad-thumb").map((x) => x.textContent)).toEqual([
      expect.stringContaining("Garrafa"), expect.stringContaining("Fone"), expect.stringContaining("Lâmpada"),
    ]);
    await user.click(screen.getByTestId("library-filter"));
    await user.click(await screen.findByRole("option", { name: "Com problema" }));
    expect(within(screen.getByTestId("library-grid")).getAllByTestId("ad-thumb")).toHaveLength(1);
    expect(router.state.location.search).toContain("estado=falhou");
    await user.click(screen.getByTestId("library-filter"));
    await user.click(await screen.findByRole("option", { name: "Todos" }));
    await user.click(screen.getByTestId("library-mode"));
    await user.click(await screen.findByRole("option", { name: "Cinemático" }));
    expect(within(screen.getByTestId("library-grid")).getAllByTestId("ad-thumb")).toHaveLength(1);
    await user.click(screen.getByTestId("library-mode"));
    await user.click(await screen.findByRole("option", { name: "Todos os modos" }));
    await user.click(screen.getByTestId("library-sort"));
    await user.click(await screen.findByRole("option", { name: "Nome (A–Z)" }));
    expect(within(screen.getByTestId("library-grid")).getAllByTestId("ad-thumb").map((x) => x.getAttribute("data-state"))).toEqual([
      "falhou", "pronto", "produzindo",
    ]);
    await user.type(screen.getByTestId("library-search"), "lampada");
    const only = within(screen.getByTestId("library-grid")).getAllByTestId("ad-thumb");
    expect(only).toHaveLength(1);
    expect(only[0]).toHaveAttribute("data-state", "produzindo");
    expect(router.state.location.search).toContain("q=lampada");
    expect(router.state.location.search).toContain("ordem=nome");
  });

  it("abrir com a URL restaura aba, busca, etapa e ordem dos rascunhos", async () => {
    mockApi({
      "GET /anuncios": lista(),
      "GET /rascunhos": {
        rascunhos: [
          rascunho({ id: "r1", titulo: "Vestido verão", etapa: 1 }),
          rascunho({ id: "r2", nome: "Vestido longo", etapa: 1, atualizado: 1_765_900_000 }),
          rascunho({ id: "r3", nome: "Vestido curto", etapa: 0 }),
          rascunho({ id: "r4", nome: "Garrafa", etapa: 1, modo: "pov_review" }),
        ],
      },
    });
    library("/meus-videos?aba=rascunhos&q=vestido&etapa=custom&ordem=antigos");
    const grid = await screen.findByTestId("drafts-grid");
    const cards = within(grid).getAllByTestId("draft-card");
    expect(cards.map((c) => c.getAttribute("data-id"))).toEqual(["r1", "r2"]);
    expect(cards[0]).toHaveTextContent("Vestido verão");                  // o nome dado em Renomear vale
    expect(screen.getByTestId("library-search")).toHaveValue("vestido");
    expect(screen.getByRole("tab", { name: /Rascunhos/ })).toHaveAttribute("aria-selected", "true");
  });
});

describe("ações de vídeo e de rascunho não produzem nada", () => {
  it("vídeo: menu só com o que se aplica; renomear; duplicar vira rascunho guardado e abre a criação", async () => {
    const calls = mockApi({
      "GET /anuncios": lista(),
      "GET /rascunhos": { rascunhos: [] },
      "PATCH /anuncios/a1": (b: unknown) => ad({ id: "a1", nome: (b as { nome: string }).nome }),
      "POST /anuncios/a1/duplicar": {
        rascunho: { foto: "/files/f.png", embalagem: "", referencia: "", formato: "pov_review", narracao: true, voz: "julia",
          legendas: true, estilo_legenda: "karaoke", idioma: "pt-BR", nome: "Garrafa", preco: "", info: "" },
      },
      "POST /rascunhos": (b: unknown) => ({ ...rascunho({ id: "novo" }), dados: (b as { dados: unknown }).dados }),
    });
    const user = userEvent.setup();
    const { router } = library();
    const cards = await screen.findAllByTestId("ad-thumb");
    // vídeo que falhou: sem Assistir, Baixar nem Publicar
    await user.click(within(cards[1]!).getByTestId("ad-menu"));
    let menu = await screen.findByRole("menu");
    expect(within(menu).queryByText("Assistir")).toBeNull();
    expect(within(menu).queryByText("Baixar MP4")).toBeNull();
    expect(within(menu).queryByText(/Planejar publicação/)).toBeNull();
    expect(within(menu).getByText("Tentar de novo")).toBeInTheDocument();
    await user.keyboard("{Escape}");
    await user.click(within(cards[0]!).getByTestId("ad-menu"));
    menu = await screen.findByRole("menu");
    for (const n of ["Assistir", "Baixar MP4", "Duplicar", "Renomear", "Excluir"]) expect(within(menu).getByText(n)).toBeInTheDocument();
    await user.click(within(menu).getByText("Renomear"));
    const input = await screen.findByTestId("rename-input");
    await user.clear(input);
    await user.type(input, "Garrafa térmica");
    await user.click(screen.getByTestId("rename-save"));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH" && (c.body as { nome?: string }).nome === "Garrafa térmica")).toBe(true));
    await user.click(within(cards[0]!).getByTestId("ad-menu"));
    await user.click(await screen.findByTestId("menu-duplicate"));
    await waitFor(() => expect(router.state.location.pathname).toBe("/criar"));
    expect(router.state.location.search).toBe("?rascunho=novo");
    const saved = calls.find((c) => c.method === "POST" && c.path === "/rascunhos")!.body as { dados: Record<string, unknown>; etapa: number };
    expect(saved).toMatchObject({ etapa: 0, dados: { mode: "pov_review", estilo_legenda: "karaoke", foto: "/files/f.png" } });
    expect(calls.some((c) => c.method === "POST" && c.path === "/anuncios")).toBe(false);   // nada foi produzido
  });

  it("rascunho: continuar, renomear, duplicar e excluir com confirmação", async () => {
    let lista2 = [rascunho(), rascunho({ id: "r2", etapa: 0, modo: "", nome: "" })];
    const calls = mockApi({
      "GET /anuncios": { anuncios: [], conta: account().conta },
      "GET /rascunhos": () => ({ rascunhos: lista2 }),
      "PATCH /rascunhos/r1": (b: unknown) => {
        lista2 = lista2.map((r) => (r.id === "r1" ? { ...r, titulo: (b as { titulo: string }).titulo } : r));
        return lista2[0];
      },
      "POST /rascunhos/r1/duplicar": () => {
        const c = rascunho({ id: "r3", titulo: "Vestido midi (cópia)" });
        lista2 = [...lista2, c];
        return c;
      },
      "DELETE /rascunhos/r2": () => {
        lista2 = lista2.filter((r) => r.id !== "r2");
        return { ok: true };
      },
    });
    const user = userEvent.setup();
    library("/meus-videos?aba=rascunhos");
    const cards = await screen.findAllByTestId("draft-card");
    const r1 = cards[0]!;
    expect(r1).toHaveTextContent("Vestido midi");
    expect(r1).toHaveTextContent("Moda");
    expect(within(r1).getByTestId("draft-progress")).toHaveTextContent("Personalização");
    expect(within(r1).getByTestId("draft-progress")).toHaveTextContent("Etapa 2 de 3");
    expect(within(r1).getByRole("link", { name: "Continuar a edição de Vestido midi" })).toHaveAttribute("href", "/criar?rascunho=r1");
    expect(cards[1]).toHaveTextContent("Criação sem nome");

    await user.click(within(r1).getByTestId("draft-menu"));
    await user.click(await screen.findByTestId("draft-rename"));
    const input = await screen.findByTestId("draft-rename-input");
    await user.clear(input);
    await user.type(input, "Vestido para o Natal");
    await user.click(screen.getByTestId("draft-rename-save"));
    await waitFor(() => expect(screen.getAllByTestId("draft-card")[0]).toHaveTextContent("Vestido para o Natal"));

    await user.click(within(screen.getAllByTestId("draft-card")[0]!).getByTestId("draft-menu"));
    await user.click(await screen.findByTestId("draft-duplicate"));
    await waitFor(() => expect(screen.getAllByTestId("draft-card")).toHaveLength(3));

    const r2 = screen.getAllByTestId("draft-card").find((c) => c.getAttribute("data-id") === "r2")!;
    await user.click(within(r2).getByTestId("draft-menu"));
    await user.click(await screen.findByTestId("draft-delete"));
    await user.click(await screen.findByTestId("draft-delete-confirm"));
    await waitFor(() => expect(screen.getAllByTestId("draft-card")).toHaveLength(2));
    expect(calls.filter((c) => c.method !== "GET").map((c) => `${c.method} ${c.path}`)).toEqual([
      "PATCH /rascunhos/r1", "POST /rascunhos/r1/duplicar", "DELETE /rascunhos/r2",
    ]);
  });
});

describe("filtros (funções puras)", () => {
  const ads = lista().anuncios as AdListItem[];
  it("lê a URL com valores desconhecidos virando o padrão", () => {
    expect(readQuery(new URLSearchParams("aba=xpto&estado=nada&ordem=?&p=-3"))).toMatchObject({ tab: "videos", estado: "all", ordem: "recentes", page: 1 });
  });
  it("ordena por mais recentes, mais antigos e nome", () => {
    expect(filterAds(ads, { q: "", modo: "", estado: "all", ordem: "recentes" }).map((a) => a.id)).toEqual(["a1", "a2", "a3"]);
    expect(filterAds(ads, { q: "", modo: "", estado: "all", ordem: "antigos" }).map((a) => a.id)).toEqual(["a3", "a2", "a1"]);
    expect(filterAds(ads, { q: "FONE", modo: "", estado: "all", ordem: "nome" }).map((a) => a.id)).toEqual(["a2"]);
  });
  it("rascunho sem nome nem título entra na busca vazia e sai da busca por texto", () => {
    const l = [rascunho({ id: "x", nome: "", titulo: "" }), rascunho({ id: "y" })];
    expect(filterDrafts(l, { q: "", modo: "", etapa: "all", ordem: "recentes" })).toHaveLength(2);
    expect(filterDrafts(l, { q: "midi", modo: "", etapa: "all", ordem: "recentes" }).map((r) => r.id)).toEqual(["y"]);
  });
});
