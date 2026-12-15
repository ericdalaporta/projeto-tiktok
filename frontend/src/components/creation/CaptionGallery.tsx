import { Check } from "lucide-react";
import { useTranslation } from "react-i18next";
import { CaptionSample, CAPTION_SPECS, useCaptionTick } from "@/components/media/Phone";
import { CAPTION_STYLES, type CaptionStyle } from "@/types/api";
import { cn } from "@/lib/utils";

/** Os 15 estilos de legenda, cada um animado sobre a mesma imagem de fundo para comparar de verdade. */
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
  return (
    <div role="radiogroup" aria-label={t("create.voice.captionStyle")} className="grid grid-cols-3 gap-2 sm:grid-cols-4 lg:grid-cols-5">
      {CAPTION_STYLES.map((s) => {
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
              "group overflow-hidden rounded-xl border bg-[var(--card-surface)] shadow-[var(--shadow-card)] text-left transition-[border-color,box-shadow]",
              "focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring",
              sel ? "border-foreground ring-1 ring-foreground" : "border-border hover:border-border-strong",
            )}
          >
            <span className="relative block aspect-[4/5] overflow-hidden bg-[#2a2d32]">
              <img src={background} alt="" loading="lazy" className="absolute inset-0 h-full w-full object-cover opacity-80" />
              <span className="absolute inset-0 bg-gradient-to-t from-black/45 via-transparent to-black/10" aria-hidden />
              <span className={cn("absolute inset-x-2 flex justify-center", mid ? "top-1/2 -translate-y-1/2" : "bottom-[14%]")}>
                <CaptionSample style={s} text={sample} tick={tick} size={13} />
              </span>
              {sel && (
                <span className="absolute top-1.5 right-1.5 grid size-5 place-items-center rounded-full bg-foreground text-background" aria-hidden>
                  <Check className="size-3" strokeWidth={3} />
                </span>
              )}
            </span>
            <span className="block truncate px-2 py-1.5 text-[11.5px] font-medium">{t(`create.captionStyles.${s}`)}</span>
          </button>
        );
      })}
    </div>
  );
}
