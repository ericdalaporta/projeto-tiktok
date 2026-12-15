import type { ReactNode } from "react";
import { Mic, MicOff } from "lucide-react";
import type { CaptionStyle } from "@/types/api";
import { cn } from "@/lib/utils";

/** Aparência de cada estilo de legenda, fiel ao que a montagem desenha (criador.ESTILOS_LEGENDA). */
const STYLE: Record<CaptionStyle, { base: string; active?: string; activeIndex?: number; upper: boolean; box?: boolean }> = {
  padrao: { base: "font-extrabold text-white", active: "#FFF000", activeIndex: 1, upper: true },
  dinamica: { base: "font-black text-white", active: "#25F4EE", activeIndex: 1, upper: true },
  minima: { base: "font-medium text-white", upper: false },
  contraste: { base: "font-extrabold text-white", active: "#FFE500", activeIndex: 1, upper: true, box: true },
  destaque: { base: "font-extrabold text-white", active: "#FE2C55", activeIndex: 2, upper: true },
};

export function CaptionSample({ style, text, className }: { style: CaptionStyle; text: string; className?: string }) {
  const s = STYLE[style];
  const words = (s.upper ? text.toUpperCase() : text).split(" ");
  const outline =
    style === "minima"
      ? "0 1px 2px rgb(0 0 0 / .7)"
      : "-1.5px -1.5px 0 #000, 1.5px -1.5px 0 #000, -1.5px 1.5px 0 #000, 1.5px 1.5px 0 #000, 0 2px 4px rgb(0 0 0 / .5)";
  return (
    <span className={cn("inline-flex flex-wrap justify-center gap-x-[0.28em] leading-tight", className)}>
      {words.map((w, i) => (
        <span
          key={i}
          className={cn(s.base, s.box && "rounded-[3px] bg-black px-[0.22em]", style === "dinamica" && i === s.activeIndex && "scale-110")}
          style={{
            textShadow: s.box ? undefined : outline,
            color: i === s.activeIndex && s.active ? s.active : undefined,
            display: "inline-block",
          }}
        >
          {w}
        </span>
      ))}
    </span>
  );
}

/** Moldura 9:16 de celular. O conteúdo ocupa a tela inteira. */
export function PhoneFrame({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div
      className={cn(
        "relative aspect-[9/16] w-full overflow-hidden rounded-[28px] border-[5px] border-[#111113] bg-[#111113] shadow-lg dark:border-[#26262b]",
        className,
      )}
    >
      <div className="absolute top-2 left-1/2 z-10 h-[14px] w-[30%] -translate-x-1/2 rounded-full bg-black/80" aria-hidden />
      <div className="absolute inset-0 overflow-hidden rounded-[23px]">{children}</div>
    </div>
  );
}

/** Prévia ilustrativa (não é o vídeo): a foto enquadrada em 9:16, o modo e o estilo da legenda. */
export function CreationPreview({
  photo,
  modeName,
  captions,
  captionStyle,
  narration,
  sample,
  emptyLabel,
}: {
  photo: string;
  modeName: string;
  captions: boolean;
  captionStyle: CaptionStyle;
  narration: boolean;
  sample: string;
  emptyLabel: string;
}) {
  return (
    <PhoneFrame>
      {photo ? (
        <>
          <img src={photo} alt="" className="absolute inset-0 h-full w-full scale-110 object-cover opacity-60 blur-2xl" />
          <img src={photo} alt="" className="absolute inset-0 h-full w-full object-contain" />
        </>
      ) : (
        <div className="absolute inset-0 grid place-items-center bg-gradient-to-b from-[#232328] to-[#0f0f11] px-6 text-center text-xs text-white/60">
          {emptyLabel}
        </div>
      )}
      <div className="absolute inset-x-0 top-0 h-24 bg-gradient-to-b from-black/45 to-transparent" aria-hidden />
      <div className="absolute top-7 left-3 flex items-center gap-1.5">
        <span className="rounded-full bg-black/55 px-2 py-0.5 text-[10px] font-semibold text-white backdrop-blur">{modeName}</span>
        <span className="grid size-5 place-items-center rounded-full bg-black/55 text-white backdrop-blur" aria-hidden>
          {narration ? <Mic className="size-3" /> : <MicOff className="size-3" />}
        </span>
      </div>
      {captions && (
        <div className="absolute inset-x-3 bottom-[26%] text-center text-[15px]">
          <CaptionSample style={captionStyle} text={sample} />
        </div>
      )}
      <div className="absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-black/40 to-transparent" aria-hidden />
    </PhoneFrame>
  );
}
