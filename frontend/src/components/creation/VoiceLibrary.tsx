import { useEffect, useMemo, useRef, useState } from "react";
import { Check, Pause, Play, Search, Star } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Input } from "@/components/ui/input";
import type { Voice, VideoLanguage } from "@/types/api";
import { playExclusive, releaseMedia } from "@/lib/media";
import { cn } from "@/lib/utils";

type Gender = "all" | "feminina" | "masculina" | "neutra";
const FAVS = "cenara.vozes.favoritas";
const RECENT = "cenara.vozes.recentes";
const BARS = 36;
/** grade pela largura do CONTÊINER (não da janela): 1 coluna no painel estreito, 2 quando cabe, sem rolagem lateral */
const GRID = "grid grid-cols-1 gap-2 @xl:grid-cols-2";

function readList(k: string): string[] {
  try {
    const v = JSON.parse(localStorage.getItem(k) ?? "[]") as unknown;
    return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : [];
  } catch {
    return [];
  }
}
function writeList(k: string, v: string[]) {
  try {
    localStorage.setItem(k, JSON.stringify(v));
  } catch {
    /* ignora */
  }
}

/** Picos reais do áudio da prévia (Web Audio), calculados uma vez por voz. Sem Web Audio: linha neutra. */
const peaksCache = new Map<string, number[]>();
async function loadPeaks(url: string): Promise<number[] | null> {
  if (peaksCache.has(url)) return peaksCache.get(url)!;
  const AC = (globalThis as { AudioContext?: typeof AudioContext }).AudioContext;
  if (!AC) return null;
  try {
    const buf = await (await fetch(url, { credentials: "same-origin" })).arrayBuffer();
    const ctx = new AC();
    const audio = await ctx.decodeAudioData(buf);
    void ctx.close();
    const data = audio.getChannelData(0);
    const step = Math.max(1, Math.floor(data.length / BARS));
    const peaks: number[] = [];
    for (let b = 0; b < BARS; b++) {
      let m = 0;
      for (let i = b * step; i < Math.min(data.length, (b + 1) * step); i += 16) m = Math.max(m, Math.abs(data[i] ?? 0));
      peaks.push(m);
    }
    const top = Math.max(0.01, ...peaks);
    const out = peaks.map((p) => Math.max(0.08, p / top));
    peaksCache.set(url, out);
    return out;
  } catch {
    return null;
  }
}

function Waveform({ peaks, progress, active }: { peaks: number[] | null; progress: number; active: boolean }) {
  return (
    <span className="flex h-6 min-w-0 flex-1 items-center gap-[2px] overflow-hidden" aria-hidden>
      {Array.from({ length: BARS }, (_, i) => {
        const h = peaks ? peaks[i]! : 0.12;
        const done = active && i / BARS <= progress;
        return (
          <span
            key={i}
            className={cn("min-w-px max-w-[3px] flex-1 rounded-full transition-colors", done ? "bg-foreground" : "bg-border-strong")}
            style={{ height: `${Math.round(h * 100)}%` }}
          />
        );
      })}
    </span>
  );
}

