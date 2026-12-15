import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import CreatePage from "@/features/create/CreatePage";
import { account, ad, mockApi, renderRoute, setLanguage, voices } from "../utils";

/** XMLHttpRequest falso para o envio com progresso. */
class FakeXHR {
  static next = "/files/produto.png";
  status = 200;
  responseText = "";
  upload: { onprogress: ((e: { lengthComputable: boolean; loaded: number; total: number }) => void) | null } = { onprogress: null };
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  withCredentials = false;
  open() {}
  send() {
    setTimeout(() => {
      this.upload.onprogress?.({ lengthComputable: true, loaded: 5, total: 10 });
      this.responseText = JSON.stringify({ url: FakeXHR.next });
      this.onload?.();
    }, 0);
  }
}

const summary = (body: Record<string, unknown>) => ({
  duracao_s: 15,
  min_generativo_s: 10,
  qualidade: "720p",
  plano: "Essencial",
  voz: body.narracao ? "Júlia" : "",
  videos_restantes: 58,
  pode_criar: true,
  motivo: "",
  avisos: ["A pronúncia da voz em English (US) ainda não foi validada por nós; a prévia é em português."],
  demonstracao: true,
  formato: "UGC Review",
  modo: body.formato,
  idioma: body.idioma,
  estilo_legenda: body.estilo_legenda,
  narracao: body.narracao,
  legendas: body.legendas,
});

function page() {
  return renderRoute([{ path: "/criar", element: <CreatePage /> }, { path: "/anuncio/:id", element: <p>página do vídeo</p> }], "/criar");
}

async function upload(user: ReturnType<typeof userEvent.setup>, testId: string, url: string) {
  FakeXHR.next = url;
  const zone = await screen.findByTestId(testId);
  const input = zone.querySelector('input[type="file"]') as HTMLInputElement;
  await user.upload(input, new File(["x"], "p.png", { type: "image/png" }));
  await waitFor(() => expect(zone.querySelector(`img[src="${url}"]`)).not.toBeNull());
}

beforeEach(async () => {
  (globalThis as unknown as { XMLHttpRequest: typeof FakeXHR }).XMLHttpRequest = FakeXHR;
  await setLanguage("pt-BR");
});

