import { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { ArrowLeft, CalendarPlus, Check, ChevronRight, Download, FlaskConical, Info, Loader2, RotateCw, Star } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useParams } from "react-router";
import { toast } from "sonner";
import { errorMessage, ErrorState, PageSkeleton } from "@/components/layout/States";
import { PhoneFrame } from "@/components/media/Phone";
import { AdMenu } from "@/components/media/AdMenu";
import { StatusBadge } from "@/components/media/Thumb";
import { VideoPlayer } from "@/components/media/VideoPlayer";
import { CopyButton } from "@/components/publishing/CopyButton";
import { DraftUploadPanel } from "@/components/publishing/DraftUploadPanel";
import { PlanStateBadge } from "@/components/publishing/PlanDetail";
import { PlanEditor } from "@/components/publishing/PlanEditor";
import { postText, SharePanel } from "@/components/publishing/SharePanel";
import { PublishPanel } from "@/components/publishing/PublishPanel";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { keys, useAccount, useAd, useDraftUploads, usePlans } from "@/hooks/queries";
import { api, newKey } from "@/services/api";
import type { Ad, CaptionStyle } from "@/types/api";
import { formatDate, formatSeconds } from "@/lib/format";
import { dayKey } from "@/lib/plans";
import { cn } from "@/lib/utils";

