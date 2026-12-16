import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import PublishingPage from "@/features/publishing/PublishingPage";
import { HomePage } from "@/features/home/HomePage";
import LibraryPage from "@/features/library/LibraryPage";
import { dayKey, groupByDay, localParts, parseTags, planText, suggestedTime, toUtcIso } from "@/lib/plans";
import type { PlanState, PublicationPlan } from "@/types/api";
import { account, ad, mockApi, renderRoute, setLanguage } from "../utils";

beforeEach(async () => {
  await setLanguage("pt-BR");
});

const tiktok = { real: false, contas: [], declaracao: "", declaracao_marca: "", aviso: "", privacidades: {}, posts_por_dia: 15, loja: { disponivel: false, simulada: true, motivo: "" } };
const at = (d: Date, h: number, m = 0) => new Date(d.getFullYear(), d.getMonth(), d.getDate(), h, m).toISOString();
const inDays = (n: number) => {
  const d = new Date();
  d.setDate(d.getDate() + n);
  return d;
};
function plan(over: Partial<PublicationPlan> = {}): PublicationPlan {
  const estado: PlanState = over.estado ?? "planejado";
  return {
    id: "pl1", video: "v1", estado, estado_nome: "", quando: at(inDays(2), 18), fuso: "America/Sao_Paulo",
    legenda: "Garrafa azul.", hashtags: ["#garrafa", "#casa", "#achadinhos"], texto_editado: false,
    editavel: estado === "planejado" || estado === "pronto" || estado === "falhou",
    proximos: ({ planejado: ["aguardando_tiktok", "cancelado", "falhou", "informado"], pronto: ["aguardando_tiktok", "cancelado", "falhou", "informado"],
      aguardando_tiktok: ["cancelado", "falhou", "informado", "planejado"], informado: ["planejado"], falhou: ["cancelado", "planejado"], cancelado: [], confirmado: [] } as Record<PlanState, PlanState[]>)[estado],
    motivo: "", criado: 1, atualizado: 1,
    video_info: { existe: true, pronto: true, nome: "Garrafa Azul", capa: "/files/c.jpg", foto: "/files/f.png", video: "/files/v.mp4", arquivo: "garrafa-azul.mp4", duracao_s: 10, pessoa_real: false },
    ...over,
  };
}
async function dayCell(k: string): Promise<HTMLElement> {
  return waitFor(() => {
    const el = document.querySelector(`[data-day="${k}"]`);
    if (!el) throw new Error("dia não renderizado " + k);
    return el as HTMLElement;
  });
}
function publishing(at = "/publicacoes") {
  return renderRoute([{ path: "/publicacoes", element: <PublishingPage /> }, { path: "/anuncio/:id", element: <p>vídeo</p> }], at);
}
const base = (planos: PublicationPlan[]) => ({
  "GET /planos-publicacao": () => ({ planos, real: false }),
  "GET /tiktok": tiktok,
  "GET /publicacoes": { publicacoes: [], contas: [], real: false },
  "GET /anuncios": { anuncios: [ad({ id: "v1", nome: "Garrafa Azul" }), ad({ id: "v2", nome: "Copo térmico" }), ad({ id: "v3", nome: "Fone", estado: "falhou", video: null })], conta: account().conta },
  "GET /anuncios/v1": ad({ id: "v1", nome: "Garrafa Azul", sugestao: { legenda: "Sugestão original.", hashtags: ["#garrafa", "#casa", "#cozinha"] } }),
  "GET /anuncios/v2": ad({ id: "v2", nome: "Copo térmico", legenda: "Copo que não vaza.", hashtags: ["#copo", "#casa", "#viagem"] }),
});

