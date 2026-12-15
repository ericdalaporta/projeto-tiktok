import { useEffect, useRef, useState } from "react";
import { Check, Pause, Play } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { Voice, VideoLanguage } from "@/types/api";
import { cn } from "@/lib/utils";

type Filter = "all" | "feminina" | "masculina";

/** Biblioteca de vozes: um só <audio> reaproveitado para as prévias, filtro por gênero e seleção clara. */
export function VoiceLibrary({
  voices,
  value,
  onChange,
  language,
}: {
  voices: Voice[];
  value: string;
  onChange: (id: string) => void;
  language: VideoLanguage;
}) {
  const { t } = useTranslation();
  const [filter, setFilter] = useState<Filter>("all");
  const [playing, setPlaying] = useState("");
  const audio = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    const a = new Audio();
    a.preload = "none";
    a.onended = () => setPlaying("");
    a.onpause = () => setPlaying((p) => (a.ended || a.paused ? "" : p));
    audio.current = a;
    return () => {
      a.pause();
      audio.current = null;
    };
  }, []);

  const eligible = voices.filter((v) => !v.idiomas?.length || v.idiomas.includes(language));
  const shown = eligible.filter((v) => filter === "all" || v.genero === filter);

  function toggle(v: Voice) {
    const a = audio.current;
    if (!a) return;
    if (playing === v.id) {
      a.pause();
      setPlaying("");
      return;
    }
    a.pause();
    a.src = v.previa;
    a.currentTime = 0;
    setPlaying(v.id);
    a.play().catch(() => setPlaying(""));
  }

  const filters: [Filter, string][] = [
    ["all", t("create.voice.filterAll")],
    ["feminina", t("create.voice.filterFemale")],
    ["masculina", t("create.voice.filterMale")],
  ];

  return (
    <div className="space-y-3" data-testid="voice-library">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div role="tablist" aria-label={t("create.voice.library")} className="inline-flex rounded-lg bg-surface-2 p-0.5">
          {filters.map(([k, label]) => (
            <button
              key={k}
              type="button"
              role="tab"
              aria-selected={filter === k}
              onClick={() => setFilter(k)}
              className={cn(
                "h-7 rounded-md px-3 text-xs font-medium text-muted-foreground transition-colors",
                filter === k && "bg-surface text-foreground shadow-xs",
              )}
            >
              {label}
            </button>
          ))}
        </div>
        {language !== "pt-BR" && <p className="text-2xs text-muted-foreground">{t("create.voice.previewNote")}</p>}
      </div>
      {shown.length === 0 ? (
        <p className="rounded-xl border border-dashed border-border-strong p-4 text-center text-[13px] text-muted-foreground">
          {eligible.length === 0 && voices.length > 0 ? t("create.voice.noVoicesLanguage") : t("create.voice.noVoices")}
        </p>
      ) : (
        <div role="radiogroup" aria-label={t("create.voice.library")} className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {shown.map((v) => {
            const sel = value === v.id;
            const isPlaying = playing === v.id;
            return (
              <div
                key={v.id}
                data-voice={v.id}
                className={cn(
                  "flex items-center gap-3 rounded-xl border bg-surface p-2.5 pr-3 transition-colors",
                  sel ? "border-brand ring-1 ring-brand" : "border-border hover:border-border-strong",
                )}
              >
                <button
                  type="button"
                  onClick={() => toggle(v)}
                  aria-label={isPlaying ? t("create.voice.stop") : t("create.voice.play", { name: v.nome })}
                  aria-pressed={isPlaying}
                  className={cn(
                    "relative grid size-10 shrink-0 place-items-center rounded-full transition-colors",
                    isPlaying ? "bg-brand text-brand-foreground" : "bg-surface-2 text-foreground hover:bg-surface-3",
                  )}
                >
                  {isPlaying ? <Pause className="size-4" aria-hidden /> : <Play className="ml-0.5 size-4" aria-hidden />}
                  {isPlaying && <span className="absolute inset-0 animate-ping rounded-full bg-brand/30" aria-hidden />}
                </button>
                <button
                  type="button"
                  role="radio"
                  aria-checked={sel}
                  aria-label={t("create.voice.select", { name: v.nome })}
                  onClick={() => onChange(v.id)}
                  className="flex min-w-0 flex-1 items-center gap-2 text-left"
                >
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center gap-1.5">
                      <span className="truncate text-[13.5px] font-semibold">{v.nome}</span>
                      {v.previa_teste && (
                        <span className="shrink-0 rounded bg-warning-soft px-1.5 text-[10px] font-semibold text-warning">
                          {t("create.voice.testPreview")}
                        </span>
                      )}
                    </span>
                    <span className="block truncate text-xs text-muted-foreground">{v.descricao}</span>
                  </span>
                  <span
                    className={cn(
                      "grid size-5 shrink-0 place-items-center rounded-full border",
                      sel ? "border-brand bg-brand text-brand-foreground" : "border-border-strong",
                    )}
                    aria-hidden
                  >
                    {sel && <Check className="size-3" strokeWidth={3} />}
                  </span>
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
