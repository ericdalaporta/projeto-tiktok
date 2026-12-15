import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { ArrowLeft, ArrowRight, Check, ChevronDown, Info, Loader2, Sparkle } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { toast } from "sonner";
import { CaptionGallery } from "@/components/creation/CaptionGallery";
import { FashionOptions } from "@/components/creation/FashionOptions";
import { ModeExample, ModeGallery } from "@/components/creation/ModeGallery";
import { UploadZone } from "@/components/creation/UploadZone";
import { VoiceLibrary } from "@/components/creation/VoiceLibrary";
import { errorMessage, ErrorState, PageHeader, PageSkeleton } from "@/components/layout/States";
import { CaptionSample, CAPTION_SPECS, PhoneFrame, useCaptionTick } from "@/components/media/Phone";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { keys, useAccount, usePreferences, useProducts, useVoices } from "@/hooks/queries";
import { api, newKey } from "@/services/api";
import type { ModeKey, VideoLanguage } from "@/types/api";
import { exampleMedia, prefersReducedMotion } from "@/lib/media";
import { cn } from "@/lib/utils";
import {
  clearDraft,
  EMPTY_DRAFT,
  fashionReady,
  hasSavedDraft,
  isFashion,
  loadDraft,
  loadStep,
  saveDraft,
  toRequest,
  usesPackaging,
  withPreferences,
  type Draft,
} from "./draft";

export { toRequest, type Draft } from "./draft";

const STEPS = ["setup", "custom", "review"] as const;
const LANGS: VideoLanguage[] = ["pt-BR", "en", "es"];

function Stepper({ step, onGo, canGo }: { step: number; onGo: (i: number) => void; canGo: (i: number) => boolean }) {
  const { t } = useTranslation();
  return (
    <ol className="mb-6 flex items-center gap-1 overflow-x-auto scrollbar-none sm:mb-8" aria-label={t("create.stepOf", { n: step + 1, total: STEPS.length })}>
      {STEPS.map((s, i) => {
        const done = i < step;
        const cur = i === step;
        return (
          <li key={s} className="flex min-w-0 shrink-0 items-center gap-1 sm:flex-1">
            <button
              type="button"
              onClick={() => onGo(i)}
              disabled={!canGo(i)}
              aria-current={cur ? "step" : undefined}
              className={cn(
                "flex h-9 items-center gap-2 rounded-lg pr-2 pl-1 text-[13px] font-medium transition-colors",
                cur ? "text-foreground" : "text-muted-foreground",
                canGo(i) && !cur && "hover:text-foreground",
              )}
            >
              <span
                className={cn(
                  "grid size-6 shrink-0 place-items-center rounded-full text-[11px] font-semibold tabular transition-colors",
                  cur ? "bg-foreground text-background" : done ? "bg-foreground/85 text-background" : "border border-border-strong bg-surface text-muted-foreground",
                )}
              >
                {done ? <Check className="size-3.5" strokeWidth={3} aria-hidden /> : i + 1}
              </span>
              <span className={cn("whitespace-nowrap", !cur && "max-sm:hidden")}>{t(`create.steps.${s}`)}</span>
            </button>
            {i < STEPS.length - 1 && <span className={cn("h-px w-6 shrink-0 sm:flex-1", done ? "bg-foreground/60" : "bg-border-strong")} aria-hidden />}
          </li>
        );
      })}
    </ol>
  );
}