describe("planejamento: funções de data no fuso do navegador", () => {
  it("dia + hora local ↔ ISO UTC sem perder o dia, inclusive perto da meia-noite", () => {
    const iso = toUtcIso("2026-12-24", "23:30");
    expect(localParts(iso)).toEqual({ date: "2026-12-24", time: "23:30" });
    expect(toUtcIso("2026-02-30", "10:00")).toBe("");
    expect(toUtcIso("2026-12-24", "25:00")).toBe("");
    const tarde = { ...plan({ id: "a" }), quando: new Date(2026, 11, 24, 23, 30).toISOString() };
    const cedo = { ...plan({ id: "b" }), quando: new Date(2026, 11, 24, 0, 5).toISOString() };
    const cancelado = { ...plan({ id: "c", estado: "cancelado" }), quando: new Date(2026, 11, 24, 12).toISOString() };
    const g = groupByDay([tarde, cancelado, cedo]);
    expect(g.get("2026-12-24")!.map((p) => p.id)).toEqual(["b", "a"]);        // ordem de horário; cancelado fora
    expect(g.size).toBe(1);
  });
  it("hashtags normalizadas e texto do post", () => {
    expect(parseTags("garrafa, #Casa  #casa verão 123 #ok!")).toEqual(["#garrafa", "#Casa", "#verão", "#ok"]);
    expect(planText(" Oi. ", ["#a"])).toBe("Oi.\n\n#a");
  });
  it("horário sugerido: 18h em outro dia; hoje, a próxima hora cheia", () => {
    const now = new Date(2026, 5, 10, 14, 10);
    expect(suggestedTime("2026-06-11", now)).toBe("18:00");
    expect(suggestedTime(dayKey(now), now)).toBe("15:00");
  });
});

