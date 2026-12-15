import type { ModeKey } from "@/types/api";

/** Exemplos ilustrativos de cada modo: clipes de banco de imagens com licença comercial (docs/MIDIA_EXEMPLOS.md).
 *  Não são resultados do Cenara e a interface sempre diz isso. */
export function exampleMedia(mode: ModeKey): { video: string; poster: string } {
  const base = `${import.meta.env.BASE_URL}exemplos/${mode}`;
  return { video: `${base}.mp4`, poster: `${base}.jpg` };
}

/** Uma mídia por vez na página inteira: ao tocar uma, a anterior pausa (vídeos de exemplo e prévias de voz). */
let current: HTMLMediaElement | null = null;

export function playExclusive(el: HTMLMediaElement): Promise<boolean> {
  if (current && current !== el) {
    try {
      current.pause();
    } catch {
      /* ignora */
    }
  }
  current = el;
  return el.play().then(
    () => true,
    () => false,
  );
}

export function releaseMedia(el: HTMLMediaElement | null) {
  if (el && current === el) current = null;
}

export function prefersReducedMotion(): boolean {
  return globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
}
