/** Missão 10, fase D: nenhum texto do cliente depende do carrinho laranja da TikTok Shop, em nenhum idioma.
 *  A única exceção é o aviso que explica o limite dos vídeos antigos (share.cartWarning). */
import { describe, expect, it } from "vitest";
import en from "@/i18n/locales/en";
import es from "@/i18n/locales/es";
import ptBR from "@/i18n/locales/pt-BR";

type Tree = { [k: string]: string | Tree };

function flatten(tree: Tree, prefix = ""): [string, string][] {
  return Object.entries(tree).flatMap(([k, v]) =>
    typeof v === "string" ? [[`${prefix}${k}`, v] as [string, string]] : flatten(v, `${prefix}${k}.`),
  );
}

// "cart" como palavra (não "cartão"), carrinho, carrito, a loja do TikTok e as chamadas para fora do vídeo
const CART = /(^|[^\p{L}])(cart|carts|carrinho|carrinhos|carrito|carritos)([^\p{L}]|$)|tiktok\s?shop|#tiktokshop|link (na|in|en) (la )?bio/iu;
const ALLOWED = new Set(["share.cartWarning"]);

describe("textos do cliente sem carrinho laranja", () => {
  for (const [lang, tree] of Object.entries({ "pt-BR": ptBR, en, es })) {
    it(`${lang}: nenhuma chave fora do aviso cita carrinho, TikTok Shop ou link na bio`, () => {
      const all = flatten(tree as unknown as Tree);
      expect(all.length).toBeGreaterThan(300);
      const hits = all.filter(([k, v]) => !ALLOWED.has(k) && CART.test(v));
      expect(hits).toEqual([]);
      // o aviso existe e explica o limite, sem sugerir refazer pago
      const warning = all.find(([k]) => k === "share.cartWarning")?.[1] ?? "";
      expect(warning).toMatch(CART);
      expect(warning).not.toMatch(/refaz|refazer|regenerate|regenerar|crédito|credit/i);
    });
  }

  it("o detector pega o que deve e não confunde cartão com carrinho", () => {
    expect(CART.test("Pagamento sem cartão")).toBe(false);
    expect(CART.test("Confira no carrinho")).toBe(true);
    expect(CART.test("Check the cart")).toBe(true);
    expect(CART.test("#tiktokshop #achadinhos")).toBe(true);
  });
});
