import { CAPTION_INITIAL, visibleCaptionStyles } from "@/components/creation/CaptionGallery";
import { describe, expect, it } from "vitest";
import { EMPTY_DRAFT, asDraft, fashionReady, fromDuplicate, toRequest, withPreferences, type Draft } from "@/features/create/draft";
import { CAPTION_STYLES, type ModeKey } from "@/types/api";
import en from "@/i18n/locales/en";
import es from "@/i18n/locales/es";
import ptBR from "@/i18n/locales/pt-BR";
import { ApiError, api, newKey } from "@/services/api";
import { formatPrice } from "@/lib/format";
import { mockApi, setLanguage } from "../utils";

const base: Draft & { mode: ModeKey } = {
  mode: "pov_review",
  foto: "/files/p.png",
  embalagem: "/files/e.png",
  referencia: "",
  nome: " Garrafa ",
  preco: "",
  caracteristicas: "",
  info: "",
  narracao: true,
  voz: "julia",
  legendas: true,
  estilo_legenda: "dinamica",
  idioma: "en",
  estilo_moda: "espelho",
  pessoa_moda: "",
  texto_tela: "",
  pessoa: "",
  autorizacao_pessoa: false,
  origem: "https://loja.com.br/garrafa",
  origem_nome: "loja.com.br",
  foto_demo: "",
};

function keysOf(o: unknown, prefix = ""): string[] {
  if (Array.isArray(o)) return [prefix + "[]"];
  if (o && typeof o === "object")
    return Object.entries(o).flatMap(([k, v]) => keysOf(v, prefix ? `${prefix}.${k}` : k));
  return [prefix];
}

describe("pedido de criação", () => {
  it("leva exatamente as escolhas do cliente, sem recorte, ambiente ou som de fundo", () => {
    const r = toRequest(base);
    expect(r).toEqual({
      foto: "/files/p.png",
      formato: "pov_review",
      narracao: true,
      voz: "julia",
      legendas: true,
      estilo_legenda: "dinamica",
      idioma: "en",
      nome: "Garrafa",
    });
    // a origem do produto (link importado ou exemplo) fica no rascunho; nunca vai para o pedido de geração
    for (const k of ["recorte", "ambiente", "audio", "proporcao", "origem", "origem_nome", "foto_demo"]) expect(r).not.toHaveProperty(k);
  });

  it("narração desligada não manda voz", () => {
    const r = toRequest({ ...base, narracao: false });
    expect(r.narracao).toBe(false);
    expect(r).not.toHaveProperty("voz");
  });

  it("UGC Review sempre vai com narração", () => {
    expect(toRequest({ ...base, mode: "ugc_review", narracao: false }).narracao).toBe(true);
  });

  it("a foto da embalagem só vai no unboxing ou no automático", () => {
    expect(toRequest({ ...base, mode: "pov_unboxing" }).embalagem).toBe("/files/e.png");
    expect(toRequest({ ...base, mode: "auto" }).embalagem).toBe("/files/e.png");
    expect(toRequest({ ...base, mode: "cinematico" })).not.toHaveProperty("embalagem");
  });

  it("legendas desligadas continuam explícitas no pedido", () => {
    expect(toRequest({ ...base, legendas: false }).legendas).toBe(false);
  });

  it("Moda: sem voz e sem embalagem; legendas só com texto na tela; quem veste só sem foto de pessoa", () => {
    const r = toRequest({ ...base, mode: "moda", texto_tela: "  Vestido   midi  ", estilo_moda: "lookbook", pessoa_moda: "homem" });
    expect(r).toMatchObject({ formato: "moda", narracao: false, legendas: true, texto_tela: "Vestido midi", estilo_moda: "lookbook", pessoa_moda: "homem" });
    expect(r).not.toHaveProperty("voz");
    expect(r).not.toHaveProperty("embalagem");
    expect(r).not.toHaveProperty("pessoa");
    expect(toRequest({ ...base, mode: "moda" }).legendas).toBe(false);
    const p = toRequest({ ...base, mode: "moda", pessoa: "/files/pessoa.png", autorizacao_pessoa: true });
    expect(p).toMatchObject({ pessoa: "/files/pessoa.png", autorizacao_pessoa: true });
    expect(p).not.toHaveProperty("pessoa_moda");
    expect(toRequest({ ...base, mode: "moda", texto_tela: "x".repeat(200) }).texto_tela).toHaveLength(90);
  });

  it("Moda: quem veste é escolha explícita (sem padrão), e o rascunho não inventa valor", () => {
    const d = { ...base, mode: "moda" as const };
    expect(fashionReady(d)).toBe(false);
    expect(toRequest(d)).not.toHaveProperty("pessoa_moda");                  // o servidor recusa: nada de "mulher" silencioso
    expect(fashionReady({ ...d, pessoa_moda: "mulher" })).toBe(true);
    expect(fashionReady({ ...d, pessoa: "/files/p.png" })).toBe(false);       // foto sem autorização
    expect(fashionReady({ ...d, pessoa: "/files/p.png", autorizacao_pessoa: true })).toBe(true);
    expect(asDraft({ mode: "moda", pessoa_moda: "crianca" }).pessoa_moda).toBe("");
    expect(asDraft({ mode: "moda" }).pessoa_moda).toBe("");
  });

  it("a foto de uma pessoa nunca vai fora da Moda", () => {
    expect(toRequest({ ...base, pessoa: "/files/pessoa.png", autorizacao_pessoa: true })).not.toHaveProperty("pessoa");
  });

  it("a foto de referência extra vai em qualquer modo", () => {
    expect(toRequest({ ...base, mode: "cinematico", referencia: "/files/r.png" }).referencia).toBe("/files/r.png");
    expect(toRequest(base)).not.toHaveProperty("referencia");
  });
});

