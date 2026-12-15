import { describe, expect, it } from "vitest";
import { toRequest, type Draft } from "@/features/create/CreatePage";
import en from "@/i18n/locales/en";
import es from "@/i18n/locales/es";
import ptBR from "@/i18n/locales/pt-BR";
import { ApiError, api, newKey } from "@/services/api";
import { mockApi } from "../utils";

const base: Draft = {
  mode: "pov_review",
  foto: "/files/p.png",
  embalagem: "/files/e.png",
  nome: " Garrafa ",
  preco: "",
  caracteristicas: "",
  info: "",
  narracao: true,
  voz: "julia",
  legendas: true,
  estilo_legenda: "dinamica",
  idioma: "en",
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
    for (const k of ["recorte", "ambiente", "audio", "proporcao"]) expect(r).not.toHaveProperty(k);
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
