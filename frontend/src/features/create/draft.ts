import type { CaptionStyle, CreateOptions, DuplicateDraft, FashionStyle, FashionWearer, ModeKey, Preferences, VideoLanguage } from "@/types/api";
import { FASHION_STYLES, FASHION_TEXT_MAX } from "@/types/api";

/** A criação em andamento. Duas camadas (Missão 8):
 *  - cópia de trabalho no navegador, separada por conta (`cenara.criacao.<ref>`): sobrevive a recarregar a página;
 *  - rascunhos guardados no servidor (Meus vídeos → Rascunhos), só quando o cliente escolhe "Salvar como rascunho".
 *  Nenhuma das duas é pedido de produção: gerar exige a confirmação da última etapa. */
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
  /** quem veste (Moda): escolha explícita; "" = ainda não escolheu (não há padrão) */
  pessoa_moda: FashionWearer | "";
  texto_tela: string;
  pessoa: string;
  autorizacao_pessoa: boolean;
  /** de onde veio o produto (Missão 10): link importado, ou "demonstracao" (Produtos em alta); só para mostrar */
  origem: string;
  origem_nome: string;
  /** a foto de exemplo que veio da demonstração: enquanto `foto` for ela, o assistente pede a foto real */
  foto_demo: string;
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
  pessoa_moda: "",
  texto_tela: "",
  pessoa: "",
  autorizacao_pessoa: false,
  origem: "",
  origem_nome: "",
  foto_demo: "",
};

export interface WorkCopy {
  d: Draft;
  step: number;
  /** rascunho do servidor que está sendo editado ("" = criação nova) */
  draftId: string;
  /** o estado "sem mudanças" (vazio + preferências, rascunho como foi aberto, ou o que veio do Radar/Duplicar) */
  base: string;
}

const LEGACY = ["cenara.rascunho", "cenara.rascunho.etapa"] as const;
export const workKey = (ref: string) => `cenara.criacao.${ref}`;
export const snapshot = (d: Draft) => JSON.stringify(d);
export const clampStep = (n: unknown) => (Number.isInteger(n) && (n as number) >= 0 && (n as number) <= 2 ? (n as number) : 0);

/** Um rascunho vindo do servidor ou de outra tela: só os campos conhecidos, nada de valor estranho. */
export function asDraft(raw: unknown): Draft {
  const r = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
  const out: Record<string, unknown> = { ...EMPTY_DRAFT };
  for (const k of Object.keys(EMPTY_DRAFT) as (keyof Draft)[]) {
    if (k in r && typeof r[k] === typeof EMPTY_DRAFT[k]) out[k] = r[k];
  }
  if (out.pessoa_moda !== "mulher" && out.pessoa_moda !== "homem") out.pessoa_moda = "";
  return out as unknown as Draft;
}

export function loadWork(ref: string): WorkCopy | null {
  try {
    const raw = localStorage.getItem(workKey(ref));
    if (raw) {
      const w = JSON.parse(raw) as Partial<WorkCopy>;
      return { d: asDraft(w.d), step: clampStep(w.step), draftId: String(w.draftId ?? ""), base: String(w.base ?? snapshot(EMPTY_DRAFT)) };
    }
    // rascunho da versão anterior (sem dono): vira a cópia de trabalho da conta que abrir a criação, uma vez só
    const legado = localStorage.getItem(LEGACY[0]);
    if (legado) {
      const w: WorkCopy = { d: asDraft(JSON.parse(legado)), step: clampStep(Number(localStorage.getItem(LEGACY[1]) ?? 0)), draftId: "", base: snapshot(EMPTY_DRAFT) };
      LEGACY.forEach((k) => localStorage.removeItem(k));
      saveWork(ref, w);
      return w;
    }
  } catch {
    /* ignora: armazenamento indisponível ou corrompido */
  }
  return null;
}

export function saveWork(ref: string, w: WorkCopy) {
  try {
    localStorage.setItem(workKey(ref), JSON.stringify(w));
  } catch {
    /* ignora */
  }
}

export function clearWork(ref: string) {
  try {
    localStorage.removeItem(workKey(ref));
  } catch {
    /* ignora */
  }
}

/** Abrir a criação já preenchida (Radar, Duplicar): vai pelo estado da navegação, nunca pelo armazenamento. */
export interface StartState {
  start: Draft;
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
    pessoa_moda: r.pessoa_moda === "homem" || r.pessoa_moda === "mulher" ? r.pessoa_moda : "",
    texto_tela: r.texto_tela ?? "",
  };
}

export const isFashion = (m: Draft["mode"]) => m === "moda";

/** Moda sem voz: o vídeo é mudo e a única legenda é o texto na tela, se houver. */
/** Moda pronta para seguir: quem veste foi escolhido (pessoa fictícia) ou a foto da pessoa tem a autorização. */
export const fashionReady = (d: Draft) => (d.pessoa ? d.autorizacao_pessoa : !!d.pessoa_moda);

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
    } else if (d.pessoa_moda) r.pessoa_moda = d.pessoa_moda;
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
