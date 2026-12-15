import type { CaptionStyle, CreateOptions, DuplicateDraft, FashionStyle, FashionWearer, ModeKey, Preferences, VideoLanguage } from "@/types/api";
import { FASHION_STYLES, FASHION_TEXT_MAX } from "@/types/api";

/** Rascunho da criação: guardado no navegador a cada mudança (sobrevive a recarregar a página e a trocar de etapa). */
export const DRAFT_KEY = "cenara.rascunho";
export const STEP_KEY = "cenara.rascunho.etapa";

export interface Draft {
  /** vazio até o cliente escolher: nenhum modo vem marcado */
  mode: ModeKey | "";
  foto: string;
  embalagem: string;
  referencia: string;
  nome: string;
  preco: string;
  caracteristicas: string;
  info: string;
  narracao: boolean;
  voz: string;
  legendas: boolean;
  estilo_legenda: CaptionStyle;
  idioma: VideoLanguage;
  /** Moda: variação de apresentação, texto na tela opcional e foto opcional de uma pessoa adulta com autorização */
  estilo_moda: FashionStyle;
  pessoa_moda: FashionWearer;
  texto_tela: string;
  pessoa: string;
  autorizacao_pessoa: boolean;
}

export const EMPTY_DRAFT: Draft = {
  mode: "",
  foto: "",
  embalagem: "",
  referencia: "",
  nome: "",
  preco: "",
  caracteristicas: "",
  info: "",
  narracao: true,
  voz: "",
  legendas: true,
  estilo_legenda: "padrao",
  idioma: "pt-BR",
  estilo_moda: "espelho",
  pessoa_moda: "mulher",
  texto_tela: "",
  pessoa: "",
  autorizacao_pessoa: false,
};

export function hasSavedDraft(): boolean {
  try {
    return !!localStorage.getItem(DRAFT_KEY);
  } catch {
    return false;
  }
}

export function loadDraft(): Draft {
  try {
    const raw = localStorage.getItem(DRAFT_KEY);
    if (raw) return { ...EMPTY_DRAFT, ...(JSON.parse(raw) as Partial<Draft>) };
  } catch {
    /* ignora */
  }
  return EMPTY_DRAFT;
}

export function saveDraft(d: Draft, step?: number) {
  try {
    localStorage.setItem(DRAFT_KEY, JSON.stringify(d));
    if (step !== undefined) localStorage.setItem(STEP_KEY, String(step));
  } catch {
    /* ignora */
  }
}

export function loadStep(): number {
  try {
    const n = Number(localStorage.getItem(STEP_KEY) ?? 0);
    return Number.isInteger(n) && n >= 0 && n <= 2 ? n : 0;
  } catch {
    return 0;
  }
}

export function clearDraft() {
  try {
    localStorage.removeItem(DRAFT_KEY);
    localStorage.removeItem(STEP_KEY);
  } catch {
    /* ignora */
  }
}

/** Preferências criativas só preenchem um rascunho novo; nunca sobrescrevem o que o cliente já mexeu. */
export function withPreferences(d: Draft, p: Preferences): Draft {
  return {
    ...d,
    ...(p.voz !== undefined ? { voz: p.voz } : {}),
    ...(p.estilo_legenda ? { estilo_legenda: p.estilo_legenda } : {}),
    ...(p.idioma ? { idioma: p.idioma } : {}),
    ...(p.narracao !== undefined ? { narracao: p.narracao } : {}),
    ...(p.legendas !== undefined ? { legendas: p.legendas } : {}),
  };
}

/** "Duplicar" um vídeo: as mesmas escolhas e fotos num rascunho novo, que o cliente revisa antes de gerar. */
export function fromDuplicate(r: DuplicateDraft): Draft {
  return {
    ...EMPTY_DRAFT,
    mode: r.formato,
    foto: r.foto,
    embalagem: r.embalagem,
    referencia: r.referencia,
    nome: r.nome,
    preco: r.preco,
    info: r.info,
    narracao: r.narracao,
    voz: r.voz,
    legendas: r.legendas,
    estilo_legenda: r.estilo_legenda,
    idioma: r.idioma,
    estilo_moda: r.estilo_moda && (FASHION_STYLES as readonly string[]).includes(r.estilo_moda) ? r.estilo_moda : "espelho",
    pessoa_moda: r.pessoa_moda === "homem" ? "homem" : "mulher",
    texto_tela: r.texto_tela ?? "",
  };
}

export const isFashion = (m: Draft["mode"]) => m === "moda";

/** Moda sem voz: o vídeo é mudo e a única legenda é o texto na tela, se houver. */
export const fashionReady = (d: Draft) => !d.pessoa || d.autorizacao_pessoa;

export const usesPackaging = (m: Draft["mode"]) => m === "pov_unboxing" || m === "auto";

/** O pedido exato que vai ao servidor: só o que o cliente escolheu (sem recorte, ambiente, música ou resolução). */
export function toRequest(d: Draft & { mode: ModeKey }): CreateOptions {
  if (d.mode === "moda") {
    const texto = d.texto_tela.split(/\s+/).filter(Boolean).join(" ").slice(0, FASHION_TEXT_MAX);
    const r: CreateOptions = {
      foto: d.foto,
      formato: "moda",
      narracao: false,
      legendas: !!texto,
      estilo_legenda: d.estilo_legenda,
      idioma: d.idioma,
      estilo_moda: d.estilo_moda,
    };
    if (d.pessoa) {
      r.pessoa = d.pessoa;
      r.autorizacao_pessoa = d.autorizacao_pessoa;
    } else r.pessoa_moda = d.pessoa_moda;
    if (texto) r.texto_tela = texto;
    if (d.referencia) r.referencia = d.referencia;
    if (d.nome.trim()) r.nome = d.nome.trim();
    if (d.preco.trim()) r.preco = d.preco.trim();
    if (d.info.trim()) r.info = d.info.trim();
    return r;
  }
  const narracao = d.mode === "ugc_review" ? true : d.narracao;
  const r: CreateOptions = {
    foto: d.foto,
    formato: d.mode,
    narracao,
    legendas: d.legendas,
    estilo_legenda: d.estilo_legenda,
    idioma: d.idioma,
  };
  if (narracao && d.voz) r.voz = d.voz;
  if (d.embalagem && usesPackaging(d.mode)) r.embalagem = d.embalagem;
  if (d.referencia) r.referencia = d.referencia;
  if (d.nome.trim()) r.nome = d.nome.trim();
  if (d.preco.trim()) r.preco = d.preco.trim();
  if (d.caracteristicas.trim()) r.caracteristicas = d.caracteristicas.trim();
  if (d.info.trim()) r.info = d.info.trim();
  return r;
}
