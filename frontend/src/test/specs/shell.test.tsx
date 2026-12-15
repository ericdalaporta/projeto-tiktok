import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { AppShell } from "@/components/layout/AppShell";
import { HomePage } from "@/features/home/HomePage";
import i18n from "@/i18n";
import { account, ad, mockApi, renderRoute, setLanguage } from "../utils";

function routes() {
  return [{ path: "/", element: <AppShell />, children: [{ path: "/", element: <HomePage /> }] }];
}

describe("estrutura do app", () => {
  it("mostra as cinco seções e nada do laboratório", async () => {
    mockApi({ "GET /conta": account(), "GET /anuncios": { anuncios: [], conta: account().conta }, "GET /publicacoes": { publicacoes: [], contas: [], real: false } });
    await setLanguage("pt-BR");
    renderRoute(routes(), "/");
    const nav = (await screen.findAllByRole("navigation", { name: "Navegação principal" }))[0]!;
    for (const n of ["Visão geral", "Criar vídeo", "Meus vídeos", "Publicações", "Configurações"]) {
      expect(within(nav).getByText(n)).toBeInTheDocument();
    }
    expect(within(nav).queryByText("Meu plano")).toBeNull();            // o plano mora em Configurações
    expect(within(nav).getAllByRole("link")).toHaveLength(5);
    expect(document.querySelector('a[href*="laboratorio"]')).toBeNull();
    expect(await screen.findByTestId("onboarding")).toBeInTheDocument();
    expect(screen.getByTestId("demo-banner")).toBeInTheDocument();
  });

  it("troca o idioma do aplicativo e guarda a escolha", async () => {
    mockApi({ "GET /conta": account(), "GET /anuncios": { anuncios: [ad()], conta: account().conta }, "GET /publicacoes": { publicacoes: [], contas: [], real: false } });
    await setLanguage("pt-BR");
    renderRoute(routes(), "/");
    const user = userEvent.setup();
    await user.click((await screen.findAllByTestId("language-menu"))[0]!);
    await user.click(await screen.findByTestId("lang-en"));
    await waitFor(() => expect(screen.getAllByText("Overview").length).toBeGreaterThan(0));
    expect(localStorage.getItem("cenara.idioma")).toBe("en");
    expect(document.documentElement.lang).toBe("en");
    await setLanguage("es");
    await waitFor(() => expect(screen.getAllByText("Resumen").length).toBeGreaterThan(0));
    await setLanguage("pt-BR");
  });

  it("troca o tema, aplica no <html> e guarda", async () => {
    mockApi({ "GET /conta": account(), "GET /anuncios": { anuncios: [], conta: account().conta }, "GET /publicacoes": { publicacoes: [], contas: [], real: false } });
    renderRoute(routes(), "/");
    const user = userEvent.setup();
    await user.click((await screen.findAllByTestId("theme-menu"))[0]!);
    await user.click(await screen.findByTestId("theme-dark"));
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(localStorage.getItem("cenara.tema")).toBe("dark");
    await user.click(screen.getAllByTestId("theme-menu")[0]!);
    await user.click(await screen.findByTestId("theme-light"));
    expect(document.documentElement.classList.contains("dark")).toBe(false);
  });

  it("franquia vem do servidor, sem números inventados", async () => {
    mockApi({ "GET /conta": account({ videos_restantes: 7, videos_usados: 23 }), "GET /anuncios": { anuncios: [], conta: account().conta }, "GET /publicacoes": { publicacoes: [], contas: [], real: false } });
    await setLanguage("pt-BR");
    renderRoute(routes(), "/");
    const box = await screen.findByTestId("home-allowance");
    expect(within(box).getByText("7")).toBeInTheDocument();
    expect(within(box).getByText("23 de 30 usados")).toBeInTheDocument();
  });
});

describe("separação cliente × laboratório", () => {
  it("o código do cliente não chama a API do laboratório nem cita provedores", () => {
    const files: string[] = [];
    const walk = (d: string) => {
      for (const f of readdirSync(d)) {
        const p = join(d, f);
        if (statSync(p).isDirectory()) {
          if (f !== "test") walk(p);
        } else if (/\.(ts|tsx)$/.test(f)) files.push(p);
      }
    };
    walk(join(process.cwd(), "src"));
    const src = files.map((f) => readFileSync(f, "utf8").toLowerCase()).join("\n");
    for (const p of ["/api/lab", "/api/v/", "fal.ai", "fal-ai", "elevenlabs", "kling", "seedance", "longcat", "mischief", "runware", "pruna", "us$", "crédito"]) {
      expect(src.includes(p), p).toBe(false);
    }
    expect(i18n.language).toBeTruthy();
  });
});
