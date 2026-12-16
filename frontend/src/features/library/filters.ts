import type { AdListItem, AdState, ModeKey, SavedDraft } from "@/types/api";

/** Meus vídeos: as duas abas e o que fica na URL (recarregar ou voltar mantém a aba, a busca e os filtros). */
export const TABS = ["videos", "rascunhos"] as const;
export type Tab = (typeof TABS)[number];
export const STATES = ["all", "pronto", "produzindo", "falhou"] as const;
export type StateFilter = (typeof STATES)[number];
export const STEPS = ["setup", "custom", "review"] as const;
export const STEP_FILTERS = ["all", ...STEPS] as const;
export type StepFilter = (typeof STEP_FILTERS)[number];
export const ORDERS = ["recentes", "antigos", "nome"] as const;
export type Order = (typeof ORDERS)[number];

export interface LibraryQuery {
  tab: Tab;
  q: string;
  modo: string;
  estado: StateFilter;
  etapa: StepFilter;
  ordem: Order;
  page: number;
}

function pick<T extends string>(allowed: readonly T[], v: string | null, fallback: T): T {
  return allowed.includes(v as T) ? (v as T) : fallback;
}

export function readQuery(p: URLSearchParams): LibraryQuery {
  return {
    tab: pick(TABS, p.get("aba"), "videos"),
    q: p.get("q") ?? "",
    modo: p.get("modo") ?? "",
    estado: pick(STATES, p.get("estado"), "all"),
    etapa: pick(STEP_FILTERS, p.get("etapa"), "all"),
    ordem: pick(ORDERS, p.get("ordem"), "recentes"),
    page: Math.max(1, Number(p.get("p") ?? 1) || 1),
  };
}

/** O nome que o rascunho mostra: o dado em Renomear, senão o nome do produto. */
export const draftTitle = (r: Pick<SavedDraft, "titulo" | "nome">) => r.titulo || r.nome || "";

const norm = (s: string) =>
  s
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLocaleLowerCase()
    .trim();

function sortBy<T>(list: T[], ordem: Order, name: (x: T) => string, when: (x: T) => number): T[] {
  const out = [...list];
  if (ordem === "nome") out.sort((a, b) => name(a).localeCompare(name(b), undefined, { sensitivity: "base" }));
  else out.sort((a, b) => (ordem === "antigos" ? when(a) - when(b) : when(b) - when(a)));
  return out;
}

export function filterAds(list: AdListItem[], f: Pick<LibraryQuery, "q" | "modo" | "estado" | "ordem">): AdListItem[] {
  const term = norm(f.q);
  const hit = list.filter(
    (a) =>
      (f.estado === "all" || a.estado === (f.estado as AdState)) &&
      (!f.modo || a.modo === f.modo) &&
      (!term || norm(a.nome).includes(term)),
  );
  return sortBy(hit, f.ordem, (a) => a.nome, (a) => toSeconds(a.criado));
}

export function filterDrafts(list: SavedDraft[], f: Pick<LibraryQuery, "q" | "modo" | "etapa" | "ordem">): SavedDraft[] {
  const term = norm(f.q);
  const step = STEPS.indexOf(f.etapa as (typeof STEPS)[number]);
  const hit = list.filter(
    (r) => (step < 0 || r.etapa === step) && (!f.modo || r.modo === f.modo) && (!term || norm(draftTitle(r)).includes(term)),
  );
  return sortBy(hit, f.ordem, draftTitle, (r) => r.atualizado);
}

/** Os modos que aparecem na lista (o filtro só oferece o que existe). */
export function modesIn(list: { modo?: ModeKey | "" | null }[]): ModeKey[] {
  return [...new Set(list.map((x) => x.modo).filter((m): m is ModeKey => !!m))];
}

function toSeconds(v: number | string | null | undefined): number {
  if (v === null || v === undefined) return 0;
  if (typeof v === "number") return v < 1e12 ? v : v / 1000;
  const t = Date.parse(v);
  return Number.isNaN(t) ? 0 : t / 1000;
}