function Progress({ ad }: { ad: Ad }) {
  const { t } = useTranslation();
  const done = ad.etapas.filter((e) => e.estado === "feito").length;
  const pct = Math.round(((done + 0.5) / Math.max(1, ad.etapas.length)) * 100);
  return (
    <div className="grid gap-8 lg:grid-cols-[300px_minmax(0,1fr)]">
      <PhoneFrame className="mx-auto max-w-[280px]">
        {ad.foto && <img src={ad.foto} alt="" className="absolute inset-0 h-full w-full object-contain opacity-60" />}
        <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-black/30" />
        <motion.div
          className="absolute inset-x-0 h-24 bg-gradient-to-b from-transparent via-white/15 to-transparent"
          animate={{ top: ["-20%", "100%"] }}
          transition={{ duration: 2.4, repeat: Infinity, ease: "linear" }}
          aria-hidden
        />
      </PhoneFrame>
      <div className="space-y-6">
        <div className="space-y-2">
          <h1 className="text-[26px] font-semibold">{t("video.producing")}</h1>
          <p className="text-muted-foreground">{t("video.producingHint")}</p>
          {ad.fila && (
            <p className="text-[13px] text-muted-foreground" data-testid="queued" role="status">
              {t("video.queued", { n: ad.fila.posicao })}
            </p>
          )}
        </div>
        <div className="h-1.5 overflow-hidden rounded-full bg-surface-3" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
          <motion.div className="h-full rounded-full bg-tint" animate={{ width: `${pct}%` }} transition={{ duration: 0.6 }} />
        </div>
        <ol className="space-y-1" data-testid="steps">
          {ad.etapas.map((e) => (
            <li
              key={e.id}
              data-step={e.id}
              data-state={e.estado}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2.5 text-[14px] transition-colors",
                e.estado === "atual" && "bg-surface font-medium shadow-xs hairline",
                e.estado === "pendente" && "text-muted-foreground",
              )}
            >
              <span
                className={cn(
                  "grid size-6 shrink-0 place-items-center rounded-full",
                  e.estado === "feito" && "bg-foreground text-background",
                  e.estado === "atual" && "bg-tint-soft text-foreground",
                  e.estado === "pendente" && "border border-border-strong",
                )}
              >
                {e.estado === "feito" ? (
                  <Check className="size-3.5" strokeWidth={3} aria-hidden />
                ) : e.estado === "atual" ? (
                  <Loader2 className="size-3.5 animate-spin" aria-hidden />
                ) : null}
              </span>
              {t(`video.steps.${e.id}`)}
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 py-2 text-[13px]">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="text-right font-medium">{value}</dd>
    </div>
  );
}

/** A sugestão do texto do post, só para ver e copiar. Quem edita a descrição e as hashtags é o editor da publicação
 *  planejada (cada publicação guarda o próprio texto): aqui não há um segundo editor concorrendo. */
function PostSuggestion({ ad, onPlan }: { ad: Ad; onPlan: () => void }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  // volta à sugestão guardada no servidor: sem IA, sem custo, sem franquia
  const restore = useMutation({
    mutationFn: () => api.editAd(ad.id, { restaurar_texto: true }),
    onSuccess: (a) => qc.setQueryData(keys.ad(ad.id), (old: Ad | undefined) => ({ ...old, ...a })),
  });
  return (
    <section className="space-y-3 card p-5" aria-labelledby="post-title" data-testid="post-suggestion">
      <div className="space-y-1">
        <h2 id="post-title" className="text-[14px] font-semibold">
          {t("video.postSuggestion")}
        </h2>
        <p className="text-xs text-muted-foreground">{t("video.postSuggestionHint")}</p>
      </div>
      <p className="text-[13.5px] leading-relaxed whitespace-pre-line" data-testid="post-text">
        {ad.legenda || "—"}
      </p>
      {ad.hashtags.length > 0 && (
        <p className="flex flex-wrap gap-1.5" aria-label={t("planning.hashtags")}>
          {ad.hashtags.map((h) => (
            <span key={h} className="rounded-full bg-surface-2 px-2 py-0.5 text-xs text-info">
              {h}
            </span>
          ))}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-2 pt-1">
        <Button onClick={onPlan} data-testid="plan-from-video">
          <CalendarPlus aria-hidden /> {t("planning.newTitle")}
        </Button>
        <CopyButton text={postText(ad)} label={t("share.copy")} testId="post-copy" size="default" />
        {ad.texto_editado && (
          <Button size="sm" variant="ghost" onClick={() => restore.mutate()} disabled={restore.isPending} title={t("video.restoreTextHint")} data-testid="post-restore">
            <RotateCw aria-hidden /> {t("video.restoreText")}
          </Button>
        )}
      </div>
      {restore.isError && <p className="text-xs text-danger">{errorMessage(restore.error, t)}</p>}
    </section>
  );
}

/** As publicações planejadas deste vídeo (abrem em Publicações). */
function VideoPlans({ ad }: { ad: Ad }) {
  const { t } = useTranslation();
  const plans = usePlans();
  const mine = (plans.data?.planos ?? []).filter((p) => p.video === ad.id && p.estado !== "cancelado");
  if (!mine.length) return null;
  return (
    <section className="space-y-2 card p-5" data-testid="video-plans">
      <p className="text-[14px] font-semibold">{t("planning.ofThisVideo")}</p>
      <ul className="divide-y divide-border">
        {mine.map((p) => (
          <li key={p.id} className="flex items-center gap-3 py-2 text-[13px]" data-testid="video-plan" data-state={p.estado}>
            <span className="tabular flex-1 text-muted-foreground">{formatDate(p.quando, true)}</span>
            <PlanStateBadge state={p.estado} />
            <Link to={`/publicacoes?plano=${encodeURIComponent(p.id)}&dia=${dayKey(new Date(p.quando))}`} className="touch-link text-xs font-medium hover:underline">
              {t("planning.open")}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

function CaptionStylePicker({ ad }: { ad: Ad }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const change = useMutation({
    mutationFn: (s: CaptionStyle) => api.editAd(ad.id, { estilo_legenda: s }),
    onSuccess: (a) => qc.setQueryData(keys.ad(ad.id), (old: Ad | undefined) => ({ ...old, ...a })),
  });
  if (!ad.legendas) return null;
  return (
    <section className="space-y-2 card p-5">
      <p className="text-[14px] font-semibold">{t("video.captionStyle")}</p>
      <p className="text-xs text-muted-foreground">{t("video.captionStyleHint")}</p>
      <div className="flex flex-wrap gap-1.5 pt-1">
        {(Object.keys(ad.estilos_legenda) as CaptionStyle[]).map((s) => (
          <button
            key={s}
            onClick={() => s !== ad.estilo_legenda && change.mutate(s)}
            disabled={change.isPending}
            aria-pressed={ad.estilo_legenda === s}
            className={cn(
              "h-8 rounded-full border px-3 text-xs font-medium transition-colors",
              ad.estilo_legenda === s ? "border-foreground bg-foreground text-background" : "border-border hover:border-border-strong",
            )}
          >
            {t(`create.captionStyles.${s}`)}
          </button>
        ))}
      </div>
      {change.isError && <p className="text-xs text-danger">{errorMessage(change.error, t)}</p>}
    </section>
  );
}

/** Avaliação do vídeo: guardada para escolher melhor modelos e modos nas próximas produções. Não treina modelo nenhum. */
function RatingForm({ ad, problems }: { ad: Ad; problems: Record<string, string> }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [stars, setStars] = useState(ad.avaliacao?.estrelas ?? 0);
  const [picked, setPicked] = useState<string[]>(ad.avaliacao?.problemas ?? []);
  const [comment, setComment] = useState(ad.avaliacao?.comentario ?? "");
  const [editing, setEditing] = useState(!ad.avaliacao);
  const send = useMutation({
    mutationFn: () => api.rate(ad.id, { estrelas: stars, problemas: picked, comentario: comment }),
    onSuccess: (a) => {
      qc.setQueryData(keys.ad(ad.id), (old: Ad | undefined) => ({ ...old, ...a }));
      setEditing(false);
      toast.success(t("video.rating.thanks"));
    },
  });
  return (
    <section className="space-y-3 card p-5" data-testid="rating">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[14px] font-semibold">{t("video.rating.title")}</p>
          <p className="text-xs text-muted-foreground">{t("video.rating.hint")}</p>
        </div>
        {!editing && (
          <Button variant="ghost" size="xs" onClick={() => setEditing(true)}>
            {t("common.edit")}
          </Button>
        )}
      </div>
      <div role="radiogroup" aria-label={t("video.rating.title")} className="flex gap-1">
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n}
            type="button"
            role="radio"
            aria-checked={stars === n}
            aria-label={t("video.rating.stars", { count: n })}
            disabled={!editing}
            onClick={() => setStars(n)}
            className="grid size-8 place-items-center rounded-md text-muted-foreground transition-colors hover:text-foreground disabled:hover:text-muted-foreground [@media(pointer:coarse)]:size-10"
          >
            <Star className={cn("size-5", n <= stars && "fill-foreground text-foreground")} aria-hidden />
          </button>
        ))}
      </div>
      {editing && stars > 0 && (
        <>
          {stars <= 4 && (
            <div className="space-y-2">
              <p className="text-xs font-medium">{t("video.rating.problems")}</p>
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(problems).map(([k, label]) => (
                  <button
                    key={k}
                    type="button"
                    aria-pressed={picked.includes(k)}
                    onClick={() => setPicked((x) => (x.includes(k) ? x.filter((y) => y !== k) : [...x, k]))}
                    className={cn(
                      "h-7 rounded-full border px-2.5 text-xs font-medium transition-colors",
                      picked.includes(k) ? "border-foreground bg-foreground text-background" : "border-border text-muted-foreground hover:text-foreground",
                    )}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
          )}
          <Textarea rows={2} value={comment} maxLength={500} placeholder={t("video.rating.commentPh")} onChange={(e) => setComment(e.target.value)} aria-label={t("video.rating.comment")} />
          <div className="flex items-center justify-end gap-2">
            {send.isError && <span className="text-xs text-danger">{errorMessage(send.error, t)}</span>}
            <Button size="sm" onClick={() => send.mutate()} disabled={send.isPending} data-testid="rating-send">
              {t("video.rating.send")}
            </Button>
          </div>
        </>
      )}
      {!editing && ad.avaliacao && <p className="text-xs text-muted-foreground">{t("video.rating.saved")}</p>}
    </section>
  );
}

function Regenerate({ ad, label, variant = "outline" }: { ad: Ad; label: string; variant?: "outline" | "default" }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const key = useRef(newKey("tentar"));
  const [open, setOpen] = useState(false);
  const retry = useMutation({
    mutationFn: () => api.retry(ad.id, key.current),
    onSuccess: (a) => {
      key.current = newKey("tentar");
      setOpen(false);
      qc.setQueryData(keys.ad(ad.id), a);
      void qc.invalidateQueries({ queryKey: keys.account });
      void qc.invalidateQueries({ queryKey: keys.ads });
    },
  });
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant={variant} data-testid="regenerate">
          <RotateCw aria-hidden /> {label}
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("video.regenerateTitle")}</DialogTitle>
          <DialogDescription>{t("video.regenerateBody")}</DialogDescription>
        </DialogHeader>
        {retry.isError && <p className="text-[13px] text-danger">{errorMessage(retry.error, t)}</p>}
        <DialogFooter>
          <DialogClose asChild>
            <Button variant="ghost">{t("common.cancel")}</Button>
          </DialogClose>
          <Button onClick={() => retry.mutate()} disabled={retry.isPending} data-testid="regenerate-confirm">
            {retry.isPending && <Loader2 className="animate-spin" aria-hidden />}
            {t("video.regenerateConfirm")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function VideoPage() {
  const { id = "" } = useParams();
  const { t } = useTranslation();
  const { hash } = useLocation();
  const q = useAd(id);
  const account = useAccount();
  const [version, setVersion] = useState<number | null>(null);
  const [planning, setPlanning] = useState(false);
  const uploads = useDraftUploads(id, q.data?.estado === "pronto");
  const realPerson = uploads.data?.pessoa_real ?? false;
  useEffect(() => {
    if (hash === "#publicar" && q.data?.estado === "pronto") document.getElementById("publicar")?.scrollIntoView({ block: "start" });
  }, [hash, q.data?.estado]);

  if (q.isPending) return <PageSkeleton />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />;
  const ad = q.data;

  const back = (
    <Link to="/meus-videos" className="touch-link mb-5 inline-flex items-center gap-1.5 text-[13px] font-medium text-muted-foreground hover:text-foreground">
      <ArrowLeft className="size-4" aria-hidden /> {t("video.back")}
    </Link>
  );

  if (ad.estado === "produzindo") {
    return (
      <div>
        {back}
        <Progress ad={ad} />
      </div>
    );
  }

  // vídeo que não terminou nunca toca: só o pronto tem player
  const versions = ad.versoes ?? [];
  const playable = ad.estado === "pronto" && !!ad.video;
  const src = playable ? (version !== null ? versions.find((v) => v.n === version)?.url : undefined) ?? ad.video! : "";

  return (
    <div>
      {back}
      <div className="grid gap-8 lg:grid-cols-[minmax(280px,360px)_minmax(0,1fr)]">
        <div className="space-y-3 lg:sticky lg:top-8 lg:self-start">
          <PhoneFrame className="mx-auto max-w-[min(360px,calc((100dvh-13rem)*0.5625))]">
            {playable ? (
              <VideoPlayer src={src} poster={ad.capa ?? undefined} label={ad.nome} />
            ) : (
              ad.foto && <img src={ad.foto} alt="" className="absolute inset-0 h-full w-full object-contain opacity-50 grayscale" />
            )}
          </PhoneFrame>
          {ad.demonstracao && <p className="text-center text-xs text-muted-foreground">{t("video.demoVideo")}</p>}
          {playable && versions.length > 1 && (
            <div className="card p-3" data-testid="versions">
              <p className="mb-2 px-1 text-xs font-semibold">{t("video.versions")}</p>
              <ul className="space-y-0.5">
                {[...versions].reverse().map((v) => {
                  const cur = (version ?? versions[versions.length - 1]!.n) === v.n;
                  return (
                    <li key={v.n}>
                      <button
                        type="button"
                        onClick={() => setVersion(v.n)}
                        aria-pressed={cur}
                        className={cn("touch-link flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-[13px]", cur ? "bg-surface-2 font-medium" : "text-muted-foreground hover:text-foreground")}
                      >
                        {t("video.version", { n: v.n })}
                        <span className="text-2xs">{formatDate(v.em, true)}</span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
        </div>

        <div className="min-w-0 space-y-5">
          <header className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge state={ad.estado} className="border border-border shadow-none" />
              <span className="text-xs text-muted-foreground">{formatDate(ad.criado, true)}</span>
            </div>
            <div className="flex items-start justify-between gap-3">
              <h1 className="text-[26px] leading-tight font-semibold break-words">{ad.nome}</h1>
              <AdMenu ad={ad} inPage />
            </div>
            {playable && (
              <div className="flex flex-wrap gap-2">
                <Button asChild>
                  <a href={src} download={ad.arquivo} data-testid="download">
                    <Download aria-hidden /> {t("video.download")}
                  </a>
                </Button>
                <Regenerate ad={ad} label={t("video.regenerate")} />
              </div>
            )}
          </header>

          {ad.estado === "falhou" && (
            <div role="alert" className="space-y-3 rounded-2xl border border-border bg-danger-soft p-5">
              <p className="font-semibold text-danger">{t("video.failed")}</p>
              <p className="text-[13px]">{ad.erro || t("video.failedHint")}</p>
              <Regenerate ad={ad} label={t("video.retry")} variant="default" />
            </div>
          )}
          {ad.falas_mudaram && <p className="rounded-xl bg-info-soft p-3 text-[13px] text-info">{t("video.scriptChanged")}</p>}

          {ad.estado === "pronto" && (
            <>
              <PostSuggestion ad={ad} onPlan={() => setPlanning(true)} />
              <VideoPlans ad={ad} />
              <div id="publicar" className="scroll-mt-8 space-y-5">
                <SharePanel key={src} src={src} filename={ad.arquivo} text={postText(ad)} cartWarning={!!ad.chamada_carrinho} realPerson={realPerson} />
              </div>
              <CaptionStylePicker ad={ad} />
              <RatingForm ad={ad} problems={account.data?.problemas ?? {}} />
              <details className="group card" data-testid="sim-section">
                <summary className="flex cursor-pointer list-none items-center gap-2 px-5 py-4 text-[14px] font-semibold [&::-webkit-details-marker]:hidden">
                  <FlaskConical className="size-4 text-warning" aria-hidden /> {t("publishing.sim.title")}
                  <ChevronRight className="ml-auto size-4 text-muted-foreground transition-transform group-open:rotate-90" aria-hidden />
                </summary>
                <div className="space-y-5 border-t border-border p-5">
                  <p className="text-xs text-muted-foreground">{t("publishing.sim.videoHint")}</p>
                  <DraftUploadPanel ad={ad} />
                  <PublishPanel ad={ad} />
                </div>
              </details>
              <PlanEditor open={planning} onOpenChange={setPlanning} videoId={ad.id} />
            </>
          )}

          <section className="card p-5">
            <p className="mb-1 text-[14px] font-semibold">{t("video.details")}</p>
            <dl className="divide-y divide-border">
              <Detail label={t("video.mode")} value={t(`modes.${ad.modo}.name`, { defaultValue: ad.formato })} />
              <Detail label={t("video.language")} value={account.data?.idiomas?.[ad.idioma] ?? ad.idioma} />
              <Detail label={t("video.voice")} value={ad.narracao ? ad.voz.nome || "—" : t("create.review.noNarration")} />
              {ad.duracao_s ? <Detail label={t("video.duration")} value={formatSeconds(ad.duracao_s)} /> : null}
              <Detail label={t("create.review.captions")} value={ad.legendas ? t(`create.captionStyles.${ad.estilo_legenda}`) : t("create.review.noCaptions")} />
            </dl>
            {ad.avisos.length > 0 && (
              <div className="mt-3 rounded-xl bg-surface-2 p-3">
                <p className="mb-1 flex items-center gap-1.5 text-xs font-semibold">
                  <Info className="size-3.5" aria-hidden /> {t("video.notes")}
                </p>
                <ul className="space-y-1 text-xs text-muted-foreground">
                  {ad.avisos.map((a) => (
                    <li key={a}>{a}</li>
                  ))}
                </ul>
              </div>
            )}
            <p className="mt-3 text-xs text-muted-foreground">
              <span className="font-medium text-foreground">{t("video.aiLabel")}:</span> {ad.aviso_ia}
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
