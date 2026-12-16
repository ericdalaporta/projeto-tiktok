/** Copiar texto de verdade. "Copiado" só aparece quando a cópia funcionou: sem suporte ou sem permissão, a tela
 *  mostra o texto selecionado para o cliente copiar à mão (nunca um "copiado" falso). */
export type CopyResult = "copied" | "unsupported" | "denied";

function legacyCopy(text: string): boolean {
  if (typeof document === "undefined" || typeof document.execCommand !== "function") return false;
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.setAttribute("readonly", "");
  ta.style.position = "fixed";
  ta.style.top = "0";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  try {
    ta.select();
    return document.execCommand("copy") === true;
  } catch {
    return false;
  } finally {
    ta.remove();
  }
}

export async function copyText(text: string): Promise<CopyResult> {
  const clip = globalThis.navigator?.clipboard;
  let denied = false;
  if (clip && typeof clip.writeText === "function") {
    try {
      await clip.writeText(text);
      return "copied";
    } catch {
      denied = true; // sem permissão, página sem foco ou contexto inseguro: tenta o caminho antigo
    }
  }
  if (legacyCopy(text)) return "copied";
  return denied ? "denied" : "unsupported";
}
