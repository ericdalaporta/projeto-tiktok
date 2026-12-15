import { motion } from "motion/react";
import { Check, Hand, Mic, Package } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { ModeInfo, ModeKey } from "@/types/api";
import { cn } from "@/lib/utils";
import { ModeArt } from "./ModeArt";

export const MODE_ORDER: ModeKey[] = ["auto", "pov_unboxing", "pov_review", "ugc_review", "cinematico", "demonstracao"];

export function ModeCard({
  mode,
  info,
  selected,
  onSelect,
  compact = false,
}: {
  mode: ModeKey;
  info?: ModeInfo;
  selected?: boolean;
  onSelect?: () => void;
  compact?: boolean;
}) {
  const { t } = useTranslation();
  const bullets = t(`modes.${mode}.bullets`, { returnObjects: true }) as string[];
  const hands = info?.maos ?? (mode === "cinematico" ? "nenhuma" : mode === "auto" ? "automatico" : mode === "demonstracao" ? "lateral" : "pov");
  return (
    <motion.button
      type="button"
      role="radio"
      aria-checked={!!selected}
      onClick={onSelect}
      initial="rest"
      animate="rest"
      whileHover="hover"
      whileFocus="hover"
      data-mode={mode}
      className={cn(
        "group relative flex w-full flex-col overflow-hidden rounded-2xl border bg-surface text-left shadow-xs transition-[border-color,box-shadow] duration-200",
        "focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring",
        selected ? "border-brand shadow-md ring-1 ring-brand" : "border-border hover:border-border-strong hover:shadow-sm",
      )}
    >
      <div className={cn("relative w-full", compact ? "aspect-[4/3]" : "aspect-[4/3] min-[480px]:aspect-[9/11] xl:aspect-[5/4]")}>
        <ModeArt mode={mode} className="absolute inset-0" />
        {mode === "auto" && (
          <span className="absolute top-3 left-3 rounded-full bg-surface/90 px-2 py-0.5 text-2xs font-semibold text-foreground shadow-xs backdrop-blur">
            {t("modes.recommended")}
          </span>
        )}
        <span
          className={cn(
            "absolute top-3 right-3 grid size-6 place-items-center rounded-full border transition-all duration-200",
            selected ? "border-brand bg-brand text-brand-foreground" : "border-border-strong bg-surface/80 text-transparent",
          )}
          aria-hidden
        >
          <Check className="size-3.5" strokeWidth={3} />
        </span>
      </div>
      <div className="flex flex-1 flex-col gap-2 border-t border-border p-4">
        <div className="space-y-1">
          <p className="text-[15px] font-semibold tracking-tight">{t(`modes.${mode}.name`)}</p>
          <p className="text-[13px] leading-snug text-muted-foreground">{t(`modes.${mode}.short`)}</p>
        </div>
        {!compact && (
          <>
            <ul className="mt-1 space-y-1 text-[12.5px] text-muted-foreground">
              {bullets.map((b) => (
                <li key={b} className="flex gap-2">
                  <span className="mt-[7px] size-1 shrink-0 rounded-full bg-subtle-foreground" aria-hidden />
                  {b}
                </li>
              ))}
            </ul>
            <div className="mt-auto flex flex-wrap gap-1.5 pt-2">
              <span className="inline-flex items-center gap-1 rounded-full bg-surface-2 px-2 py-0.5 text-2xs font-medium text-muted-foreground">
                <Hand className="size-3" aria-hidden /> {t(`modes.hands.${hands}`)}
              </span>
              {info?.precisa_narracao && (
                <span className="inline-flex items-center gap-1 rounded-full bg-surface-2 px-2 py-0.5 text-2xs font-medium text-muted-foreground">
                  <Mic className="size-3" aria-hidden /> {t("modes.needsNarration")}
                </span>
              )}
              {mode === "pov_unboxing" && (
                <span className="inline-flex items-center gap-1 rounded-full bg-surface-2 px-2 py-0.5 text-2xs font-medium text-muted-foreground">
                  <Package className="size-3" aria-hidden /> {t("create.product.packaging")}
                </span>
              )}
            </div>
          </>
        )}
      </div>
    </motion.button>
  );
}

export function ModeGallery({
  value,
  onChange,
  formats,
}: {
  value: ModeKey;
  onChange: (m: ModeKey) => void;
  formats?: Partial<Record<ModeKey, ModeInfo>>;
}) {
  const { t } = useTranslation();
  return (
    <div role="radiogroup" aria-label={t("modes.title")} className="grid grid-cols-1 gap-4 min-[480px]:grid-cols-2 xl:grid-cols-3">
      {MODE_ORDER.map((m) => (
        <ModeCard key={m} mode={m} info={formats?.[m]} selected={value === m} onSelect={() => onChange(m)} />
      ))}
    </div>
  );
}
