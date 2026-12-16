import { useState } from "react";
import { Check, ChevronDown } from "lucide-react";
import { useTranslation } from "react-i18next";
import {
  CaptionSample,
  CAPTION_SPECS,
  useCaptionTick,
} from "@/components/media/Phone";
import { CAPTION_STYLES, type CaptionStyle } from "@/types/api";
import { cn } from "@/lib/utils";

/** Quantos estilos aparecem antes de "Ver todos os estilos". */
export const CAPTION_INITIAL = 6;

/** Estilos visíveis com a galeria recolhida: os primeiros, e o escolhido nunca some (entra no lugar do último). */
export function visibleCaptionStyles(
  value: CaptionStyle,
  expanded: boolean,
): readonly CaptionStyle[] {
  if (expanded) return CAPTION_STYLES;
  const first = CAPTION_STYLES.slice(0, CAPTION_INITIAL);
  return first.includes(value)
    ? first
    : [...first.slice(0, CAPTION_INITIAL - 1), value];
}

/** Os 15 estilos de legenda em ladrilhos compactos, cada um animado sobre a mesma imagem para comparar de verdade.
 *  Recolhida mostra 6; o telefone de prévia ao lado demonstra o estilo escolhido em tamanho real. */
export function CaptionGallery({
  value,
  onChange,
  sample,
  background,
}: {
  value: CaptionStyle;
  onChange: (s: CaptionStyle) => void;
  sample: string;
  background: string;
}) {
  const { t } = useTranslation();
  const tick = useCaptionTick();
  const [expanded, setExpanded] = useState(false);
  const shown = visibleCaptionStyles(value, expanded);
  return (
    <div className="@container min-w-0 space-y-2">
      <div
        role="radiogroup"
        aria-label={t("create.voice.captionStyle")}
        id="caption-styles"
        className="grid grid-cols-2 gap-2 @xs:grid-cols-3 @2xl:grid-cols-6"
      >
        {shown.map((s) => {
          const sel = value === s;
          const mid = CAPTION_SPECS[s].position === "meio";
          return (
            <button
              key={s}
              type="button"
              role="radio"
              aria-checked={sel}
              aria-label={t(`create.captionStyles.${s}`)}
              data-caption={s}
              onClick={() => onChange(s)}
              className={cn(
                "group min-w-0 overflow-hidden rounded-lg border bg-[var(--card-surface)] text-left shadow-[var(--shadow-card)] transition-[border-color,box-shadow]",
                "focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring",
                sel
                  ? "border-foreground ring-1 ring-foreground"
                  : "border-border hover:border-border-strong",
              )}
            >
              <span className="relative block h-16 overflow-hidden bg-[#2a2d32]">
                <img
                  src={background}
                  alt=""
                  loading="lazy"
                  className="absolute inset-0 h-full w-full object-cover opacity-80"
                />
                <span
                  className="absolute inset-0 bg-gradient-to-t from-black/45 via-transparent to-black/10"
                  aria-hidden
                />
                <span
                  className={cn(
                    "absolute inset-x-1.5 flex justify-center",
                    mid ? "top-1/2 -translate-y-1/2" : "bottom-1.5",
                  )}
                >
                  <CaptionSample
                    style={s}
                    text={sample}
                    tick={tick}
                    size={11}
                  />
                </span>
                {sel && (
                  <span
                    className="absolute top-1 right-1 grid size-4 place-items-center rounded-full bg-foreground text-background"
                    aria-hidden
                  >
                    <Check className="size-2.5" strokeWidth={3} />
                  </span>
                )}
              </span>
              <span className="line-clamp-2 px-2 py-1 text-[11.5px] leading-tight font-medium break-words">
                {t(`create.captionStyles.${s}`)}
              </span>
            </button>
          );
        })}
      </div>
      <button
        type="button"
        aria-expanded={expanded}
        aria-controls="caption-styles"
        onClick={() => setExpanded((x) => !x)}
        className="inline-flex h-9 items-center gap-1 rounded-lg px-2 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
      >
        {expanded
          ? t("create.voice.fewerStyles")
          : t("create.voice.allStyles", { count: CAPTION_STYLES.length })}
        <ChevronDown
          className={cn(
            "size-3.5 transition-transform",
            expanded && "rotate-180",
          )}
          aria-hidden
        />
      </button>
    </div>
  );
}
