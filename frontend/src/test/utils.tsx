
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { createMemoryRouter, RouterProvider, type RouteObject } from "react-router";
import { vi } from "vitest";
import "@/i18n";
import i18n from "@/i18n";
import { TooltipProvider } from "@/components/ui/tooltip";
import { ThemeProvider } from "@/hooks/useTheme";
import { CAPTION_STYLES, type AccountResponse, type Ad, type CaptionStyle, type Voice } from "@/types/api";

export type Handler = (body: unknown, url: string) => unknown | Promise<unknown>;
export interface Call {
  method: string;
  path: string;
  body: unknown;
}

/** Substitui o fetch: "METODO /caminho" → resposta (objeto) ou {status, body} para erros. */
export function mockApi(routes: Record<string, Handler | unknown>) {
  const calls: Call[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = typeof input === "string" ? input : (input as Request).url;
    const path = url.replace(/^https?:\/\/[^/]+/, "").replace(/^\/api\/c/, "");
    const method = (init?.method ?? "GET").toUpperCase();
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ method, path, body });
    const key = Object.keys(routes).find((k) => {
      const [m, p] = k.split(" ");
      return m === method && new RegExp(`^${p!.replace(/:[^/]+/g, "[^/]+")}$`).test(path);
    });
    if (!key) return new Response(JSON.stringify({ error: { message: "rota não simulada " + path } }), { status: 404 });
    const r = routes[key];
    const out = typeof r === "function" ? await (r as Handler)(body, path) : r;
    if (out instanceof Response) return out;                     // resposta crua (arquivo de vídeo, erro HTTP)
    if (out && typeof out === "object" && "__status" in out) {
      const o = out as { __status: number; message: string };
      return new Response(JSON.stringify({ error: { message: o.message } }), { status: o.__status });
    }
    return new Response(JSON.stringify(out), { status: 200, headers: { "Content-Type": "application/json" } });
  });
  return calls;
}

export function renderRoute(routes: RouteObject[], at: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const router = createMemoryRouter(routes, { initialEntries: [at] });
  const utils = render(
    <QueryClientProvider client={qc}>
      <ThemeProvider>
        <TooltipProvider>
          <RouterProvider router={router} />
        </TooltipProvider>
      </ThemeProvider>
    </QueryClientProvider>,
  );
  return { ...utils, router, qc };
}

export async function setLanguage(l: string) {
  await i18n.changeLanguage(l);
}

export const plan = {
  id: "essencial",
  nome: "Essencial",
  preco: "R$ 79,99",
  videos_mes: 30,
  duracao_s: 10,
  min_generativo_s: 10,
  qualidade: "Alta definição",
  descricao: "Para começar",
  inclui: ["Narração"],
  experimental: true,
  resolucao: "720p",
  disponivel: true,
  validacao: "Experimental",
};

export const premium = { ...plan, id: "premium", nome: "Premium", preco: "R$ 199,90", disponivel: false, validacao: "Em validação" };

export const ESTILOS = Object.fromEntries(CAPTION_STYLES.map((s) => [s, s])) as Record<CaptionStyle, string>;

export function account(over: Partial<AccountResponse["conta"]> = {}): AccountResponse {
  return {
    conta: {
      cliente: { ref: "conta-teste", nome: "Cliente de demonstração", simulado: true },
      plano: plan,
      videos_total: 30,
      videos_usados: 2,
      videos_em_producao: 0,
      videos_restantes: 28,
      periodo_fim: 1_800_000_000,
      renovacao_paga: false,
      ...over,
    },
    planos: [plan, premium],
    demonstracao: true,
    formatos: {
      auto: { nome: "Automático", descricao: "", precisa_narracao: false, maos: "automatico" },
      pov_unboxing: { nome: "POV Unboxing", descricao: "", precisa_narracao: false, maos: "pov" },
      pov_review: { nome: "POV Review", descricao: "", precisa_narracao: false, maos: "pov" },
      ugc_review: { nome: "UGC Review", descricao: "", precisa_narracao: true, maos: "pov" },
      cinematico: { nome: "Cinematográfico", descricao: "", precisa_narracao: false, maos: "nenhuma" },
      demonstracao: { nome: "Demonstração", descricao: "", precisa_narracao: false, maos: "lateral" },
      moda: { nome: "Moda", descricao: "", precisa_narracao: false, maos: "pessoa" },
    },
    idiomas: { "pt-BR": "Português (Brasil)", en: "English (US)", es: "Español (Latinoamérica)" },
    estilos_legenda: ESTILOS,
    aviso_conta: "",
    problemas: { maos: "Mãos estranhas", borrado: "Imagem borrada" },
  };
}

export const voices: Voice[] = [
  { id: "julia", nome: "Júlia", descricao: "Jovem", genero: "feminina", estilo: "", categorias: ["Jovem", "Natural"], previa: "/p/julia", previa_teste: true, idiomas: ["pt-BR", "en", "es"] },
  { id: "bruno", nome: "Bruno", descricao: "Grave", genero: "masculina", estilo: "", categorias: ["Grave"], previa: "/p/bruno", previa_teste: false, idiomas: ["pt-BR"] },
  { id: "rio", nome: "Rio", descricao: "Calma", genero: "neutra", estilo: "", categorias: ["Natural"], previa: "/p/rio", previa_teste: false, idiomas: ["pt-BR", "en"] },
];

export function ad(over: Partial<Ad> = {}): Ad {
  return {
    id: "v1",
    nome: "Garrafa Azul",
    criado: 1_765_000_000,
    estado: "pronto",
    etapas: [
      { id: "analise", texto: "", estado: "feito" },
      { id: "cenas", texto: "", estado: "feito" },
      { id: "montagem", texto: "", estado: "feito" },
    ],
    erro: "",
    foto: "/files/f.png",
    video: "/files/v.mp4",
    capa: "/files/c.jpg",
    duracao_s: 15,
    arquivo: "garrafa-azul.mp4",
    legenda: "Garrafa azul.\n\nVídeo criado com IA.",
    hashtags: ["#tiktokshop"],
    falas: ["Olha"],
    estilo_legenda: "padrao",
    estilos_legenda: ESTILOS,
    voz: { id: "julia", nome: "Júlia" },
    formato: "POV Review",
    modo: "pov_review",
    modo_pedido: "auto",
    idioma: "pt-BR",
    narracao: true,
    legendas: true,
    sem_som: false,
    avisos: ["Escolhemos POV Review: mãos mostrando de perto os detalhes reais."],
    aviso_ia: "Este anúncio foi criado com IA.",
    demonstracao: true,
    falas_mudaram: false,
    ...over,
  };
}
