import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import type { CaptionStyle } from "@/types/api";
import { prefersReducedMotion } from "@/lib/media";
import { cn } from "@/lib/utils";

/** Fonte das prévias: a mesma Poppins (OFL) que a montagem usa no arquivo final, servida pelo app em /app/fontes. */
export const CAPTION_FONT = '"Poppins Legenda", "Inter Variable", ui-sans-serif, system-ui, sans-serif';

type Mode = "bloco" | "ativa" | "chave" | "uma" | "karaoke" | "revelar" | "marca";
interface Spec {
  mode: Mode;
  weight: number;
  upper: boolean;
  /** cor da palavra falada (modo "ativa") ou da palavra-chave */
  active?: string;
  outline?: "fino" | "medio" | "grosso" | "nenhum";
  shadow?: boolean;
  box?: "preta" | "translucida";
  pop?: boolean;
  scale: number;
  tracking?: string;
  align?: "centro" | "esquerda";
  position?: "baixo" | "meio";
  rotate?: number;
  fade?: boolean;
}

/** Desenho e ritmo de cada estilo, fiéis a criador.ESTILOS_LEGENDA (cores convertidas de &HBBGGRR&). */
export const CAPTION_SPECS: Record<CaptionStyle, Spec> = {
  padrao: { mode: "ativa", weight: 800, upper: true, active: "#FFF000", outline: "medio", shadow: true, scale: 1 },
  dinamica: { mode: "ativa", weight: 800, upper: true, active: "#25F4EE", outline: "medio", pop: true, scale: 1.04 },
  minima: { mode: "bloco", weight: 400, upper: false, outline: "fino", shadow: true, scale: 0.72 },
  contraste: { mode: "ativa", weight: 800, upper: true, active: "#FFE500", box: "preta", scale: 0.92 },
  destaque: { mode: "chave", weight: 800, upper: true, active: "#FE2C55", outline: "medio", shadow: true, scale: 0.98 },
  palavra: { mode: "uma", weight: 800, upper: true, outline: "grosso", shadow: true, pop: true, scale: 1.25 },
  karaoke: { mode: "karaoke", weight: 800, upper: true, active: "#FFD928", outline: "medio", shadow: true, scale: 0.96 },
  revelar: { mode: "revelar", weight: 800, upper: true, outline: "medio", shadow: true, scale: 0.96 },
  editorial: { mode: "bloco", weight: 600, upper: false, outline: "nenhum", shadow: true, scale: 0.74, align: "esquerda", fade: true },
  cinematico: { mode: "bloco", weight: 600, upper: true, outline: "nenhum", shadow: true, scale: 0.58, tracking: "0.16em", fade: true },
  contorno: { mode: "bloco", weight: 800, upper: false, outline: "grosso", scale: 1.02 },
  central: { mode: "bloco", weight: 800, upper: true, outline: "medio", shadow: true, scale: 1.14, position: "meio", pop: true },
  marca: { mode: "marca", weight: 800, upper: true, active: "#FFD928", scale: 0.92 },
  classico: { mode: "bloco", weight: 600, upper: false, box: "translucida", scale: 0.66 },
  impacto: { mode: "bloco", weight: 800, upper: true, outline: "grosso", shadow: true, scale: 1.3, rotate: 3, pop: true },
};

const OUTLINE: Record<NonNullable<Spec["outline"]>, string> = {
  nenhum: "",
  fino: "0 0 1px #000, 0 1px 1px rgb(0 0 0 / .8)",
  medio: "-1.5px -1.5px 0 #000, 1.5px -1.5px 0 #000, -1.5px 1.5px 0 #000, 1.5px 1.5px 0 #000",
  grosso:
    "-2px -2px 0 #000, 2px -2px 0 #000, -2px 2px 0 #000, 2px 2px 0 #000, 0 2px 0 #000, 0 -2px 0 #000, 2px 0 0 #000, -2px 0 0 #000",
};