describe("rascunho", () => {
  it("nenhum modo vem escolhido", () => {
    expect(EMPTY_DRAFT.mode).toBe("");
  });
  it("preferências criativas preenchem só o que dizem", () => {
    const d = withPreferences(EMPTY_DRAFT, { idioma: "es", estilo_legenda: "karaoke" });
    expect(d).toMatchObject({ idioma: "es", estilo_legenda: "karaoke", narracao: true, voz: "", mode: "" });
  });
  it("duplicar traz as mesmas escolhas e fotos", () => {
    const d = fromDuplicate({
      foto: "/f.png", embalagem: "/e.png", referencia: "/r.png", formato: "pov_unboxing", narracao: false, voz: "",
      legendas: true, estilo_legenda: "marca", idioma: "en", nome: "Garrafa", preco: "", info: "alça",
    });
    expect(d).toMatchObject({ mode: "pov_unboxing", foto: "/f.png", embalagem: "/e.png", referencia: "/r.png", narracao: false, estilo_legenda: "marca", idioma: "en", nome: "Garrafa", info: "alça" });
  });
});

describe("dicionários", () => {
  it("inglês e espanhol têm todas as chaves do português", () => {
    const pt = keysOf(ptBR).sort();
    expect(keysOf(en).sort()).toEqual(pt);
    expect(keysOf(es).sort()).toEqual(pt);
  });
  it("nenhum texto vazio", () => {
    for (const d of [ptBR, en, es]) {
      const vals = JSON.stringify(d).match(/":""/g);
      expect(vals).toBeNull();
    }
  });
});

describe("cliente da API", () => {
  it("transforma a recusa do servidor em ApiError com a frase simples", async () => {
    mockApi({ "GET /conta": { __status: 402, message: "Escolha um plano." } });
    await expect(api.account()).rejects.toMatchObject({ status: 402, message: "Escolha um plano." });
  });
  it("sem servidor vira ApiError status 0", async () => {
    globalThis.fetch = () => Promise.reject(new TypeError("Failed to fetch"));
    await expect(api.ads()).rejects.toBeInstanceOf(ApiError);
  });
  it("cada clique tem uma chave aceita pelo servidor", () => {
    const k = newKey("criar");
    expect(k).toMatch(/^[\w-]{8,80}$/);
    expect(newKey("criar")).not.toBe(k);
  });
});

describe("preço", () => {
  it("número cru vira reais; texto pronto passa igual", async () => {
    await setLanguage("pt-BR");
    expect(formatPrice("59.90").replace(/\s/g, " ")).toBe("R$ 59,90");
    expect(formatPrice("R$ 97,00")).toBe("R$ 97,00");
  });
});

describe("galeria de legendas compacta (Missão 9)", () => {
  it("recolhida mostra 6 e o estilo escolhido nunca some; aberta mostra os 15", () => {
    expect(visibleCaptionStyles("padrao", false)).toEqual(CAPTION_STYLES.slice(0, CAPTION_INITIAL));
    const last = CAPTION_STYLES[CAPTION_STYLES.length - 1]!;
    const v = visibleCaptionStyles(last, false);
    expect(v).toHaveLength(CAPTION_INITIAL);
    expect(v).toContain(last);
    expect(visibleCaptionStyles("padrao", true)).toHaveLength(15);
  });
});
