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
  duracao_s: 10,
  min_generativo_s: 10,
  qualidade: "Alta definição",
  plano: "Essencial",
  voz: body.narracao ? "Júlia" : "",
  videos_restantes: 28,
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

const base = {
  "GET /conta": account(),
  "GET /vozes": { vozes: voices, frase: "" },
  "GET /preferencias": { preferencias: {} },
  "GET /produtos": { produtos: [] },
};

function page() {
  return renderRoute([{ path: "/criar", element: <CreatePage /> }, { path: "/anuncio/:id", element: <p>página do vídeo</p> }], "/criar");
}

function draft(d: Record<string, unknown>) {
  localStorage.setItem("cenara.rascunho", JSON.stringify(d));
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
  it("fluxo completo em três etapas: produto e modo, personalização, revisar e gerar (um único pedido)", async () => {
    let creates = 0;
    const calls = mockApi({
      ...base,
      "POST /anuncios/resumo": (b: unknown) => summary(b as Record<string, unknown>),
      "POST /anuncios": async () => {
        creates++;
        await new Promise((r) => setTimeout(r, 30));
        return ad({ id: "novo", estado: "produzindo" });
      },
    });
    const user = userEvent.setup();
    const { router } = page();

    // 1. produto e modo: sete modos, nenhum marcado; sem foto e sem modo não continua
    const group = await screen.findByRole("radiogroup", { name: "Escolha o modo" });
    const radios = within(group).getAllByRole("radio");
    expect(radios).toHaveLength(7);
    expect(radios.every((r) => r.getAttribute("aria-checked") === "false")).toBe(true);
    expect(screen.getByTestId("next")).toBeDisabled();
    expect(screen.getAllByText("Exemplo ilustrativo").length).toBe(7);  // exemplos rotulados, não "resultados"
    await upload(user, "upload-photo", "/files/produto.png");
    expect(screen.getByTestId("next")).toBeDisabled();                     // ainda falta o modo
    await user.click(within(group).getByRole("radio", { name: /POV Unboxing/ }));
    expect(within(group).getByRole("radio", { name: /POV Unboxing/ })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText("Recomendado para este modo")).toBeInTheDocument();
    await upload(user, "upload-packaging", "/files/caixa.png");
    await upload(user, "upload-reference", "/files/ref.png");
    expect(screen.queryByLabelText("Nome")).toBeNull();                     // detalhes recolhidos
    await user.click(screen.getByTestId("details-toggle"));
    await user.type(screen.getByLabelText("Nome"), "Garrafa Azul");
    expect(screen.getByTestId("preview-label")).toHaveTextContent("não é o seu vídeo");
    await user.click(screen.getByTestId("next"));

    // 2. personalização: idioma, voz (filtros) e legendas (15 estilos)
    await user.click(await screen.findByRole("radio", { name: "English (US)" }));
    const lib = await screen.findByTestId("voice-library");
    expect(within(lib).queryByText("Bruno")).toBeNull();                    // Bruno não fala inglês
    expect(within(lib).getByText("As prévias são em português.")).toBeInTheDocument();
    await user.click(within(lib).getByRole("tab", { name: "Neutras" }));
    expect(within(lib).getByText("Rio")).toBeInTheDocument();
    expect(within(lib).queryByText("Júlia")).toBeNull();
    await user.click(within(lib).getByRole("tab", { name: "Todas" }));
    await user.type(within(lib).getByRole("searchbox"), "jov");
    expect(within(lib).queryByText("Rio")).toBeNull();
    expect(screen.getByTestId("next")).toBeDisabled();                      // narração ligada exige voz
    await user.click(within(lib).getByRole("radio", { name: "Escolher Júlia" }));
    await user.click(within(lib).getByRole("button", { name: "Ouvir Júlia" }));
    expect(within(lib).getByRole("button", { name: "Parar" })).toHaveAttribute("aria-pressed", "true");
    await user.click(within(lib).getByRole("button", { name: "Favoritar Júlia" }));
    expect(JSON.parse(localStorage.getItem("cenara.vozes.favoritas")!)).toEqual(["julia"]);
    const styles = screen.getByRole("radiogroup", { name: "Estilo das legendas" });
    expect(within(styles).getAllByRole("radio")).toHaveLength(15);
    await user.click(within(styles).getByRole("radio", { name: "Caixa preta" }));
    await user.click(screen.getByTestId("next"));

    // 3. revisar e gerar (um clique só, mesmo com duplo clique)
    const sum = await screen.findByTestId("summary");
    expect(within(sum).getByText("POV Unboxing")).toBeInTheDocument();
    expect(within(sum).getByText("Júlia")).toBeInTheDocument();
    expect(within(sum).getByText("Caixa preta")).toBeInTheDocument();
    expect(within(sum).getByText("Vertical 9:16 · 1080×1920")).toBeInTheDocument();
    expect(within(sum).getByText("Produto · Embalagem · Referência")).toBeInTheDocument();
    expect(await screen.findByTestId("notes")).toHaveTextContent("pronúncia");
    expect(sum).not.toHaveTextContent(/R\$|US\$|custo|crédito|720p|resolução/i);
    const btn = await screen.findByTestId("create-submit");
    await waitFor(() => expect(btn).toBeEnabled());
    await user.dblClick(btn);
    await waitFor(() => expect(router.state.location.pathname).toBe("/anuncio/novo"));
    expect(creates).toBe(1);
    const sent = calls.find((c) => c.method === "POST" && c.path === "/anuncios")!.body as Record<string, unknown>;
    expect(sent).toMatchObject({
      foto: "/files/produto.png",
      embalagem: "/files/caixa.png",
      referencia: "/files/ref.png",
      formato: "pov_unboxing",
      narracao: true,
      voz: "julia",
      legendas: true,
      estilo_legenda: "contraste",
      idioma: "en",
      nome: "Garrafa Azul",
      confirmado: true,
    });
    for (const k of ["recorte", "ambiente", "audio", "resolucao", "proporcao", "modelo"]) expect(sent).not.toHaveProperty(k);
    expect(String(sent.chave)).toMatch(/^criar-/);
    expect(localStorage.getItem("cenara.rascunho")).toBeNull();           // rascunho some depois de criar
  });

  it("Moda: sem voz, estilo de apresentação, texto na tela e foto de pessoa só com autorização", async () => {
    const calls = mockApi({
      ...base,
      "POST /anuncios/resumo": (b: unknown) => summary(b as Record<string, unknown>),
      "POST /anuncios": () => ad({ id: "novo", estado: "produzindo" }),
    });
    const user = userEvent.setup();
    const { router } = page();
    await upload(user, "upload-photo", "/files/vestido.png");
    const group = await screen.findByRole("radiogroup", { name: "Escolha o modo" });
    await user.click(within(group).getByRole("radio", { name: /Moda/ }));
    expect(screen.queryByTestId("upload-packaging")).toBeNull();
    expect(screen.getByText(/Foto da peça inteira/)).toBeInTheDocument();
    await user.click(screen.getByTestId("next"));

    // personalização: nada de voz; estilos de apresentação; quem veste
    expect(await screen.findByTestId("fashion-options")).toBeInTheDocument();
    expect(screen.queryByTestId("toggle-narration")).toBeNull();
    expect(screen.queryByTestId("voice-library")).toBeNull();
    expect(screen.getByTestId("fashion-note")).toHaveTextContent("caimento é ilustrativo");
    const styles = screen.getByRole("radiogroup", { name: "Estilo" });
    expect(within(styles).getAllByRole("radio")).toHaveLength(6);
    await user.click(within(styles).getByRole("radio", { name: /Lookbook/ }));
    await user.click(screen.getByRole("radio", { name: "Homem" }));
    expect(screen.queryByRole("radiogroup", { name: "Estilo das legendas" })).toBeNull(); // sem texto, sem legenda
    await user.type(screen.getByTestId("fashion-text"), "Camisa de linho");
    expect(screen.getByRole("radiogroup", { name: "Estilo das legendas" })).toBeInTheDocument();
    expect(screen.getByTestId("next")).toBeEnabled();

    // foto de uma pessoa: bloqueia até a autorização ser marcada; "quem veste" some (a pessoa é a da foto)
    await upload(user, "upload-person", "/files/pessoa.png");
    expect(screen.queryByRole("radio", { name: "Homem" })).toBeNull();
    expect(screen.getByTestId("next")).toBeDisabled();
    expect(screen.getAllByText(/Confirme a autorização/).length).toBeGreaterThan(0);
    await user.click(screen.getByTestId("person-authorization"));
    expect(screen.getByTestId("next")).toBeEnabled();
    await user.click(screen.getByTestId("next"));

    const sum = await screen.findByTestId("summary");
    expect(within(sum).getByText("Moda")).toBeInTheDocument();
    expect(within(sum).getByText("Lookbook")).toBeInTheDocument();
    expect(within(sum).getByText("Da foto, com autorização")).toBeInTheDocument();
    expect(within(sum).getByText("Sem narração (modo Moda)")).toBeInTheDocument();
    expect(within(sum).getByText("Camisa de linho")).toBeInTheDocument();
    expect(sum).not.toHaveTextContent(/modelo|R\$|US\$|custo|crédito|720p/i);
    const btn = await screen.findByTestId("create-submit");
    await waitFor(() => expect(btn).toBeEnabled());
    await user.click(btn);
    await waitFor(() => expect(router.state.location.pathname).toBe("/anuncio/novo"));
    const sent = calls.find((c) => c.method === "POST" && c.path === "/anuncios")!.body as Record<string, unknown>;
    expect(sent).toMatchObject({
      foto: "/files/vestido.png",
      formato: "moda",
      narracao: false,
      legendas: true,
      estilo_moda: "lookbook",
      texto_tela: "Camisa de linho",
      pessoa: "/files/pessoa.png",
      autorizacao_pessoa: true,
    });
    expect(sent).not.toHaveProperty("voz");
    expect(sent).not.toHaveProperty("pessoa_moda");
  });

  it("o rascunho sobrevive a recarregar a página, na mesma etapa", async () => {
    mockApi(base);
    const user = userEvent.setup();
    const first = page();
    await upload(user, "upload-photo", "/files/p.png");
    await user.click(within(screen.getByRole("radiogroup", { name: "Escolha o modo" })).getByRole("radio", { name: /Demonstração/ }));
    await user.click(screen.getByTestId("next"));
    await screen.findByTestId("toggle-narration");
    first.unmount();
    page();
    expect(await screen.findByTestId("toggle-narration")).toBeInTheDocument();  // continua na personalização
    expect(screen.getByTestId("draft-status")).toHaveTextContent("Rascunho salvo");
    await user.click(screen.getByRole("button", { name: /Voltar/ }));
    const group = await screen.findByRole("radiogroup", { name: "Escolha o modo" });
    expect(within(group).getByRole("radio", { name: /Demonstração/ })).toHaveAttribute("aria-checked", "true");
  });

  it("preferências criativas preenchem um rascunho novo", async () => {
    mockApi({ ...base, "GET /preferencias": { preferencias: { idioma: "es", estilo_legenda: "karaoke", narracao: false } } });
    draft({});
    localStorage.removeItem("cenara.rascunho");
    const user = userEvent.setup();
    page();
    await upload(user, "upload-photo", "/files/p.png");
    await user.click(within(screen.getByRole("radiogroup", { name: "Escolha o modo" })).getByRole("radio", { name: /Cinemático/ }));
    await user.click(screen.getByTestId("next"));
    expect(await screen.findByRole("radio", { name: "Español (Latinoamérica)" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByTestId("toggle-narration")).toHaveAttribute("data-state", "unchecked");
    expect(screen.getByRole("radio", { name: "Karaokê" })).toHaveAttribute("aria-checked", "true");
  });

  it("narração e legendas desligadas: sem voz, sem estilos e o pedido diz isso", async () => {
    const calls = mockApi({ ...base, "POST /anuncios/resumo": (b: unknown) => summary(b as Record<string, unknown>) });
    draft({ foto: "/files/p.png", mode: "cinematico" });
    const user = userEvent.setup();
    page();
    await user.click(await screen.findByTestId("next"));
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
    mockApi(base);
    draft({ foto: "/files/p.png", mode: "ugc_review", narracao: false });
    const user = userEvent.setup();
    page();
    await user.click(await screen.findByTestId("next"));
    const sw = await screen.findByTestId("toggle-narration");
    expect(sw).toBeDisabled();
    expect(sw).toHaveAttribute("data-state", "checked");
    expect(screen.getByText("O UGC Review precisa de narração.")).toBeInTheDocument();
  });

  it("quando o servidor recusa, mostra o motivo e não deixa criar", async () => {
    mockApi({
      ...base,
      "POST /anuncios/resumo": (b: unknown) => ({ ...summary(b as Record<string, unknown>), pode_criar: false, motivo: "Não conseguimos criar vídeos agora." }),
    });
    draft({ foto: "/files/p.png", mode: "auto", narracao: false });
    const user = userEvent.setup();
    page();
    await user.click(await screen.findByTestId("next"));
    await user.click(await screen.findByTestId("next"));
    expect(await screen.findByText("Não conseguimos criar vídeos agora.")).toBeInTheDocument();
    expect(screen.getByTestId("create-submit")).toBeDisabled();
  });

  it("sem plano, leva para o plano em Configurações", async () => {
    mockApi({ ...base, "GET /conta": account({ plano: null, videos_restantes: 0, videos_total: 0 }) });
    page();
    expect(await screen.findByRole("link", { name: "Escolher plano" })).toHaveAttribute("href", "/configuracoes#plano");
  });

  it("tipo de arquivo inválido é recusado antes do envio", async () => {
    mockApi(base);
    const user = userEvent.setup({ applyAccept: false });
    page();
    const input = (await screen.findByTestId("upload-photo")).querySelector('input[type="file"]') as HTMLInputElement;
    await user.upload(input, new File(["x"], "a.gif", { type: "image/gif" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("PNG, JPG ou WEBP");
  });
});