/** Um relógio compartilhado para animar a palavra falada; parado se a pessoa pede menos movimento. */
export function useCaptionTick(ms = 520, enabled = true): number {
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!enabled || prefersReducedMotion()) return;
    const id = setInterval(() => setTick((n) => n + 1), ms);
    return () => clearInterval(id);
  }, [ms, enabled]);
  return tick;
}

function keyword(words: string[]): number {
  let best = 0;
  words.forEach((w, i) => {
    if (w.length > (words[best]?.length ?? 0)) best = i;
  });
  return best;
}

export function CaptionSample({
  style,
  text,
  tick = 1,
  className,
  size = 15,
}: {
  style: CaptionStyle;
  text: string;
  tick?: number;
  className?: string;
  size?: number;
}) {
  const s = CAPTION_SPECS[style];
  const words = (s.upper ? text.toUpperCase() : text).split(/\s+/).filter(Boolean);
  const n = words.length;
  const at = tick % (n + 1); // uma pausa no fim de cada volta
  const cur = Math.min(at, n - 1);
  const shadow = [OUTLINE[s.outline ?? "nenhum"], s.shadow ? "0 2px 6px rgb(0 0 0 / .45)" : ""].filter(Boolean).join(", ");
  const base: CSSProperties = {
    fontFamily: CAPTION_FONT,
    fontWeight: s.weight,
    fontSize: size * s.scale,
    letterSpacing: s.tracking,
    color: "#fff",
    textShadow: shadow || undefined,
    lineHeight: 1.15,
  };
  const shown = s.mode === "uma" ? [words[cur] ?? ""] : words;
  return (
    <span
      className={cn(
        "inline-flex max-w-full flex-wrap gap-x-[0.28em] gap-y-[0.1em]",
        s.align === "esquerda" ? "justify-start text-left" : "justify-center text-center",
        className,
      )}
      style={{
        transform: s.rotate ? `rotate(${s.rotate}deg)` : undefined,
        ...(s.box === "translucida" ? { background: "rgb(0 0 0 / .55)", padding: "0.15em 0.45em", borderRadius: 4 } : {}),
      }}
      data-caption-style={style}
    >
      {shown.map((w, i) => {
        const idx = s.mode === "uma" ? cur : i;
        const spoken = idx === cur && at < n;
        const st: CSSProperties = { ...base, display: "inline-block", transition: "color 120ms, transform 120ms, opacity 160ms" };
        if (s.box === "preta") Object.assign(st, { background: "#000", padding: "0 0.22em", borderRadius: 3 });
        if (s.mode === "ativa" && spoken) st.color = s.active;
        if (s.mode === "chave" && idx === keyword(words)) st.color = s.active;
        if (s.mode === "karaoke" && idx <= cur && at < n) st.color = s.active;
        if (s.mode === "revelar") st.opacity = idx <= cur || at >= n ? 1 : 0;
        if (s.mode === "marca") {
          st.textShadow = spoken ? "none" : "0 1px 3px rgb(0 0 0 / .6)";
          if (spoken) Object.assign(st, { background: s.active, color: "#101010", padding: "0 0.22em", borderRadius: 3 });
        }
        if (s.pop && spoken) st.transform = "scale(1.1)";
        if (s.mode === "uma") st.animation = "cap-pop 520ms ease-out";
        return (
          <span key={s.mode === "uma" ? `${w}-${tick}` : i} style={st}>
            {w}
          </span>
        );
      })}
    </span>
  );
}

/** Moldura 9:16 de celular. O conteúdo ocupa a tela inteira. */
export function PhoneFrame({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div
      className={cn(
        "relative aspect-[9/16] w-full overflow-hidden rounded-[26px] border-[5px] border-[#16181b] bg-[#16181b] shadow-lg dark:border-[#2a2d32]",
        className,
      )}
    >
      <div className="absolute inset-0 overflow-hidden rounded-[21px]">{children}</div>
    </div>
  );
}
