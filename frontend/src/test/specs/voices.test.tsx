import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, describe, expect, it } from "vitest";
import { VoiceLibrary } from "@/components/creation/VoiceLibrary";
import type { Voice } from "@/types/api";
import { setLanguage } from "../utils";

const v = (id: string, nome: string, genero: Voice["genero"], destaque: boolean, previa_teste = false): Voice => ({
  id, nome, descricao: `Descrição longa de ${nome} que precisa caber sem cortar o cartão`, genero, estilo: "",
  categorias: ["natural"], previa: `/p/${id}`, previa_teste, idiomas: ["pt-BR"], destaque,
});
const catalogo = [
  v("julia", "Júlia", "feminina", true, true),
  v("gui", "Gui", "masculina", true),
  v("ana", "Ana", "feminina", false),
  v("caio", "Caio", "masculina", false),
];

function Harness({ inicial = "" }: { inicial?: string }) {
  const [voz, setVoz] = useState(inicial);
  return <VoiceLibrary voices={catalogo} value={voz} onChange={setVoz} language="pt-BR" />;
}

beforeEach(async () => {
  await setLanguage("pt-BR");
  localStorage.clear();
});

describe("Biblioteca de vozes (Missão 9)", () => {
  it("principais primeiro; as demais sob 'Todas as vozes'; filtro busca em todas", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const lib = screen.getByTestId("voice-library");
    const main = within(lib).getByTestId("voice-main");
    expect(within(main).getByText("Júlia")).toBeInTheDocument();
    expect(within(main).getByText("Gui")).toBeInTheDocument();
    expect(within(lib).queryByText("Ana")).toBeNull();
    // prévia de teste é rotulada como demonstração, nunca como a voz final
    expect(within(lib).getByText(/amostra de demonstração/)).toBeInTheDocument();

    const toggle = within(lib).getByRole("button", { name: "Todas as vozes (4)" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await user.click(toggle);
    expect(within(within(lib).getByTestId("voice-all")).getByText("Ana")).toBeInTheDocument();
    await user.click(within(lib).getByRole("button", { name: "Mostrar só as principais" }));
    expect(within(lib).queryByText("Ana")).toBeNull();

    // com busca, a lista é uma só e inclui as vozes fora das principais
    await user.type(within(lib).getByRole("searchbox"), "caio");
    expect(within(lib).getByText("Caio")).toBeInTheDocument();
    expect(within(lib).queryByTestId("voice-main")).toBeNull();
  });

  it("a voz escolhida fora das principais continua visível", () => {
    render(<Harness inicial="caio" />);
    const radio = screen.getByRole("radio", { name: "Escolher Caio" });
    expect(radio).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("button", { name: "Mostrar só as principais" })).toHaveAttribute("aria-expanded", "true");
  });

  it("layout pelo contêiner: sem rolagem lateral nos filtros, grade sem quebra de janela", () => {
    render(<Harness />);
    const lib = screen.getByTestId("voice-library");
    expect(lib.className).toContain("@container");
    const cats = within(lib).getByRole("group", { name: "Categorias" });
    expect(cats.className).toContain("flex-wrap");
    expect(cats.className).not.toContain("overflow-x");
    const grid = within(lib).getByTestId("voice-main").querySelector(".grid")!;
    expect(grid.className).toContain("@xl:grid-cols-2");
    expect(grid.className).not.toMatch(/(^|\s)sm:grid-cols/);
  });
});
