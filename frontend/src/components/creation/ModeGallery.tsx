import { useEffect, useRef, useState } from "react";
import { Check, Play } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { ModeInfo, ModeKey } from "@/types/api";
import { exampleMedia, playExclusive, prefersReducedMotion, releaseMedia } from "@/lib/media";
import { cn } from "@/lib/utils";

export const MODE_ORDER: ModeKey[] = ["auto", "pov_unboxing", "pov_review", "ugc_review", "demonstracao", "cinematico", "moda"];

/** Clipe de exemplo de um modo: só carrega quando vai tocar, sem som, um por vez na página. */
export function ModeExample({
  mode,
  playing,
  className,
  label = true,
}: {
  mode: ModeKey;
  playing: boolean;
  className?: string;
  label?: boolean;
}) {
  const { t } = useTranslation();
  const ref = useRef<HTMLVideoElement>(null);
  const [loaded, setLoaded] = useState(false);
  const media = exampleMedia(mode);

  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    if (playing) {
      if (!loaded) setLoaded(true);
      else void playExclusive(v);
    } else {
      v.pause();
    }
  }, [playing, loaded]);

  useEffect(() => {
    const v = ref.current;
    return () => releaseMedia(v);
  }, []);

  return (
    <div className={cn("relative overflow-hidden bg-surface-3", className)}>
      <img src={media.poster} alt="" loading="lazy" decoding="async" className="absolute inset-0 h-full w-full object-cover" />
      <video
        ref={ref}
        src={loaded ? media.video : undefined}
        muted
        loop
        playsInline
        preload="none"
        aria-hidden
        onLoadedData={(e) => playing && void playExclusive(e.currentTarget)}
        className={cn("absolute inset-0 h-full w-full object-cover transition-opacity duration-300", playing && loaded ? "opacity-100" : "opacity-0")}
      />
      {label && (
        <span className="absolute bottom-2 left-2 rounded-md bg-black/55 px-1.5 py-0.5 text-[10px] font-medium text-white/90 backdrop-blur-sm">
          {t("modes.example")}
        </span>
      )}
    </div>
  );
}

export function ModeCard({
  mode,
  selected,
  onSelect,
  playing,
  onHover,
}: {
  mode: ModeKey;
  selected?: boolean;
  onSelect?: () => void;
  playing: boolean;
  onHover: (on: boolean) => void;
}) {
  const { t } = useTranslation();
  return (
    <button
      type="button"
      role="radio"
      aria-checked={!!selected}
      onClick={onSelect}
      onPointerEnter={(e) => e.pointerType === "mouse" && onHover(true)}
      onPointerLeave={(e) => e.pointerType === "mouse" && onHover(false)}
      onFocus={(e) => e.currentTarget.matches(":focus-visible") && onHover(true)}
      onBlur={() => onHover(false)}
      data-mode={mode}
      className={cn(
        "group relative flex w-full flex-col overflow-hidden rounded-xl border bg-[var(--card-surface)] shadow-[var(--shadow-card)] text-left transition-[border-color,box-shadow] duration-200",
        "focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring",
        selected ? "border-foreground shadow-sm ring-1 ring-foreground" : "border-[var(--card-border)] hover:border-[var(--card-border-hover)] hover:shadow-[var(--shadow-card-hover)]",
      )}
    >
      <ModeExample mode={mode} playing={playing} className="aspect-[4/3] w-full" />
      <span
        className={cn(
          "absolute top-2 right-2 grid size-5 place-items-center rounded-full border transition-all duration-200",
          selected ? "border-foreground bg-foreground text-background" : "border-white/70 bg-black/20 text-transparent",
        )}
        aria-hidden
      >
        <Check className="size-3" strokeWidth={3} />
      </span>
      {!playing && (
        <span
          className="absolute top-2 left-2 grid size-6 place-items-center rounded-full bg-black/45 text-white opacity-0 backdrop-blur-sm transition-opacity group-hover:opacity-100 [@media(pointer:coarse)]:opacity-100"
          aria-hidden
        >
          <Play className="ml-px size-3" />
        </span>
      )}
      <span className="flex flex-1 flex-col gap-0.5 px-3 py-2.5">
        <span className="text-[13.5px] font-semibold tracking-tight">{t(`modes.${mode}.name`)}</span>
        <span className="line-clamp-2 text-xs leading-snug text-muted-foreground">{t(`modes.${mode}.short`)}</span>
      </span>
    </button>
  );
}

/** Galeria de modos. Nenhum modo vem escolhido: o cliente decide (o servidor também recusa pedido sem modo). */
export function ModeGallery({
  value,
  onChange,
}: {
  value: ModeKey | "";
  onChange: (m: ModeKey) => void;
  formats?: Partial<Record<ModeKey, ModeInfo>>;
}) {
  const { t } = useTranslation();
  // o exemplo de um cartão toca só com o mouse em cima (ou foco pelo teclado); o do modo escolhido toca na prévia do
  // celular, que é independente dos cartões
  const [hover, setHover] = useState<ModeKey | "">("");
  const active = prefersReducedMotion() ? "" : hover;
  return (
    <div role="radiogroup" aria-label={t("modes.title")} className="grid grid-cols-2 gap-3 md:grid-cols-4">
      {MODE_ORDER.map((m) => (
        <ModeCard
          key={m}
          mode={m}
          selected={value === m}
          onSelect={() => onChange(m)}
          playing={active === m}
          onHover={(on) => setHover((h) => (on ? m : h === m ? "" : h))}
        />
      ))}
    </div>
  );
}
