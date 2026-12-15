import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { ArrowLeft, ArrowRight, Check, Crop, Info, Loader2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { ModeGallery } from "@/components/creation/ModeGallery";
import { UploadZone } from "@/components/creation/UploadZone";
import { VoiceLibrary } from "@/components/creation/VoiceLibrary";
import { errorMessage, ErrorState, PageHeader, PageSkeleton } from "@/components/layout/States";
import { CaptionSample, CreationPreview } from "@/components/media/Phone";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { keys, useAccount, useVoices } from "@/hooks/queries";
import { api, newKey } from "@/services/api";
import type { CaptionStyle, CreateOptions, ModeKey, VideoLanguage } from "@/types/api";
import { cn } from "@/lib/utils";

const STEPS = ["mode", "product", "voice", "review"] as const;
const CAPTION_STYLES: CaptionStyle[] = ["padrao", "dinamica", "minima", "contraste", "destaque"];
const LANGS: VideoLanguage[] = ["pt-BR", "en", "es"];
const DRAFT = "cenara.rascunho";

export interface Draft {
  mode: ModeKey;
  foto: string;
  embalagem: string;
  nome: string;
  preco: string;
  caracteristicas: string;
  info: string;
  narracao: boolean;
  voz: string;
  legendas: boolean;
  estilo_legenda: CaptionStyle;
  idioma: VideoLanguage;
}

const EMPTY: Draft = {
  mode: "auto",
  foto: "",
  embalagem: "",
  nome: "",
  preco: "",
  caracteristicas: "",
  info: "",
  narracao: true,
  voz: "",
  legendas: true,
  estilo_legenda: "padrao",
  idioma: "pt-BR",
};

function loadDraft(): Draft {
  try {
    const raw = sessionStorage.getItem(DRAFT);
    if (raw) return { ...EMPTY, ...(JSON.parse(raw) as Partial<Draft>) };
  } catch {
    /* ignora */
  }
  return EMPTY;
}

/** O pedido exato que vai ao servidor: só o que o cliente escolheu (sem recorte, ambiente ou som de fundo). */
export function toRequest(d: Draft): CreateOptions {
  const narracao = d.mode === "ugc_review" ? true : d.narracao;
  const r: CreateOptions = {
    foto: d.foto,
    formato: d.mode,
    narracao,
    legendas: d.legendas,
    estilo_legenda: d.estilo_legenda,
    idioma: d.idioma,
  };
  if (narracao && d.voz) r.voz = d.voz;
  if (d.embalagem && (d.mode === "pov_unboxing" || d.mode === "auto")) r.embalagem = d.embalagem;
  if (d.nome.trim()) r.nome = d.nome.trim();
  if (d.preco.trim()) r.preco = d.preco.trim();
  if (d.caracteristicas.trim()) r.caracteristicas = d.caracteristicas.trim();
  if (d.info.trim()) r.info = d.info.trim();
  return r;
}

function Stepper({ step, onGo, canGo }: { step: number; onGo: (i: number) => void; canGo: (i: number) => boolean }) {
  const { t } = useTranslation();
  return (
    <ol className="mb-8 flex items-center gap-2 overflow-x-auto scrollbar-none" aria-label={t("create.stepOf", { n: step + 1, total: STEPS.length })}>
      {STEPS.map((s, i) => {
        const done = i < step;
        const cur = i === step;
        return (
          <li key={s} className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={() => onGo(i)}
              disabled={!canGo(i)}
              aria-current={cur ? "step" : undefined}
              className={cn(
                "flex h-8 items-center gap-2 rounded-full pr-3 pl-1 text-[13px] font-medium transition-colors",
                cur ? "bg-surface text-foreground shadow-xs hairline" : "text-muted-foreground",
                canGo(i) && !cur && "hover:text-foreground",
                !canGo(i) && "opacity-60",
              )}
            >
              <span
                className={cn(
                  "grid size-6 place-items-center rounded-full text-[11px] font-semibold tabular",
                  done ? "bg-foreground text-background" : cur ? "bg-brand text-brand-foreground" : "bg-surface-3 text-muted-foreground",
                )}
              >
                {done ? <Check className="size-3.5" strokeWidth={3} aria-hidden /> : i + 1}
              </span>
              {t(`create.steps.${s}`)}
            </button>
            {i < STEPS.length - 1 && <span className="h-px w-5 bg-border-strong" aria-hidden />}
          </li>
        );
      })}
    </ol>
  );
}

function Toggle({ id, label, hint, checked, onChange, disabled, testId }: {
  id: string;
  label: string;
  hint: string;
  checked: boolean;
  onChange: (v: boolean) => void;
  disabled?: boolean;
  testId?: string;
}) {
  return (
    <div className="flex items-start justify-between gap-4 rounded-xl border border-border bg-surface p-4">
      <div className="space-y-1">
        <Label htmlFor={id} className="text-[14px] font-semibold">
          {label}
        </Label>
        <p className="text-[13px] text-muted-foreground">{hint}</p>
      </div>
      <Switch id={id} checked={checked} onCheckedChange={onChange} disabled={disabled} data-testid={testId} />
    </div>
  );
}

export default function CreatePage() {
  const { t, i18n } = useTranslation();
  const nav = useNavigate();
  const qc = useQueryClient();
  const account = useAccount();
  const [d, setD] = useState<Draft>(loadDraft);
  const [step, setStep] = useState(0);
  const key = useRef(newKey("criar"));
  const voices = useVoices();
  const set = <K extends keyof Draft>(k: K, v: Draft[K]) => setD((x) => ({ ...x, [k]: v }));

  useEffect(() => {
    try {
      sessionStorage.setItem(DRAFT, JSON.stringify(d));
    } catch {
      /* ignora */
    }
  }, [d]);

  const narration = d.mode === "ugc_review" ? true : d.narracao;
  const eligibleVoices = useMemo(
    () => (voices.data?.vozes ?? []).filter((v) => !v.idiomas?.length || v.idiomas.includes(d.idioma)),
    [voices.data, d.idioma],
  );
  // voz que não fala o idioma do vídeo deixa de valer (nunca troca em silêncio por outra)
  useEffect(() => {
    if (d.voz && voices.data && !eligibleVoices.some((v) => v.id === d.voz)) set("voz", "");
  }, [eligibleVoices, d.voz, voices.data]);

  const valid = [true, !!d.foto, !narration || !!d.voz, true];
  const canGo = (i: number) => valid.slice(0, i).every(Boolean);

  const request = toRequest(d);
  const summary = useQuery({
    queryKey: ["resumo", request],
    queryFn: () => api.summary(request),
    enabled: step === 3 && !!d.foto,
    staleTime: 0,
  });

  const create = useMutation({
    mutationFn: () => api.create({ ...request, chave: key.current, confirmado: true }),
    onSuccess: (ad) => {
      try {
        sessionStorage.removeItem(DRAFT);
      } catch {
        /* ignora */
      }
      qc.setQueryData(keys.ad(ad.id), ad);
      void qc.invalidateQueries({ queryKey: keys.ads });
      void qc.invalidateQueries({ queryKey: keys.account });
      void nav(`/anuncio/${ad.id}`);
    },
  });

  if (account.isPending) return <PageSkeleton />;
  if (account.isError) return <ErrorState error={account.error} onRetry={() => void account.refetch()} />;
  const acc = account.data;
  if (!acc.conta.plano) {
    return (
      <>
        <PageHeader title={t("create.title")} />
        <div className="rounded-2xl border border-border bg-surface p-8 text-center">
          <p className="text-[15px] font-semibold">{t("home.noPlanTitle")}</p>
          <p className="mt-1 text-muted-foreground">{t("home.noPlanBody")}</p>
          <Button asChild className="mt-4">
            <Link to="/meu-plano">{t("shell.choosePlan")}</Link>
          </Button>
        </div>
      </>
    );
  }

  const modeName = t(`modes.${d.mode}.name`);
  const sample = t("create.voice.sample", { lng: d.idioma });
  const go = (i: number) => canGo(i) && setStep(i);

  const content = [
    // 1. modo
    <div key="mode" className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold">{t("modes.title")}</h2>
        <p className="text-muted-foreground">{t("modes.subtitle")}</p>
      </div>
      <ModeGallery value={d.mode} onChange={(m) => set("mode", m)} formats={acc.formatos} />
    </div>,

    // 2. produto
    <div key="product" className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">{t("create.product.title")}</h2>
        <p className="text-muted-foreground">{t("create.product.subtitle")}</p>
      </div>
      <UploadZone
        label={t("create.product.photo")}
        hint={t("create.product.photoHint")}
        value={d.foto}
        onChange={(u) => set("foto", u)}
        pasteTarget
        testId="upload-photo"
      />
      <p className="flex items-center gap-2 text-[13px] text-muted-foreground">
        <Crop className="size-4 shrink-0" aria-hidden /> {t("create.product.autoFrame")}
      </p>
      {(d.mode === "pov_unboxing" || d.mode === "auto") && (
        <UploadZone
          label={t("create.product.packaging")}
          hint={t("create.product.packagingHint")}
          value={d.embalagem}
          onChange={(u) => set("embalagem", u)}
          size="sm"
          badge={d.mode === "pov_unboxing" ? t("create.product.packagingRecommended") : t("common.optional")}
          testId="upload-packaging"
        />
      )}
      <fieldset className="space-y-4 rounded-2xl border border-border bg-surface p-4 sm:p-5">
        <legend className="sr-only">{t("create.product.details")}</legend>
        <div>
          <p className="text-[14px] font-semibold">{t("create.product.details")}</p>
          <p className="text-[13px] text-muted-foreground">{t("create.product.detailsHint")}</p>
        </div>
        <div className="grid gap-4 sm:grid-cols-[1fr_180px]">
          <div className="space-y-1.5">
            <Label htmlFor="nome">{t("create.product.name")}</Label>
            <Input id="nome" value={d.nome} maxLength={80} placeholder={t("create.product.namePh")} onChange={(e) => set("nome", e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="preco">{t("create.product.price")}</Label>
            <Input id="preco" value={d.preco} maxLength={30} placeholder={t("create.product.pricePh")} onChange={(e) => set("preco", e.target.value)} />
          </div>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="carac">{t("create.product.features")}</Label>
          <Textarea id="carac" rows={3} value={d.caracteristicas} placeholder={t("create.product.featuresPh")} onChange={(e) => set("caracteristicas", e.target.value)} />
          {d.mode === "demonstracao" && <p className="text-xs text-brand-ink">{t("create.product.featuresDemo")}</p>}
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="info">{t("create.product.instructions")}</Label>
          <Input id="info" value={d.info} maxLength={600} placeholder={t("create.product.instructionsPh")} onChange={(e) => set("info", e.target.value)} />
        </div>
      </fieldset>
    </div>,

    // 3. voz, legendas e idioma
    <div key="voice" className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">{t("create.voice.title")}</h2>
      </div>
      <div className="space-y-2">
        <Label className="text-[14px] font-semibold">{t("create.voice.videoLanguage")}</Label>
        <p className="text-[13px] text-muted-foreground">{t("create.voice.videoLanguageHint")}</p>
        <div role="radiogroup" aria-label={t("create.voice.videoLanguage")} className="inline-flex flex-wrap gap-1 rounded-xl bg-surface-2 p-1">
          {LANGS.map((l) => (
            <button
              key={l}
              type="button"
              role="radio"
              aria-checked={d.idioma === l}
              data-lang={l}
              onClick={() => set("idioma", l)}
              className={cn(
                "h-8 rounded-lg px-3 text-[13px] font-medium text-muted-foreground transition-colors",
                d.idioma === l && "bg-surface text-foreground shadow-xs",
              )}
            >
              {acc.idiomas?.[l] ?? l}
            </button>
          ))}
        </div>
      </div>

      <Toggle
        id="narracao"
        label={t("create.voice.narration")}
        hint={d.mode === "ugc_review" ? t("create.voice.narrationRequired") : t("create.voice.narrationHint")}
        checked={narration}
        onChange={(v) => set("narracao", v)}
        disabled={d.mode === "ugc_review"}
        testId="toggle-narration"
      />
      {narration &&
        (voices.isPending ? (
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {Array.from({ length: 4 }, (_, i) => (
              <div key={i} className="h-16 animate-pulse rounded-xl bg-surface-2" />
            ))}
          </div>
        ) : voices.isError ? (
          <ErrorState error={voices.error} onRetry={() => void voices.refetch()} />
        ) : (
          <VoiceLibrary voices={voices.data.vozes} value={d.voz} onChange={(v) => set("voz", v)} language={d.idioma} />
        ))}

      <Toggle
        id="legendas"
        label={t("create.voice.captions")}
        hint={t("create.voice.captionsHint")}
        checked={d.legendas}
        onChange={(v) => set("legendas", v)}
        testId="toggle-captions"
      />
      {d.legendas ? (
        <div className="space-y-2">
          {!narration && <p className="text-[13px] text-muted-foreground">{t("create.voice.captionsSilent")}</p>}
          <p className="text-[13px] font-medium">{t("create.voice.captionStyle")}</p>
          <div role="radiogroup" aria-label={t("create.voice.captionStyle")} className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-5">
            {CAPTION_STYLES.map((s) => (
              <button
                key={s}
                type="button"
                role="radio"
                aria-checked={d.estilo_legenda === s}
                data-caption={s}
                onClick={() => set("estilo_legenda", s)}
                className={cn(
                  "overflow-hidden rounded-xl border bg-surface text-left transition-colors",
                  d.estilo_legenda === s ? "border-brand ring-1 ring-brand" : "border-border hover:border-border-strong",
                )}
              >
                <span className="relative grid h-20 place-items-center bg-[linear-gradient(160deg,#3a3a40,#16161a)] px-2 text-[12px]">
                  {d.foto && <img src={d.foto} alt="" className="absolute inset-0 h-full w-full object-cover opacity-40" />}
                  <CaptionSample style={s} text={sample} className="relative" />
                </span>
                <span className="block px-2.5 py-2 text-xs font-medium">{t(`create.captionStyles.${s}`)}</span>
              </button>
            ))}
          </div>
        </div>
      ) : (
        <p className="text-[13px] text-muted-foreground">{t("create.voice.captionsOffNote")}</p>
      )}
    </div>,

    // 4. revisar
    <div key="review" className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">{t("create.review.title")}</h2>
        <p className="text-muted-foreground">{t("create.review.subtitle")}</p>
      </div>
      <dl className="divide-y divide-border rounded-2xl border border-border bg-surface" data-testid="summary">
        {[
          [t("create.review.mode"), modeName],
          [t("create.review.duration"), summary.data ? t("common.seconds", { n: summary.data.duracao_s }) : "—"],
          [t("create.review.format"), t("create.review.formatValue")],
          [t("create.review.language"), acc.idiomas?.[d.idioma] ?? d.idioma],
          [
            t("create.review.narration"),
            narration ? (eligibleVoices.find((v) => v.id === d.voz)?.nome ?? "—") : t("create.review.noNarration"),
          ],
          [t("create.review.captions"), d.legendas ? t(`create.captionStyles.${d.estilo_legenda}`) : t("create.review.noCaptions")],
          [t("create.review.allowance"), t("common.videosLeft", { count: summary.data?.videos_restantes ?? acc.conta.videos_restantes })],
        ].map(([k, v]) => (
          <div key={k} className="flex items-center justify-between gap-4 px-4 py-3 text-[13.5px]">
            <dt className="text-muted-foreground">{k}</dt>
            <dd className="text-right font-medium">{v}</dd>
          </div>
        ))}
      </dl>
      {summary.isFetching && (
        <p className="flex items-center gap-2 text-[13px] text-muted-foreground">
          <Loader2 className="size-4 animate-spin" aria-hidden /> {t("create.review.checking")}
        </p>
      )}
      {summary.isError && <ErrorState error={summary.error} onRetry={() => void summary.refetch()} />}
      {summary.data && summary.data.avisos.length > 0 && (
        <div className="rounded-xl border border-border bg-info-soft p-4" data-testid="notes">
          <p className="mb-1.5 flex items-center gap-2 text-[13px] font-semibold text-info">
            <Info className="size-4" aria-hidden /> {t("create.review.notes")}
          </p>
          <ul className="space-y-1 text-[13px] text-foreground/90">
            {summary.data.avisos.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        </div>
      )}
      {summary.data && !summary.data.pode_criar && (
        <div role="alert" className="rounded-xl border border-border bg-warning-soft p-4 text-[13px] text-warning">
          <p className="font-semibold">{t("create.review.unavailable")}</p>
          <p>{summary.data.videos_restantes <= 0 ? t("create.review.noAllowance") : summary.data.motivo}</p>
        </div>
      )}
      {create.isError && (
        <p role="alert" className="text-[13px] text-danger">
          {errorMessage(create.error, t)}
        </p>
      )}
    </div>,
  ];

  const last = step === STEPS.length - 1;
  const canCreate = !!summary.data?.pode_criar && !summary.isFetching;
  return (
    <div lang={i18n.language}>
      <PageHeader title={t("create.title")} />
      <Stepper step={step} onGo={go} canGo={canGo} />
      <div className={cn("grid gap-8", step > 0 && "lg:grid-cols-[minmax(0,1fr)_280px] xl:grid-cols-[minmax(0,1fr)_300px]")}>
        <div className="min-w-0">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={step}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2, ease: [0.2, 0.8, 0.2, 1] }}
            >
              {content[step]}
            </motion.div>
          </AnimatePresence>
          <div className="sticky bottom-[calc(4rem+env(safe-area-inset-bottom))] z-20 mt-8 -mx-4 flex items-center justify-between gap-3 border-t border-border bg-background/85 px-4 py-3 backdrop-blur lg:bottom-0 lg:mx-0 lg:rounded-xl lg:border lg:px-3">
            <Button variant="ghost" onClick={() => setStep((s) => Math.max(0, s - 1))} disabled={step === 0}>
              <ArrowLeft aria-hidden /> {t("create.back")}
            </Button>
            <div className="flex items-center gap-3">
              {!valid[step] && <span className="hidden text-[13px] text-muted-foreground sm:inline">{step === 1 ? t("create.product.required") : step === 2 ? t("create.voice.voiceRequired") : null}</span>}
              {last ? (
                <Button
                  size="lg"
                  className="bg-brand text-brand-foreground hover:bg-brand-hover"
                  disabled={!canCreate || create.isPending}
                  onClick={() => create.mutate()}
                  data-testid="create-submit"
                >
                  {create.isPending ? <Loader2 className="animate-spin" aria-hidden /> : null}
                  {create.isPending ? t("create.review.creating") : t("create.review.create")}
                </Button>
              ) : (
                <Button size="lg" onClick={() => go(step + 1)} disabled={!valid[step]} data-testid="next">
                  {t("create.next")} <ArrowRight aria-hidden />
                </Button>
              )}
            </div>
          </div>
        </div>
        {step > 0 && (
          <aside className="hidden lg:block" aria-label={t("create.preview.label")}>
            <div className="sticky top-10 space-y-3">
              <CreationPreview
                photo={d.foto}
                modeName={modeName}
                captions={d.legendas}
                captionStyle={d.estilo_legenda}
                narration={narration}
                sample={sample}
                emptyLabel={t("create.preview.empty")}
              />
              <p className="text-center text-2xs text-subtle-foreground">{t("create.preview.note")}</p>
            </div>
          </aside>
        )}
      </div>
    </div>
  );
}