describe("criar vídeo", () => {
  it("fluxo completo: modo, foto, embalagem, voz, legenda, idioma e um único pedido", async () => {
    let creates = 0;
    const calls = mockApi({
      "GET /conta": account(),
      "GET /vozes": { vozes: voices, frase: "" },
      "POST /anuncios/resumo": (b: unknown) => summary(b as Record<string, unknown>),
      "POST /anuncios": async () => {
        creates++;
        await new Promise((r) => setTimeout(r, 30));
        return ad({ id: "novo", estado: "produzindo" });
      },
    });
    const user = userEvent.setup();
    const { router } = page();

    // 1. modo: seis modos, escolhe Unboxing
    const group = await screen.findByRole("radiogroup", { name: "Escolha o modo" });
    expect(within(group).getAllByRole("radio")).toHaveLength(6);
    await user.click(within(group).getByRole("radio", { name: /POV Unboxing/ }));
    expect(within(group).getByRole("radio", { name: /POV Unboxing/ })).toHaveAttribute("aria-checked", "true");
    await user.click(screen.getByTestId("next"));

    // 2. produto: sem foto não continua; sem recorte manual; embalagem recomendada
    expect(screen.getByTestId("next")).toBeDisabled();
    expect(await screen.findByText(/sem recorte manual/)).toBeInTheDocument();
    expect(screen.getByText("Recomendado para este modo")).toBeInTheDocument();
    await upload(user, "upload-photo", "/files/produto.png");
    await upload(user, "upload-packaging", "/files/caixa.png");
    await user.type(screen.getByLabelText("Nome"), "Garrafa Azul");
    await user.click(screen.getByTestId("next"));

    // 3. idioma, voz e legendas
    await user.click(await screen.findByRole("radio", { name: "English (US)" }));
    const lib = await screen.findByTestId("voice-library");
    expect(within(lib).queryByText("Bruno")).toBeNull();          // Bruno não fala inglês: some da lista
    expect(within(lib).getByText("As prévias são em português.")).toBeInTheDocument();
    expect(screen.getByTestId("next")).toBeDisabled();             // narração ligada exige voz
    await user.click(within(lib).getByRole("radio", { name: "Escolher Júlia" }));
    await user.click(within(lib).getByRole("button", { name: "Ouvir Júlia" }));
    expect(within(lib).getByRole("button", { name: "Parar" })).toHaveAttribute("aria-pressed", "true");
    await user.click(screen.getByRole("radio", { name: /Alto contraste/ }));
    await user.click(screen.getByTestId("next"));

    // 4. revisar e criar (um clique só, mesmo com duplo clique)
    const sum = await screen.findByTestId("summary");
    expect(within(sum).getByText("POV Unboxing")).toBeInTheDocument();
    expect(within(sum).getByText("Júlia")).toBeInTheDocument();
    expect(within(sum).getByText("Alto contraste")).toBeInTheDocument();
    expect(within(sum).getByText("Vertical 9:16 · 1080×1920")).toBeInTheDocument();
    expect(await screen.findByTestId("notes")).toHaveTextContent("pronúncia");
    expect(sum).not.toHaveTextContent(/R\$|US\$|custo/i);          // nada de custo na revisão
    const btn = await screen.findByTestId("create-submit");
    await waitFor(() => expect(btn).toBeEnabled());
    await user.dblClick(btn);
    await waitFor(() => expect(router.state.location.pathname).toBe("/anuncio/novo"));
    expect(creates).toBe(1);
    const sent = calls.find((c) => c.method === "POST" && c.path === "/anuncios")!.body as Record<string, unknown>;
    expect(sent).toMatchObject({
      foto: "/files/produto.png",
      embalagem: "/files/caixa.png",
      formato: "pov_unboxing",
      narracao: true,
      voz: "julia",
      legendas: true,
      estilo_legenda: "contraste",
      idioma: "en",
      nome: "Garrafa Azul",
      confirmado: true,
    });
    expect(String(sent.chave)).toMatch(/^criar-/);
  });

  it("narração e legendas desligadas: sem voz, sem estilos e o pedido diz isso", async () => {
    const calls = mockApi({
      "GET /conta": account(),
      "GET /vozes": { vozes: voices, frase: "" },
      "POST /anuncios/resumo": (b: unknown) => summary(b as Record<string, unknown>),
    });
    sessionStorage.setItem("cenara.rascunho", JSON.stringify({ foto: "/files/p.png", mode: "cinematico" }));
    const user = userEvent.setup();
    page();
    await screen.findByRole("radiogroup", { name: "Escolha o modo" });
    await user.click(screen.getByTestId("next"));
    await user.click(screen.getByTestId("next"));
    await user.click(await screen.findByTestId("toggle-narration"));
    expect(screen.queryByTestId("voice-library")).toBeNull();
    await user.click(screen.getByTestId("toggle-captions"));
    expect(screen.queryByRole("radiogroup", { name: "Estilo das legendas" })).toBeNull();
    expect(screen.getByText("Sem legendas, nenhum texto aparece no vídeo.")).toBeInTheDocument();
    await user.click(screen.getByTestId("next"));
    const sum = await screen.findByTestId("summary");
    expect(within(sum).getByText("Sem narração")).toBeInTheDocument();
    expect(within(sum).getByText("Sem legendas")).toBeInTheDocument();
    await waitFor(() => expect(calls.some((c) => c.path === "/anuncios/resumo")).toBe(true));
    const body = calls.find((c) => c.path === "/anuncios/resumo")!.body as Record<string, unknown>;
    expect(body).toMatchObject({ formato: "cinematico", narracao: false, legendas: false });
    expect(body).not.toHaveProperty("voz");
  });

  it("UGC Review trava a narração ligada", async () => {
    mockApi({ "GET /conta": account(), "GET /vozes": { vozes: voices, frase: "" } });
    sessionStorage.setItem("cenara.rascunho", JSON.stringify({ foto: "/files/p.png", mode: "ugc_review", narracao: false }));
    const user = userEvent.setup();
    page();
    await screen.findByRole("radiogroup", { name: "Escolha o modo" });
    await user.click(screen.getByTestId("next"));
    await user.click(screen.getByTestId("next"));
    const sw = await screen.findByTestId("toggle-narration");
    expect(sw).toBeDisabled();
    expect(sw).toHaveAttribute("data-state", "checked");
    expect(screen.getByText("O UGC Review precisa de narração.")).toBeInTheDocument();
  });

  it("quando o servidor recusa, mostra o motivo e não deixa criar", async () => {
    mockApi({
      "GET /conta": account(),
      "GET /vozes": { vozes: voices, frase: "" },
      "POST /anuncios/resumo": (b: unknown) => ({ ...summary(b as Record<string, unknown>), pode_criar: false, motivo: "Não conseguimos criar vídeos agora." }),
    });
    sessionStorage.setItem("cenara.rascunho", JSON.stringify({ foto: "/files/p.png", narracao: false }));
    const user = userEvent.setup();
    page();
    await screen.findByRole("radiogroup", { name: "Escolha o modo" });
    for (let i = 0; i < 3; i++) await user.click(screen.getByTestId("next"));
    expect(await screen.findByText("Não conseguimos criar vídeos agora.")).toBeInTheDocument();
    expect(screen.getByTestId("create-submit")).toBeDisabled();
  });

  it("sem plano, leva para Meu plano", async () => {
    mockApi({ "GET /conta": account({ plano: null, videos_restantes: 0, videos_total: 0 }) });
    page();
    expect(await screen.findByRole("link", { name: "Escolher plano" })).toHaveAttribute("href", "/meu-plano");
  });

  it("tipo de arquivo inválido é recusado antes do envio", async () => {
    mockApi({ "GET /conta": account() });
    const user = userEvent.setup({ applyAccept: false });
    page();
    await screen.findByRole("radiogroup", { name: "Escolha o modo" });
    await user.click(screen.getByTestId("next"));
    const input = (await screen.findByTestId("upload-photo")).querySelector('input[type="file"]') as HTMLInputElement;
    await user.upload(input, new File(["x"], "a.gif", { type: "image/gif" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("PNG, JPG ou WEBP");
  });
});