describe("Publicações: calendário de planejamento", () => {
  it("caminho B: tocar no dia, planejar neste dia, escolher um vídeo pronto e salvar sem conta do TikTok", async () => {
    const calls = mockApi({
      ...base([]),
      "POST /planos-publicacao": (b: unknown) => plan({ id: "novo", ...(b as object) } as Partial<PublicationPlan>),
    });
    const user = userEvent.setup();
    const { router } = publishing();
    const target = dayKey(inDays(3));                                        // a grade mostra 6 semanas: o dia está nela
    await user.click(await dayCell(target));
    expect(router.state.location.search).toContain(`dia=${target}`);
    expect(screen.getByTestId("day-panel")).toHaveTextContent("Nada planejado neste dia.");
    await user.click(screen.getByTestId("plan-on-day"));
    const editor = await screen.findByTestId("plan-editor");
    expect(within(editor).getByTestId("plan-date")).toHaveValue(target);
    expect(within(editor).getByTestId("plan-time")).toHaveValue("18:00");
    // só vídeos prontos aparecem para escolher
    await user.click(within(editor).getByTestId("plan-video"));
    expect(await screen.findByRole("option", { name: "Copo térmico" })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Fone" })).toBeNull();
    await user.click(screen.getByRole("option", { name: "Copo térmico" }));
    await waitFor(() => expect(within(editor).getByTestId("plan-text")).toHaveValue("Copo que não vaza."));
    await user.click(within(editor).getByTestId("plan-save"));
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.path === "/planos-publicacao")).toBe(true));
    const body = calls.find((c) => c.method === "POST" && c.path === "/planos-publicacao")!.body as Record<string, unknown>;
    expect(body).toMatchObject({ video: "v2", legenda: "Copo que não vaza.", hashtags: ["#copo", "#casa", "#viagem"] });
    expect(localParts(body.quando as string)).toEqual({ date: target, time: "18:00" });
    expect(calls.some((c) => c.path.includes("/tiktok/contas") || c.path.endsWith("/publicacoes") && c.method === "POST")).toBe(false);
  });

  it("vários no mesmo dia, abrir um, informar o que aconteceu e cancelar com confirmação; nunca 'confirmado pelo TikTok'", async () => {
    const day = inDays(2);
    let planos = [plan({ id: "a", quando: at(day, 9) }), plan({ id: "b", video: "v2", quando: at(day, 20), video_info: { ...plan().video_info, nome: "Copo térmico" } })];
    const calls = mockApi({
      ...base(planos),
      "GET /planos-publicacao": () => ({ planos, real: false }),
      "POST /planos-publicacao/a/estado": (b: unknown) => {
        const estado = (b as { estado: PlanState }).estado;
        planos = planos.map(({ proximos: _x, editavel: _e, ...p }) => (p.id === "a" ? plan({ ...p, estado }) : plan(p)));
        return planos[0];
      },
      "POST /planos-publicacao/b/cancelar": () => {
        planos = planos.map(({ proximos: _x, editavel: _e, ...p }) => (p.id === "b" ? plan({ ...p, estado: "cancelado" }) : plan(p)));
        return planos[1];
      },
    });
    const user = userEvent.setup();
    publishing(`/publicacoes?dia=${dayKey(day)}&mes=${dayKey(day).slice(0, 7)}`);
    const cell = await dayCell(dayKey(day));
    expect(cell).toHaveAttribute("data-count", "2");
    expect(within(cell).getAllByTestId("calendar-entry")).toHaveLength(2);
    const panel = screen.getByTestId("day-panel");
    expect(within(panel).getAllByTestId("plan-row")).toHaveLength(2);
    await user.click(within(panel).getAllByTestId("plan-row")[0]!);
    const detail = await screen.findByTestId("plan-detail");
    expect(within(detail).getByTestId("plan-detail-text")).toHaveTextContent("Garrafa azul.");
    expect(within(detail).queryByText(/confirmado pelo TikTok/)).toBeNull();
    expect(within(detail).getByText(/estes estados são o que você informa/)).toBeInTheDocument();
    await user.click(within(detail).getByTestId("plan-share"));
    expect(within(detail).getByTestId("share-panel")).toBeInTheDocument();          // compartilhar com o texto do plano
    await user.click(within(detail).getByTestId("plan-to-aguardando_tiktok"));
    await waitFor(() => expect(calls.find((c) => c.path === "/planos-publicacao/a/estado")?.body).toEqual({ estado: "aguardando_tiktok" }));
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByTestId("plan-detail")).toBeNull());
    await user.click(within(screen.getByTestId("day-panel")).getAllByTestId("plan-row")[1]!);
    const d2 = await screen.findByTestId("plan-detail");
    await user.click(within(d2).getByTestId("plan-cancel"));
    expect(calls.some((c) => c.path === "/planos-publicacao/b/cancelar")).toBe(false);   // pede confirmação antes
    await user.click(within(d2).getByTestId("plan-cancel-confirm"));
    await waitFor(() => expect(calls.some((c) => c.path === "/planos-publicacao/b/cancelar")).toBe(true));
    expect(calls.some((c) => c.method === "POST" && /estado/.test(c.path) && (c.body as { estado?: string }).estado === "confirmado")).toBe(false);
  });

  it("editar pelo detalhe: reagendar, restaurar a sugestão sem custo e não fechar com alterações sem perguntar", async () => {
    const p = plan({ legenda: "Texto meu.", texto_editado: true });
    const calls = mockApi({ ...base([p]), "PATCH /planos-publicacao/pl1": (b: unknown) => ({ ...p, ...(b as object) }) });
    const user = userEvent.setup();
    publishing(`/publicacoes?plano=pl1&dia=${dayKey(new Date(p.quando))}`);
    const detail = await screen.findByTestId("plan-detail");
    await user.click(within(detail).getByTestId("plan-edit"));
    const editor = await screen.findByTestId("plan-editor");
    expect(within(editor).getByTestId("plan-text")).toHaveValue("Texto meu.");
    await user.click(within(editor).getByTestId("plan-restore"));
    expect(within(editor).getByTestId("plan-text")).toHaveValue("Sugestão original.");
    expect(within(editor).getByTestId("plan-tags")).toHaveValue("#garrafa #casa #cozinha");
    expect(calls.filter((c) => c.method !== "GET")).toHaveLength(0);                    // restaurar é local, sem servidor
    await user.click(within(editor).getByRole("button", { name: "Cancelar" }));
    expect(within(editor).getByTestId("plan-discard-ask")).toBeInTheDocument();         // alterações não somem sem perguntar
    await user.click(within(editor).getByRole("button", { name: "Continuar editando" }));
    const novo = dayKey(inDays(5));
    await user.clear(within(editor).getByTestId("plan-date"));
    await user.type(within(editor).getByTestId("plan-date"), novo);
    await user.click(within(editor).getByTestId("plan-save"));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
    const body = calls.find((c) => c.method === "PATCH")!.body as Record<string, unknown>;
    expect(body).toMatchObject({ legenda: "Sugestão original.", hashtags: ["#garrafa", "#casa", "#cozinha"] });
    expect(localParts(body.quando as string).date).toBe(novo);
  });

  it("validação local: horário no passado e mais de 6 hashtags não vão ao servidor", async () => {
    const calls = mockApi({ ...base([]) });
    const user = userEvent.setup();
    publishing();
    await user.click(await screen.findByTestId("plan-new"));
    const editor = await screen.findByTestId("plan-editor");
    await user.click(within(editor).getByTestId("plan-video"));
    await user.click(await screen.findByRole("option", { name: "Garrafa Azul" }));
    await user.clear(within(editor).getByTestId("plan-tags"));
    await user.type(within(editor).getByTestId("plan-tags"), "#a1 #b2 #c3 #d4 #e5 #f6 #g7");
    await user.click(within(editor).getByTestId("plan-save"));
    expect(within(editor).getByTestId("plan-error")).toHaveTextContent("no máximo 6 hashtags");
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });
});

