import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { ArrowLeft, ArrowRight, ChevronDown, Info, Loader2, Sparkle } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useBlocker, useLocation, useNavigate, useSearchParams } from "react-router";
import { toast } from "sonner";
import { CaptionGallery } from "@/components/creation/CaptionGallery";
import { FashionOptions } from "@/components/creation/FashionOptions";
import { ModeGallery } from "@/components/creation/ModeGallery";
import { UploadZone } from "@/components/creation/UploadZone";
import { VoiceLibrary } from "@/components/creation/VoiceLibrary";
import { errorMessage, ErrorState, PageHeader, PageSkeleton } from "@/components/layout/States";
import { CaptionSample, CAPTION_SPECS, PhoneFrame, useCaptionTick } from "@/components/media/Phone";
import { PhonePreview } from "@/components/media/PhonePreview";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { keys, useAccount, usePreferences, useVoices } from "@/hooks/queries";
import { api, newKey } from "@/services/api";
import type { AccountResponse, ModeKey, VideoLanguage } from "@/types/api";
import { exampleMedia } from "@/lib/media";
import { cn } from "@/lib/utils";
import {
  asDraft,
  clampStep,
  clearWork,
  EMPTY_DRAFT,
  fashionReady,
  isFashion,
  loadWork,
  saveWork,
  snapshot,
  toRequest,
  usesPackaging,
  withPreferences,
  type Draft,
  type StartState,
} from "./draft";

export { toRequest, type Draft } from "./draft";

const STEPS = ["setup", "custom", "review"] as const;
const LANGS: VideoLanguage[] = ["pt-BR", "en", "es"];

/** A tela do desktop tem a coluna da prévia; no celular a prévia vem logo abaixo dos modos. */
function useMediaQuery(q: string): boolean {
  const [m, setM] = useState(() => globalThis.matchMedia?.(q).matches ?? false);
  useEffect(() => {
    const mq = globalThis.matchMedia?.(q);
    if (!mq) return;
    const f = () => setM(mq.matches);
    f();
    mq.addEventListener?.("change", f);
    return () => mq.removeEventListener?.("change", f);
  }, [q]);
  return m;
}

/** O exemplo do modo no celular, com a amostra de legenda por cima (o vídeo real só existe depois de gerar). */
function ModePhone({ d, className }: { d: Draft; className?: string }) {
  const { t } = useTranslation();
  const fashion = isFashion(d.mode);
  const captionsOn = fashion ? !!d.texto_tela.trim() : d.legendas;
  const tick = useCaptionTick(560, !!d.mode && captionsOn);
  const sample = fashion && d.texto_tela.trim() ? d.texto_tela.trim() : t("create.voice.sample", { lng: d.idioma });
  const mid = CAPTION_SPECS[d.estilo_legenda].position === "meio";
  return (
    <PhoneFrame className={className}>
      {d.mode ? (
        <PhonePreview
          key={d.mode}
          mode={d.mode}
          overlay={
            captionsOn && (
              <div className={cn("pointer-events-none absolute inset-x-3 flex justify-center", mid ? "top-1/2 -translate-y-1/2" : "bottom-[20%]")}>
                <CaptionSample style={d.estilo_legenda} text={sample} tick={tick} size={14} />
              </div>
            )
          }
        />
      ) : d.foto ? (
        <img src={d.foto} alt="" className="absolute inset-0 h-full w-full bg-[#1d1f23] object-contain" />
      ) : (
        <div className="absolute inset-0 grid place-items-center bg-gradient-to-b from-[#24272c] to-[#15171b] px-6 text-center text-xs text-white/60">
          {t("create.preview.empty")}
        </div>
      )}
    </PhoneFrame>
  );
}