function Card({ title, hint, action, children, className }: { title?: string; hint?: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cn("rounded-2xl border border-border bg-surface p-4 shadow-xs sm:p-5", className)}>
      {(title || action) && (
        <div className="mb-4 flex items-start justify-between gap-3">
          <div className="space-y-0.5">
            {title && <h2 className="text-[14.5px] font-semibold">{title}</h2>}
            {hint && <p className="text-[13px] text-muted-foreground">{hint}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

function ToggleRow({ id, label, hint, checked, onChange, disabled, testId }: {
  id: string;
  label: string;
  hint: string;
  checked: boolean;
  onChange: (v: boolean) => void;
  disabled?: boolean;
  testId?: string;
}) {
  return (
    <div className="flex items-start justify-between gap-4">
      <div className="space-y-0.5">
        <Label htmlFor={id} className="text-[14.5px] font-semibold">
          {label}
        </Label>
        <p className="text-[13px] text-muted-foreground">{hint}</p>
      </div>
      <Switch id={id} checked={checked} onCheckedChange={onChange} disabled={disabled} data-testid={testId} />
    </div>
  );
}

/** Painel à direita (desktop): exemplo ilustrativo do modo ou a foto enviada, sempre rotulados, e o resumo das escolhas.
 *  Antes de existir vídeo, nada aqui finge ser o resultado. */
function SidePanel({ d, narration, voiceName, duration, left, langName }: {
  d: Draft;
  narration: boolean;
  voiceName: string;
  duration: number;
  left: number;
  langName: string;
}) {
  const { t } = useTranslation();
  const fashion = isFashion(d.mode);
  const captionsOn = fashion ? !!d.texto_tela.trim() : d.legendas;
  const tick = useCaptionTick(560, !!d.mode && captionsOn);
  const sample = fashion && d.texto_tela.trim() ? d.texto_tela.trim() : t("create.voice.sample", { lng: d.idioma });
  const mid = CAPTION_SPECS[d.estilo_legenda].position === "meio";
  const rows: [string, ReactNode][] = [
    [t("create.review.product"), d.foto ? <img src={d.foto} alt="" className="ml-auto size-7 rounded-md border border-border object-cover" /> : "—"],
    [t("create.review.mode"), d.mode ? t(`modes.${d.mode}.name`) : "—"],
    [t("create.review.language"), langName],
    ...((fashion
      ? [
          [t("create.review.fashionStyle"), t(`create.fashion.styles.${d.estilo_moda}.name`)],
          [t("create.review.narration"), t("create.review.noNarration")],
          [t("create.review.onScreenText"), captionsOn ? t(`create.captionStyles.${d.estilo_legenda}`) : t("create.review.noText")],
        ]
      : [
          [t("create.review.narration"), narration ? voiceName || "—" : t("create.review.noNarration")],
          [t("create.review.captions"), d.legendas ? t(`create.captionStyles.${d.estilo_legenda}`) : t("create.review.noCaptions")],
        ]) as [string, ReactNode][]),
    [t("create.review.duration"), t("common.seconds", { n: duration })],
    [t("create.review.format"), t("create.review.formatShort")],
  ];
  return (
    <aside className="hidden lg:block" aria-label={t("create.preview.label")}>
      <div className="sticky top-8 space-y-3">
        <div className="rounded-2xl border border-border bg-surface p-3 shadow-sm">
          <PhoneFrame className="mx-auto max-w-[236px]">
            {d.mode ? (
              <ModeExample mode={d.mode} playing={!prefersReducedMotion()} className="absolute inset-0" label={false} />
            ) : d.foto ? (
              <img src={d.foto} alt="" className="absolute inset-0 h-full w-full bg-[#1d1f23] object-contain" />
            ) : (
              <div className="absolute inset-0 grid place-items-center bg-gradient-to-b from-[#24272c] to-[#15171b] px-6 text-center text-xs text-white/60">
                {t("create.preview.empty")}
              </div>
            )}
            {d.mode && captionsOn && (
              <div className={cn("absolute inset-x-3 flex justify-center", mid ? "top-1/2 -translate-y-1/2" : "bottom-[18%]")}>
                <CaptionSample style={d.estilo_legenda} text={sample} tick={tick} size={14} />
              </div>
            )}
          </PhoneFrame>
          <p className="mt-2.5 flex items-center justify-center gap-1.5 text-center text-2xs text-muted-foreground" data-testid="preview-label">
            <Info className="size-3" aria-hidden />
            {d.mode ? t("create.preview.exampleLabel") : d.foto ? t("create.preview.photoLabel") : t("create.preview.emptyHint")}
          </p>
        </div>
        <dl className="divide-y divide-border rounded-2xl border border-border bg-surface px-4 py-1 shadow-xs" data-testid="side-summary">
          {rows.map(([k, v]) => (
            <div key={k} className="flex items-center justify-between gap-3 py-2 text-[12.5px]">
              <dt className="text-muted-foreground">{k}</dt>
              <dd className="min-w-0 truncate text-right font-medium">{v}</dd>
            </div>
          ))}
        </dl>
        <p className="px-1 text-center text-2xs text-subtle-foreground">{t("common.videosLeft", { count: left })}</p>
      </div>
    </aside>
  );
}

export default function CreatePage() {
  const { t, i18n } = useTranslation();
  const nav = useNavigate();
  const qc = useQueryClient();
  const account = useAccount();
  const prefs = usePreferences();
  const products = useProducts();
  const fresh = useRef(!hasSavedDraft());
  const [d, setD] = useState<Draft>(loadDraft);
  const [step, setStep] = useState(() => (hasSavedDraft() ? loadStep() : 0));
  const [details, setDetails] = useState(() => !!(d.nome || d.caracteristicas || d.info));
  const key = useRef(newKey("criar"));
  const voices = useVoices();
  const set = <K extends keyof Draft>(k: K, v: Draft[K]) => setD((x) => ({ ...x, [k]: v }));

  // preferências criativas preenchem só um rascunho novo
  useEffect(() => {
    if (fresh.current && prefs.data) {
      fresh.current = false;
      setD((x) => withPreferences(x, prefs.data.preferencias));
    }
  }, [prefs.data]);

  useEffect(() => saveDraft(d, step), [d, step]);

  const fashion = isFashion(d.mode);
  const narration = fashion ? false : d.mode === "ugc_review" ? true : d.narracao;
  const eligibleVoices = useMemo(
    () => (voices.data?.vozes ?? []).filter((v) => !v.idiomas?.length || v.idiomas.includes(d.idioma)),
    [voices.data, d.idioma],
  );
  // voz que não fala o idioma do vídeo deixa de valer (nunca troca em silêncio por outra)
  useEffect(() => {
    if (d.voz && voices.data && !eligibleVoices.some((v) => v.id === d.voz)) set("voz", "");
  }, [eligibleVoices, d.voz, voices.data]);

  const valid = [!!d.foto && !!d.mode, fashion ? fashionReady(d) : !narration || !!d.voz, true];
  const canGo = (i: number) => valid.slice(0, i).every(Boolean);
  useEffect(() => {
    if (!canGo(step)) setStep(0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const request = d.mode ? toRequest({ ...d, mode: d.mode }) : null;
  const summary = useQuery({
    queryKey: ["resumo", request],
    queryFn: () => api.summary(request!),
    enabled: step === 2 && !!request && !!d.foto,
    staleTime: 0,
  });

  const create = useMutation({
    mutationFn: () => api.create({ ...request!, chave: key.current, confirmado: true }),
    onSuccess: (ad) => {
      clearDraft();
      qc.setQueryData(keys.ad(ad.id), ad);
      void qc.invalidateQueries({ queryKey: keys.ads });
      void qc.invalidateQueries({ queryKey: keys.account });
      toast.success(t("create.review.started"));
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
        <div className="rounded-2xl border border-border bg-surface p-8 text-center shadow-xs">
          <p className="text-[15px] font-semibold">{t("home.noPlanTitle")}</p>
          <p className="mt-1 text-muted-foreground">{t("home.noPlanBody")}</p>
          <Button asChild className="mt-4">
            <Link to="/configuracoes#plano">{t("shell.choosePlan")}</Link>
          </Button>
        </div>
      </>
    );
  }

  const sample = t("create.voice.sample", { lng: d.idioma });
  const go = (i: number) => {
    if (!canGo(i)) return;
    setStep(i);
    globalThis.scrollTo?.({ top: 0, behavior: "smooth" });
  };
  const voiceName = eligibleVoices.find((v) => v.id === d.voz)?.nome ?? "";
  const langName = acc.idiomas?.[d.idioma] ?? d.idioma;
  const captionBg = d.mode ? exampleMedia(d.mode).poster : exampleMedia("pov_review").poster;
  const saved = (products.data?.produtos ?? []).filter((p) => p.foto !== d.foto).slice(0, 8);

  const content = [
    // 1. produto e modo
    <div key="setup" className="space-y-5">
      <Card title={t("create.product.title")} hint={t("create.product.subtitle")}>
        <UploadZone
          label={t("create.product.photo")}
          hint={fashion ? t("create.fashion.photoHint") : t("create.product.photoHint")}
          value={d.foto}
          onChange={(u) => set("foto", u)}
          pasteTarget
          required
          testId="upload-photo"
        />
        {saved.length > 0 && !d.foto && (
          <div className="mt-4 space-y-2" data-testid="saved-products">
            <p className="text-xs font-medium text-muted-foreground">{t("create.product.saved")}</p>
            <div className="flex gap-2 overflow-x-auto pb-1 scrollbar-none">
              {saved.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() =>
                    setD((x) => ({ ...x, foto: p.foto, embalagem: p.embalagem || x.embalagem, referencia: p.referencia || x.referencia, nome: x.nome || p.nome }))
                  }
                  className="group flex w-20 shrink-0 flex-col items-center gap-1 text-center"
                  title={p.nome}
                >
                  <img src={p.foto} alt="" className="size-16 rounded-lg border border-border bg-surface-2 object-cover transition-shadow group-hover:shadow-sm" />
                  <span className="w-full truncate text-[11px] text-muted-foreground">{p.nome}</span>
                </button>
              ))}
            </div>
          </div>
        )}
      </Card>

      <Card title={t("modes.title")} hint={t("modes.subtitle")}>
        <ModeGallery value={d.mode} onChange={(m: ModeKey) => set("mode", m)} />
        <p className="mt-3 text-2xs text-subtle-foreground">{t("modes.exampleNote")}</p>
      </Card>

      <Card title={t("create.product.extraTitle")} hint={t("create.product.extraHint")}>
        <div className="grid gap-4 sm:grid-cols-2">
          {usesPackaging(d.mode) && (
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
          <UploadZone
            label={t("create.product.reference")}
            hint={fashion ? t("create.fashion.referenceHint") : t("create.product.referenceHint")}
            value={d.referencia}
            onChange={(u) => set("referencia", u)}
            size="sm"
            badge={t("common.optional")}
            testId="upload-reference"
          />
        </div>
        <div className="mt-4 border-t border-border pt-3">
          <button
            type="button"
            onClick={() => setDetails((x) => !x)}
            aria-expanded={details}
            className="flex w-full items-center justify-between gap-2 py-1 text-left text-[13.5px] font-medium"
            data-testid="details-toggle"
          >
            {t("create.product.details")}
            <ChevronDown className={cn("size-4 text-muted-foreground transition-transform", details && "rotate-180")} aria-hidden />
          </button>
          {details && (
            <div className="mt-3 space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="nome">{t("create.product.name")}</Label>
                <Input id="nome" value={d.nome} maxLength={80} placeholder={t("create.product.namePh")} onChange={(e) => set("nome", e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="carac">{t("create.product.features")}</Label>
                <Textarea id="carac" rows={3} value={d.caracteristicas} placeholder={t("create.product.featuresPh")} onChange={(e) => set("caracteristicas", e.target.value)} />
                {d.mode === "demonstracao" && <p className="text-xs text-muted-foreground">{t("create.product.featuresDemo")}</p>}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="info">{t("create.product.instructions")}</Label>
                <Input id="info" value={d.info} maxLength={600} placeholder={t("create.product.instructionsPh")} onChange={(e) => set("info", e.target.value)} />
              </div>
            </div>
          )}
        </div>
      </Card>
    </div>,

    // 2. personalização
    <div key="custom" className="space-y-5">
      <Card title={t("create.voice.videoLanguage")} hint={t("create.voice.videoLanguageHint")}>
        <div role="radiogroup" aria-label={t("create.voice.videoLanguage")} className="inline-flex flex-wrap gap-1 rounded-xl bg-surface-2 p-1">
          {LANGS.map((l) => (
            <button
              key={l}
              type="button"
              role="radio"
              aria-checked={d.idioma === l}
              data-lang={l}
              onClick={() => set("idioma", l)}
              className={cn("h-8 rounded-lg px-3 text-[13px] font-medium text-muted-foreground transition-colors", d.idioma === l && "bg-surface text-foreground shadow-xs")}
            >
              {acc.idiomas?.[l] ?? l}
            </button>
          ))}
        </div>
      </Card>

      {fashion ? (
        <Card title={t("create.fashion.title")} hint={t("create.fashion.subtitle")}>
          <FashionOptions
            value={{ estilo_moda: d.estilo_moda, pessoa_moda: d.pessoa_moda, texto_tela: d.texto_tela, pessoa: d.pessoa, autorizacao_pessoa: d.autorizacao_pessoa }}
            onChange={(patch) => setD((x) => ({ ...x, ...patch }))}
          />
          {d.texto_tela.trim() && (
            <div className="mt-5 space-y-3 border-t border-border pt-4">
              <p className="text-[13px] font-medium">{t("create.voice.captionStyle")}</p>
              <CaptionGallery value={d.estilo_legenda} onChange={(s) => set("estilo_legenda", s)} sample={d.texto_tela.trim()} background={captionBg} />
              <p className="text-2xs text-subtle-foreground">{t("create.voice.captionPreviewNote")}</p>
            </div>
          )}
        </Card>
      ) : (
        <>
      <Card>
        <ToggleRow
          id="narracao"
          label={t("create.voice.narration")}
          hint={d.mode === "ugc_review" ? t("create.voice.narrationRequired") : t("create.voice.narrationHint")}
          checked={narration}
          onChange={(v) => set("narracao", v)}
          disabled={d.mode === "ugc_review"}
          testId="toggle-narration"
        />
        {narration && (
          <div className="mt-4 border-t border-border pt-4">
            {voices.isPending ? (
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {Array.from({ length: 4 }, (_, i) => (
                  <div key={i} className="h-20 animate-pulse rounded-xl bg-surface-2" />
                ))}
              </div>
            ) : voices.isError ? (
              <ErrorState error={voices.error} onRetry={() => void voices.refetch()} />
            ) : (
              <VoiceLibrary voices={voices.data.vozes} value={d.voz} onChange={(v) => set("voz", v)} language={d.idioma} />
            )}
          </div>
        )}
      </Card>

      <Card>
        <ToggleRow
          id="legendas"
          label={t("create.voice.captions")}
          hint={t("create.voice.captionsHint")}
          checked={d.legendas}
          onChange={(v) => set("legendas", v)}
          testId="toggle-captions"
        />
        <div className="mt-4 border-t border-border pt-4">
          {d.legendas ? (
            <div className="space-y-3">
              {!narration && <p className="text-[13px] text-muted-foreground">{t("create.voice.captionsSilent")}</p>}
              <p className="text-[13px] font-medium">{t("create.voice.captionStyle")}</p>
              <CaptionGallery value={d.estilo_legenda} onChange={(s) => set("estilo_legenda", s)} sample={sample} background={captionBg} />
              <p className="text-2xs text-subtle-foreground">{t("create.voice.captionPreviewNote")}</p>
            </div>
          ) : (
            <p className="text-[13px] text-muted-foreground">{t("create.voice.captionsOffNote")}</p>
          )}
        </div>
      </Card>
        </>
      )}
    </div>,

    // 3. revisar e gerar
    <div key="review" className="space-y-5">
      <Card title={t("create.review.title")} hint={t("create.review.subtitle")}>
        <dl className="divide-y divide-border rounded-xl border border-border" data-testid="summary">
          {(
            [
              [t("create.review.mode"), d.mode ? t(`modes.${d.mode}.name`) : "—"],
              [t("create.review.duration"), summary.data ? t("common.seconds", { n: summary.data.duracao_s }) : t("common.seconds", { n: acc.conta.plano.duracao_s })],
              [t("create.review.format"), t("create.review.formatValue")],
              [t("create.review.language"), langName],
              ...(fashion
                ? [
                    [t("create.review.fashionStyle"), t(`create.fashion.styles.${d.estilo_moda}.name`)],
                    [t("create.review.person"), d.pessoa ? t("create.review.personAuthorized") : `${t("create.review.personFictional")} · ${t(`create.fashion.wearers.${d.pessoa_moda}`)}`],
                    [t("create.review.narration"), t("create.review.silent")],
                    [t("create.review.onScreenText"), d.texto_tela.trim() || t("create.review.noText")],
                  ]
                : [
                    [t("create.review.narration"), narration ? voiceName || "—" : t("create.review.noNarration")],
                    [t("create.review.captions"), d.legendas ? t(`create.captionStyles.${d.estilo_legenda}`) : t("create.review.noCaptions")],
                  ]),
              [t("create.review.photos"), [d.foto && t("create.review.photoProduct"), d.embalagem && usesPackaging(d.mode) && t("create.review.photoPackaging"), d.referencia && t("create.review.photoReference")].filter(Boolean).join(" · ")],
              [t("create.review.allowance"), t("common.videosLeft", { count: summary.data?.videos_restantes ?? acc.conta.videos_restantes })],
            ] as [string, string][]
          ).map(([k, v]) => (
            <div key={k} className="flex items-center justify-between gap-4 px-4 py-2.5 text-[13.5px]">
              <dt className="text-muted-foreground">{k}</dt>
              <dd className="text-right font-medium">{v}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-3 flex items-center gap-1.5 text-xs text-muted-foreground">
          <Sparkle className="size-3.5" aria-hidden /> {t("create.review.allowanceNote")}
        </p>
      </Card>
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
  const blocked = !valid[step] ? (step === 0 ? (!d.foto ? t("create.product.required") : t("modes.required")) : fashion ? t("create.fashion.authorizationRequired") : t("create.voice.voiceRequired")) : "";
  const pristine = JSON.stringify(d) === JSON.stringify(EMPTY_DRAFT);
  return (
    <div lang={i18n.language}>
      <PageHeader
        title={t("create.title")}
        subtitle={t("create.subtitle")}
        actions={
          !pristine ? (
            <span className="flex items-center gap-3 text-xs text-muted-foreground" data-testid="draft-status">
              <span className="flex items-center gap-1">
                <Check className="size-3.5" aria-hidden /> {t("create.draftSaved")}
              </span>
              <button
                type="button"
                className="touch-link inline-flex items-center font-medium underline-offset-2 hover:text-foreground hover:underline"
                onClick={() => {
                  clearDraft();
                  setD(prefs.data ? withPreferences(EMPTY_DRAFT, prefs.data.preferencias) : EMPTY_DRAFT);
                  setStep(0);
                }}
              >
                {t("create.discard")}
              </button>
            </span>
          ) : undefined
        }
      />
      <Stepper step={step} onGo={go} canGo={canGo} />
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_280px] xl:grid-cols-[minmax(0,1fr)_300px]">
        <div className="min-w-0">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={step}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.18, ease: [0.2, 0.8, 0.2, 1] }}
            >
              {content[step]}
            </motion.div>
          </AnimatePresence>
          <div className="sticky bottom-[calc(4rem+env(safe-area-inset-bottom))] z-20 mt-6 -mx-4 flex items-center justify-between gap-3 border-t border-border bg-background/90 px-4 py-3 backdrop-blur lg:bottom-4 lg:mx-0 lg:rounded-2xl lg:border lg:bg-surface/90 lg:px-3 lg:shadow-md">
            <Button variant="ghost" onClick={() => go(Math.max(0, step - 1))} disabled={step === 0}>
              <ArrowLeft aria-hidden /> {t("create.back")}
            </Button>
            <div className="flex items-center gap-3">
              {blocked && <span className="hidden text-[13px] text-muted-foreground sm:inline">{blocked}</span>}
              {last ? (
                <Button size="lg" disabled={!canCreate || create.isPending} onClick={() => create.mutate()} data-testid="create-submit">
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
        <SidePanel
          d={d}
          narration={narration}
          voiceName={voiceName}
          duration={summary.data?.duracao_s ?? acc.conta.plano.duracao_s}
          left={acc.conta.videos_restantes}
          langName={langName}
        />
      </div>
    </div>
  );
}