describe("excluir um vídeo com publicações planejadas", () => {
  it("o aviso diz quantas serão canceladas antes de confirmar", async () => {
    const calls = mockApi({
      "GET /anuncios": { anuncios: [ad({ id: "v1", nome: "Garrafa" })], conta: account().conta },
      "GET /rascunhos": { rascunhos: [] },
      "GET /planos-publicacao": { planos: [plan({ id: "a" }), plan({ id: "b", quando: at(inDays(4), 9) }), plan({ id: "c", estado: "cancelado" })], real: false },
      "DELETE /anuncios/v1": { ok: true, planos_cancelados: 2 },
    });
    const user = userEvent.setup();
    renderRoute([{ path: "/meus-videos", element: <LibraryPage /> }], "/meus-videos");
    await user.click(within(await screen.findByTestId("ad-thumb")).getByTestId("ad-menu"));
    await user.click(await screen.findByTestId("menu-delete"));
    expect(await screen.findByTestId("delete-plans")).toHaveTextContent("2 publicações planejadas deste vídeo serão canceladas");
    await user.click(screen.getByTestId("delete-confirm"));
    await waitFor(() => expect(calls.some((c) => c.method === "DELETE" && c.path === "/anuncios/v1")).toBe(true));
  });
});

describe("visão geral: Publicações são os planos", () => {
  it("mostra só os planos ativos (nunca a simulação de publicação automática) e abre o plano em Publicações", async () => {
    mockApi({
      "GET /conta": account(),
      "GET /anuncios": { anuncios: [], conta: account().conta },
      "GET /perfil/analise": { disponivel: false, demonstracao: false, motivo: "Precisa da conexão oficial com o TikTok." },
      "GET /radar(\\?.*)?": { disponivel: false, demonstracao: false, fontes: {}, motivo: "Fonte licenciada." },
      "GET /publicacoes": { publicacoes: [{ id: "sim1", estado: "agendada", legenda: "Post simulado", agendado: new Date().toISOString() }], contas: [], real: false },
      "GET /planos-publicacao": { planos: [plan({ id: "a" }), plan({ id: "c", estado: "cancelado", video_info: { ...plan().video_info, nome: "Cancelado" } })], real: false },
    });
    const user = userEvent.setup();
    const { router } = renderRoute([{ path: "/", element: <HomePage /> }, { path: "/publicacoes", element: <p>publicações</p> }], "/");
    const lista = await screen.findByTestId("home-plans");
    expect(within(lista).getAllByTestId("plan-row")).toHaveLength(1);
    expect(lista).toHaveTextContent("Garrafa Azul");
    expect(lista).toHaveTextContent("Planejado");
    expect(screen.queryByText("Post simulado")).toBeNull();
    expect(screen.queryByText("Cancelado")).toBeNull();
    await user.click(within(lista).getByTestId("plan-row"));
    await waitFor(() => expect(router.state.location.pathname + router.state.location.search).toBe("/publicacoes?plano=a"));
  });

  it("sem plano ativo, convida a planejar", async () => {
    mockApi({
      "GET /conta": account(),
      "GET /anuncios": { anuncios: [], conta: account().conta },
      "GET /perfil/analise": { disponivel: false, demonstracao: false, motivo: "x" },
      "GET /radar(\\?.*)?": { disponivel: false, demonstracao: false, fontes: {}, motivo: "x" },
      "GET /planos-publicacao": { planos: [], real: false },
    });
    renderRoute([{ path: "/", element: <HomePage /> }], "/");
    expect(await screen.findByTestId("home-plans-empty")).toHaveTextContent("Nada planejado");
  });
});