function Card({ title, hint, action, children, className }: { title?: string; hint?: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cn("card p-4 sm:p-5", className)}>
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

/** Painel à direita (desktop): o exemplo do modo (rotulado "Exemplo") ou a foto enviada e o resumo das escolhas.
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
    <aside aria-label={t("create.preview.label")}>
      <div className="sticky top-6 space-y-3">
        <div className="card p-3">
          <ModePhone d={d} className="mx-auto max-w-[256px]" />
          <p className="mt-2.5 flex items-center justify-center gap-1.5 text-center text-2xs text-muted-foreground" data-testid="preview-label">
            <Info className="size-3" aria-hidden />
            {d.mode ? t("create.preview.exampleLabel") : d.foto ? t("create.preview.photoLabel") : t("create.preview.emptyHint")}
          </p>
        </div>
        <dl className="card divide-y divide-border px-4 py-1" data-testid="side-summary">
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

/** Sair da criação com algo por guardar: salvar como rascunho (ação principal), continuar ou sair sem salvar.
 *  Só aparece na navegação dentro do app; fechar a aba usa o aviso do próprio navegador. */
function ExitDialog({ open, saving, error, onSave, onStay, onLeave }: {
  open: boolean;
  saving: boolean;
  error: string;
  onSave: () => void;
  onStay: () => void;
  onLeave: () => void;
}) {
  const { t } = useTranslation();
  return (
    <Dialog open={open} onOpenChange={(o) => !o && !saving && onStay()}>
      <DialogContent showCloseButton={false} className="max-w-[420px] gap-5 sm:max-w-[420px]" data-testid="exit-dialog">
        <DialogHeader className="gap-1.5 text-left">
          <DialogTitle className="text-[18px] leading-snug">{t("create.exit.title")}</DialogTitle>
          <DialogDescription>{t("create.exit.body")}</DialogDescription>
        </DialogHeader>
        {error && (
          <p role="alert" className="text-[13px] text-danger">
            {error}
          </p>
        )}
        <DialogFooter className="flex-col gap-2 sm:flex-col">
          <Button size="lg" className="w-full" onClick={onSave} disabled={saving} data-testid="exit-save" autoFocus>
            {saving && <Loader2 className="animate-spin" aria-hidden />}
            {t("create.exit.save")}
          </Button>
          <Button size="lg" variant="outline" className="w-full" onClick={onStay} disabled={saving} data-testid="exit-stay">
            {t("create.exit.keep")}
          </Button>
          <Button variant="ghost" className="w-full text-muted-foreground hover:text-danger" onClick={onLeave} disabled={saving} data-testid="exit-leave">
            {t("create.exit.leave")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function CreatePage() {
  const { t } = useTranslation();
  const account = useAccount();
  const [params] = useSearchParams();
  const draftId = params.get("rascunho") ?? "";
  const saved = useQuery({ queryKey: ["rascunho", draftId], queryFn: () => api.draft(draftId), enabled: !!draftId, staleTime: 0, gcTime: 0 });

  if (account.isPending || (draftId && saved.isPending)) return <PageSkeleton />;
  if (account.isError) return <ErrorState error={account.error} onRetry={() => void account.refetch()} />;
  if (draftId && saved.isError) return <ErrorState error={saved.error} onRetry={() => void saved.refetch()} />;
  const acc = account.data;
  if (!acc.conta.plano) {
    return (
      <>
        <PageHeader title={t("create.title")} />
        <div className="card p-8 text-center">
          <p className="text-[15px] font-semibold">{t("home.noPlanTitle")}</p>
          <p className="mt-1 text-muted-foreground">{t("home.noPlanBody")}</p>
          <Button asChild className="mt-4">
            <Link to="/configuracoes#plano">{t("shell.choosePlan")}</Link>
          </Button>
        </div>
      </>
    );
  }
  // a chave remonta o editor ao trocar de rascunho (estado novo, sem resto do anterior)
  return <CreateEditor key={draftId || "nova"} acc={acc} serverDraft={draftId ? saved.data : undefined} />;
}

interface Initial {
  d: Draft;
  step: number;
  draftId: string;
  base: string;
  /** criação nova vazia: as preferências criativas ainda vão preenchê-la */
  fresh: boolean;
  /** havia uma criação não salva desta conta, substituída por uma que veio do Radar/Duplicar */
  displaced?: { d: Draft; step: number; draftId: string };
}

function initial(ref: string, start: Draft | undefined, server: SavedDraftLike | undefined): Initial {
  const work = loadWork(ref);
  const dirtyWork = work && snapshot(work.d) !== work.base ? work : null;
  if (start) {
    const d = asDraft(start);
    return { d, step: 0, draftId: "", base: snapshot(d), fresh: false, displaced: dirtyWork ?? undefined };
  }
  if (server) {
    // recarregou a página no meio da edição deste rascunho: a cópia local (mais nova) vale
    if (work && work.draftId === server.id) return { ...work, fresh: false };
    const d = asDraft(server.dados);
    return { d, step: clampStep(server.etapa), draftId: server.id, base: snapshot(d), fresh: false };
  }
  if (work) return { ...work, fresh: false };
  return { d: EMPTY_DRAFT, step: 0, draftId: "", base: snapshot(EMPTY_DRAFT), fresh: true };
}

type SavedDraftLike = { id: string; etapa: number; dados?: Record<string, unknown> };

function CreateEditor({ acc, serverDraft }: { acc: AccountResponse; serverDraft?: SavedDraftLike }) {
  const { t, i18n } = useTranslation();
  const nav = useNavigate();
  const location = useLocation();
  const qc = useQueryClient();
  const prefs = usePreferences();
  const ref = acc.conta.cliente.ref;
  const [init] = useState(() => initial(ref, (location.state as StartState | null)?.start, serverDraft));
  const fresh = useRef(init.fresh);
  const [d, setD] = useState<Draft>(init.d);
  const [step, setStep] = useState(init.step);
  const [draftId] = useState(init.draftId);
  const [base, setBase] = useState(init.base);
  const [details, setDetails] = useState(() => !!(init.d.nome || init.d.caracteristicas || init.d.info));
  const key = useRef(newKey("criar"));
  const leaving = useRef(false);
  const created = useRef(false);
  const voices = useVoices();
  const isDesktop = useMediaQuery("(min-width: 1024px)");
  const set = <K extends keyof Draft>(k: K, v: Draft[K]) => setD((x) => ({ ...x, [k]: v }));
  const dirty = snapshot(d) !== base;

  // preferências criativas preenchem só uma criação nova e intocada — e viram o novo "sem mudanças"
  useEffect(() => {
    if (fresh.current && prefs.data) {
      fresh.current = false;
      const p = withPreferences(EMPTY_DRAFT, prefs.data.preferencias);
      setD((x) => (snapshot(x) === snapshot(EMPTY_DRAFT) ? p : x));
      setBase(snapshot(p));
    }
  }, [prefs.data]);

  // o estado da navegação (Radar/Duplicar) vale uma vez: recarregar a página não o aplica de novo
  const once = useRef(false);
  useEffect(() => {
    if (once.current) return;
    once.current = true;
    if ((location.state as StartState | null)?.start) void nav(location.pathname + location.search, { replace: true, state: null });
    // uma criação não salva desta conta ia ser substituída: vai para os rascunhos, nada se perde
    if (init.displaced) {
      const w = init.displaced;
      void api.saveDraft(w.d, w.step, w.draftId || undefined).then(
        () => {
          void qc.invalidateQueries({ queryKey: keys.drafts });
          toast.message(t("create.exit.recovered"));
        },
        () => undefined,
      );
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // cópia de trabalho desta conta (recarregar a página não perde nada); sem mudanças, não guarda nada
  useEffect(() => {
    if (leaving.current) return;
    if (dirty) saveWork(ref, { d, step, draftId, base });
    else clearWork(ref);
  }, [d, step, draftId, base, dirty, ref]);

  // fechar a aba ou recarregar com algo por guardar: só o aviso nativo do navegador é possível (e a cópia local fica)
  useEffect(() => {
    if (!dirty) return;
    const f = (e: BeforeUnloadEvent) => {
      e.preventDefault();
    };
    window.addEventListener("beforeunload", f);
    return () => window.removeEventListener("beforeunload", f);
  }, [dirty]);

  const blocker = useBlocker(({ currentLocation, nextLocation }) => !leaving.current && dirty && currentLocation.pathname !== nextLocation.pathname);
  const saveAsDraft = useMutation({
    mutationFn: () => api.saveDraft(d, step, draftId || undefined),
    onSuccess: () => {
      leaving.current = true;
      clearWork(ref);
      void qc.invalidateQueries({ queryKey: keys.drafts });
      toast.success(t("create.exit.saved"));
      if (blocker.state !== "blocked") return;
      // indo para Meus vídeos: abre direto a aba Rascunhos, onde a criação guardada está
      if (blocker.location.pathname === "/meus-videos" && !blocker.location.search) {
        blocker.reset();
        void nav("/meus-videos?aba=rascunhos");
      } else blocker.proceed();
    },
  });
  const leaveWithoutSaving = () => {
    leaving.current = true;
    clearWork(ref);
    if (blocker.state === "blocked") blocker.proceed();
  };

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
      // gerou: a criação virou um vídeo; a cópia local e o rascunho guardado (se havia) saem. Um clique duplo devolve
      // o mesmo pedido duas vezes (chave idempotente): só o primeiro retorno arruma a casa.
      if (created.current) return;
      created.current = true;
      leaving.current = true;
      clearWork(ref);
      if (draftId)
        void api
          .deleteDraft(draftId)
          .catch(() => undefined)                 // já apagado: nada a fazer
          .finally(() => void qc.invalidateQueries({ queryKey: keys.drafts }));
      qc.setQueryData(keys.ad(ad.id), ad);
      void qc.invalidateQueries({ queryKey: keys.ads });
      void qc.invalidateQueries({ queryKey: keys.account });
      toast.success(t("create.review.started"));
      void nav(`/anuncio/${ad.id}`);
    },
  });

  const plan = acc.conta.plano!;
  const sample = t("create.voice.sample", { lng: d.idioma });
  const go = (i: number) => {
    if (!canGo(i)) return;
    setStep(i);
    globalThis.scrollTo?.({ top: 0, behavior: "smooth" });
  };
  const voiceName = eligibleVoices.find((v) => v.id === d.voz)?.nome ?? "";
  const langName = acc.idiomas?.[d.idioma] ?? d.idioma;
  const captionBg = d.mode ? exampleMedia(d.mode).poster : exampleMedia("pov_review").poster;

  const content = [
    // 1. produto e modo
    <div key="setup" className="space-y-5">
      <Card title={t("create.product.title")} hint={t("create.product.subtitle")}>
        <UploadZone
          label={t("create.product.photo")}
          hint={fashion ? t("create.fashion.photoHint") : t("create.product.photoHint")}
          value={d.foto}
          onChange={(u) => set("foto", u)}
          required
          testId="upload-photo"
        />
        {d.foto && d.foto === d.foto_demo && (
          <p className="mt-3 flex items-start gap-2 rounded-xl bg-warning-soft p-3 text-[13px] text-warning" data-testid="demo-photo-notice">
            <Info className="mt-0.5 size-4 shrink-0" aria-hidden /> {t("create.product.demoPhoto")}
          </p>
        )}
        {d.origem && d.origem !== "demonstracao" && d.origem_nome && (
          <p className="mt-3 text-2xs text-muted-foreground" data-testid="import-origin">
            {t("create.product.importedFrom", { site: d.origem_nome })}
          </p>
        )}
      </Card>

      <Card title={t("modes.title")} hint={t("modes.subtitle")}>
        <ModeGallery value={d.mode} onChange={(m: ModeKey) => set("mode", m)} />
        {!isDesktop && d.mode && (
          <div className="mt-5 border-t border-border pt-5">
            <ModePhone d={d} className="mx-auto max-w-[220px]" />
            <p className="mt-2.5 text-center text-2xs text-muted-foreground" data-testid="preview-label">
              {t("create.preview.exampleLabel")}
            </p>
          </div>
        )}
      </Card>

      <Card title={t("create.product.extraTitle")} hint={t("create.product.extraHint")}>
        {/* mesmo visual do envio principal; um campo ocupa a largura toda (sem coluna vazia), dois dividem a linha
            só quando o CONTÊINER tem espaço */}
        <div className="@container">
        <div
          className={cn("grid gap-4", usesPackaging(d.mode) && "@2xl:grid-cols-2")}
          data-testid="extra-photos"
          data-count={usesPackaging(d.mode) ? 2 : 1}
        >
          {usesPackaging(d.mode) && (
            <UploadZone
              label={t("create.product.packaging")}
              hint={t("create.product.packagingHint")}
              value={d.embalagem}
              onChange={(u) => set("embalagem", u)}
              badge={d.mode === "pov_unboxing" ? t("create.product.packagingRecommended") : t("common.optional")}
              testId="upload-packaging"
            />
          )}
          <UploadZone
            label={t("create.product.reference")}
            hint={fashion ? t("create.fashion.referenceHint") : t("create.product.referenceHint")}
            value={d.referencia}
            onChange={(u) => set("referencia", u)}
            badge={t("common.optional")}
            testId="upload-reference"
          />
        </div>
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
              [t("create.review.duration"), summary.data ? t("common.seconds", { n: summary.data.duracao_s }) : t("common.seconds", { n: plan.duracao_s })],
              [t("create.review.format"), t("create.review.formatValue")],
              [t("create.review.language"), langName],
              ...(fashion
                ? [
                    [t("create.review.fashionStyle"), t(`create.fashion.styles.${d.estilo_moda}.name`)],
                    [t("create.review.person"), d.pessoa ? t("create.review.personAuthorized") : `${t("create.review.personFictional")} · ${d.pessoa_moda ? t(`create.fashion.wearers.${d.pessoa_moda}`) : "—"}`],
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
  const blocked = !valid[step] ? (step === 0 ? (!d.foto ? t("create.product.required") : t("modes.required")) : fashion ? (d.pessoa ? t("create.fashion.authorizationRequired") : t("create.fashion.wearerRequired")) : t("create.voice.voiceRequired")) : "";
  return (
    <div lang={i18n.language}>
      {/* só a etapa atual aparece; a sequência continua a mesma (sem linha do tempo de etapas) */}
      <PageHeader title={t(`create.steps.${STEPS[step] ?? "setup"}`)} />
      <ExitDialog
        open={blocker.state === "blocked"}
        saving={saveAsDraft.isPending}
        error={saveAsDraft.isError ? errorMessage(saveAsDraft.error, t) : ""}
        onSave={() => saveAsDraft.mutate()}
        onStay={() => {
          saveAsDraft.reset();
          if (blocker.state === "blocked") blocker.reset();
        }}
        onLeave={leaveWithoutSaving}
      />
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_288px] xl:grid-cols-[minmax(0,1fr)_304px]">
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
            {step > 0 ? (
              <Button variant="ghost" onClick={() => go(step - 1)} data-testid="back">
                <ArrowLeft aria-hidden /> {t("create.back")}
              </Button>
            ) : (
              <span />
            )}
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
        {isDesktop && (
        <SidePanel
          d={d}
          narration={narration}
          voiceName={voiceName}
          duration={summary.data?.duracao_s ?? plan.duracao_s}
          left={acc.conta.videos_restantes}
          langName={langName}
        />
        )}
      </div>
    </div>
  );
}