/** Biblioteca de vozes: busca, gênero, categoria, favoritas e recentes; uma prévia por vez, com forma de onda real. */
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
  const [q, setQ] = useState("");
  const [gender, setGender] = useState<Gender>("all");
  const [cat, setCat] = useState("");
  const [onlyFavs, setOnlyFavs] = useState(false);
  const [favs, setFavs] = useState<string[]>(() => readList(FAVS));
  const [recent, setRecent] = useState<string[]>(() => readList(RECENT));
  const [playing, setPlaying] = useState("");
  const [progress, setProgress] = useState(0);
  const [peaks, setPeaks] = useState<Record<string, number[]>>({});
  const audio = useRef<HTMLAudioElement | null>(null);
  // "Todas as vozes" começa aberta só se a voz escolhida não estiver entre as principais (ela nunca some)
  const [showAll, setShowAll] = useState(() => !!value && !voices.find((v) => v.id === value)?.destaque);

  useEffect(() => {
    const a = new Audio();
    a.preload = "none";
    a.onended = () => {
      setPlaying("");
      setProgress(0);
    };
    a.onpause = () => setPlaying((p) => (a.ended || a.paused ? "" : p));
    a.ontimeupdate = () => setProgress(a.duration ? a.currentTime / a.duration : 0);
    audio.current = a;
    return () => {
      a.pause();
      releaseMedia(a);
      audio.current = null;
    };
  }, []);

  const eligible = useMemo(() => voices.filter((v) => !v.idiomas?.length || v.idiomas.includes(language)), [voices, language]);
  const categories = useMemo(() => [...new Set(eligible.flatMap((v) => v.categorias ?? []))], [eligible]);
  const genders = useMemo(() => new Set(eligible.map((v) => v.genero)), [eligible]);
  const catName = (c: string) => t(`create.voice.cat.${c}` as "create.voice.cat.natural", { defaultValue: c });
  const term = q.trim().toLocaleLowerCase();
  const shown = eligible.filter(
    (v) =>
      (gender === "all" || v.genero === gender) &&
      (!cat || v.categorias?.includes(cat)) &&
      (!onlyFavs || favs.includes(v.id)) &&
      (!term || `${v.nome} ${v.descricao} ${(v.categorias ?? []).map(catName).join(" ")}`.toLocaleLowerCase().includes(term)),
  );
  const filtering = !!term || gender !== "all" || !!cat || onlyFavs;
  const main = eligible.filter((v) => v.destaque);
  // com filtro ativo a busca vale para todas; sem filtro, principais primeiro e as demais sob "Todas as vozes"
  const curated = !filtering && main.length > 0 && main.length < eligible.length;
  const rest = curated ? eligible.filter((v) => !v.destaque) : [];
  const anyTest = (curated ? [...main, ...(showAll ? rest : [])] : shown).some((v) => v.previa_teste);
  const recentVoices = recent.map((id) => eligible.find((v) => v.id === id)).filter((v): v is Voice => !!v).slice(0, 4);

  function remember(id: string) {
    const next = [id, ...recent.filter((x) => x !== id)].slice(0, 6);
    setRecent(next);
    writeList(RECENT, next);
  }
  function pick(id: string) {
    onChange(id);
    remember(id);
  }
  function toggleFav(id: string) {
    const next = favs.includes(id) ? favs.filter((x) => x !== id) : [...favs, id];
    setFavs(next);
    writeList(FAVS, next);
  }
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
    setProgress(0);
    setPlaying(v.id);
    void playExclusive(a).then((ok) => {
      if (!ok) setPlaying("");
    });
    if (!peaks[v.id]) void loadPeaks(v.previa).then((p) => p && setPeaks((x) => ({ ...x, [v.id]: p })));
  }

  const genderOpts: [Gender, string][] = (
    [
      ["all", t("create.voice.filterAll")],
      ["feminina", t("create.voice.filterFemale")],
      ["masculina", t("create.voice.filterMale")],
      ["neutra", t("create.voice.filterNeutral")],
    ] as [Gender, string][]
  ).filter(([k]) => k === "all" || genders.has(k));

  function card(v: Voice) {
    const sel = value === v.id;
    const isPlaying = playing === v.id;
    const fav = favs.includes(v.id);
    return (
      <div
        key={v.id}
        data-voice={v.id}
        className={cn(
          "@container/voz flex min-w-0 flex-col gap-2 rounded-xl border bg-[var(--card-surface)] p-2.5 shadow-[var(--shadow-card)] transition-colors",
          sel ? "border-foreground ring-1 ring-foreground" : "border-border hover:border-border-strong",
        )}
      >
        <div className="flex min-w-0 items-center gap-2.5">
          <button
            type="button"
            onClick={() => toggle(v)}
            aria-label={isPlaying ? t("create.voice.stop") : t("create.voice.play", { name: v.nome })}
            aria-pressed={isPlaying}
            className={cn(
              "grid size-9 shrink-0 place-items-center rounded-full transition-colors [@media(pointer:coarse)]:size-10",
              isPlaying ? "bg-foreground text-background" : "bg-surface-2 text-foreground hover:bg-surface-3",
            )}
          >
            {isPlaying ? <Pause className="size-4" aria-hidden /> : <Play className="ml-0.5 size-4" aria-hidden />}
          </button>
          <button
            type="button"
            role="radio"
            aria-checked={sel}
            aria-label={t("create.voice.select", { name: v.nome })}
            onClick={() => pick(v.id)}
            className="flex min-w-0 flex-1 items-center gap-2 text-left"
          >
            <span className="min-w-0 flex-1">
              <span className="flex min-w-0 flex-wrap items-center gap-x-1.5">
                <span className="truncate text-[13.5px] font-semibold">{v.nome}</span>
                {v.previa_teste && (
                  <span className="shrink-0 rounded bg-warning-soft px-1.5 text-[10px] font-semibold text-warning">
                    {t("create.voice.testPreview")}
                  </span>
                )}
              </span>
              <span className="line-clamp-2 text-xs leading-snug text-muted-foreground" title={v.descricao}>
                {v.descricao}
              </span>
            </span>
            <span
              className={cn(
                "grid size-5 shrink-0 place-items-center rounded-full border",
                sel ? "border-foreground bg-foreground text-background" : "border-border-strong",
              )}
              aria-hidden
            >
              {sel && <Check className="size-3" strokeWidth={3} />}
            </span>
          </button>
          <button
            type="button"
            onClick={() => toggleFav(v.id)}
            aria-pressed={fav}
            aria-label={fav ? t("create.voice.unfavorite", { name: v.nome }) : t("create.voice.favorite", { name: v.nome })}
            className="grid size-8 shrink-0 place-items-center rounded-md text-muted-foreground hover:text-foreground [@media(pointer:coarse)]:size-10"
          >
            <Star className={cn("size-4", fav && "fill-current text-foreground")} aria-hidden />
          </button>
        </div>
        <div className="flex min-w-0 items-center gap-2 pl-0.5">
          <Waveform peaks={peaks[v.id] ?? null} progress={progress} active={isPlaying} />
          {(v.categorias ?? []).length > 0 && (
            <span className="hidden shrink-0 gap-1 @min-[19rem]/voz:flex">
              {(v.categorias ?? []).slice(0, 2).map((c) => (
                <span key={c} className="rounded-full bg-surface-2 px-2 py-0.5 text-[10.5px] whitespace-nowrap text-muted-foreground">
                  {catName(c)}
                </span>
              ))}
            </span>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="@container min-w-0 space-y-3" data-testid="voice-library">
      <div className="flex flex-col gap-2 @lg:flex-row @lg:items-center">
        <div className="relative min-w-0 flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={t("create.voice.search")}
            aria-label={t("create.voice.search")}
            className="h-9 pl-9"
          />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div role="tablist" aria-label={t("create.voice.gender")} className="inline-flex max-w-full flex-wrap rounded-lg bg-surface-2 p-0.5">
            {genderOpts.map(([k, label]) => (
              <button
                key={k}
                type="button"
                role="tab"
                aria-selected={gender === k}
                onClick={() => setGender(k)}
                className={cn(
                  "h-8 rounded-md px-2.5 text-xs font-medium text-muted-foreground transition-colors",
                  gender === k && "bg-surface text-foreground shadow-xs",
                )}
              >
                {label}
              </button>
            ))}
          </div>
          <button
            type="button"
            aria-pressed={onlyFavs}
            onClick={() => setOnlyFavs((x) => !x)}
            className={cn(
              "inline-flex h-9 items-center gap-1.5 rounded-lg border px-2.5 text-xs font-medium transition-colors",
              onlyFavs ? "border-foreground bg-foreground text-background" : "border-border text-muted-foreground hover:text-foreground",
            )}
          >
            <Star className={cn("size-3.5", onlyFavs && "fill-current")} aria-hidden /> {t("create.voice.favorites")}
          </button>
        </div>
      </div>

      {categories.length > 0 && (
        <div className="flex flex-wrap gap-1.5" role="group" aria-label={t("create.voice.categories")}>
          {["", ...categories].map((c) => (
            <button
              key={c || "todas"}
              type="button"
              aria-pressed={cat === c}
              onClick={() => setCat(c)}
              className={cn(
                "h-7 shrink-0 rounded-full border px-3 text-xs font-medium transition-colors",
                cat === c ? "border-foreground bg-foreground text-background" : "border-border text-muted-foreground hover:text-foreground",
              )}
            >
              {c ? catName(c) : t("create.voice.allCategories")}
            </button>
          ))}
        </div>
      )}

      {recentVoices.length > 0 && !term && !onlyFavs && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          <span className="text-muted-foreground">{t("create.voice.recent")}:</span>
          {recentVoices.map((v) => (
            <button
              key={v.id}
              type="button"
              aria-pressed={value === v.id}
              onClick={() => pick(v.id)}
              className={cn(
                "h-7 rounded-full bg-surface-2 px-2.5 font-medium transition-colors hover:bg-surface-3",
                value === v.id && "bg-foreground text-background hover:bg-foreground",
              )}
            >
              {v.nome}
            </button>
          ))}
        </div>
      )}

      {language !== "pt-BR" && <p className="text-2xs text-muted-foreground">{t("create.voice.previewNote")}</p>}

      {anyTest && <p className="text-2xs text-warning">{t("create.voice.testPreviewNote")}</p>}

      {shown.length === 0 ? (
        <p className="rounded-xl border border-dashed border-border-strong p-4 text-center text-[13px] text-muted-foreground">
          {eligible.length === 0 && voices.length > 0 ? t("create.voice.noVoicesLanguage") : voices.length === 0 ? t("create.voice.noVoices") : t("create.voice.noMatch")}
        </p>
      ) : (
        <div role="radiogroup" aria-label={t("create.voice.library")} className="min-w-0 space-y-3">
          {curated ? (
            <>
              <section aria-label={t("create.voice.main")} data-testid="voice-main">
                <h4 className="mb-1.5 text-xs font-semibold text-muted-foreground">{t("create.voice.main")}</h4>
                <div className={GRID}>{main.map(card)}</div>
              </section>
              <button
                type="button"
                aria-expanded={showAll}
                onClick={() => setShowAll((x) => !x)}
                className="inline-flex h-9 items-center rounded-lg border border-border px-3 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
              >
                {showAll ? t("create.voice.hideAll") : t("create.voice.allVoices", { count: eligible.length })}
              </button>
              {showAll && (
                <section aria-label={t("create.voice.allVoices", { count: eligible.length })} data-testid="voice-all">
                  <div className={GRID}>{rest.map(card)}</div>
                </section>
              )}
            </>
          ) : (
            <div className={GRID}>{shown.map(card)}</div>
          )}
        </div>
      )}
      <p className="text-2xs text-subtle-foreground">{t("create.voice.count", { count: eligible.length })}</p>
    </div>
  );
}
