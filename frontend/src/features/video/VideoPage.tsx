import { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { ArrowLeft, Check, Copy, Download, Info, Loader2, RotateCw, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router";
import { errorMessage, ErrorState, PageSkeleton } from "@/components/layout/States";
import { PhoneFrame } from "@/components/media/Phone";
import { StatusBadge } from "@/components/media/Thumb";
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { keys, useAccount, useAd } from "@/hooks/queries";
import { api, newKey } from "@/services/api";
import type { Ad, CaptionStyle } from "@/types/api";
import { formatDate, formatSeconds } from "@/lib/format";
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
        </div>
        <div className="h-1.5 overflow-hidden rounded-full bg-surface-3" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
          <motion.div className="h-full rounded-full bg-brand" animate={{ width: `${pct}%` }} transition={{ duration: 0.6 }} />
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
                  e.estado === "atual" && "bg-brand-soft text-brand-ink",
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

function PostEditor({ ad }: { ad: Ad }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [legenda, setLegenda] = useState(ad.legenda);
  const [tags, setTags] = useState(ad.hashtags.join(" "));
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    setLegenda(ad.legenda);
    setTags(ad.hashtags.join(" "));
  }, [ad.legenda, ad.hashtags]);
  const dirty = legenda !== ad.legenda || tags !== ad.hashtags.join(" ");
  const save = useMutation({
    mutationFn: () => api.editAd(ad.id, { legenda, hashtags: tags.split(/[\s,]+/).filter(Boolean) }),
    onSuccess: (a) => qc.setQueryData(keys.ad(ad.id), (old: Ad | undefined) => ({ ...old, ...a })),
  });
  return (
    <section className="space-y-3 rounded-2xl border border-border bg-surface p-5">
      <div className="space-y-1.5">
        <div className="flex items-center justify-between">
          <Label htmlFor="legenda" className="text-[14px] font-semibold">
            {t("video.post")}
          </Label>
          <Button
            variant="ghost"
            size="xs"
            onClick={() => {
              void navigator.clipboard?.writeText(`${legenda}\n\n${tags}`.trim()).then(() => {
                setCopied(true);
                setTimeout(() => setCopied(false), 1500);
              });
            }}
          >
            {copied ? <Check aria-hidden /> : <Copy aria-hidden />} {copied ? t("video.copied") : t("video.copy")}
          </Button>
        </div>
        <p className="text-xs text-muted-foreground">{t("video.postHint")}</p>
        <Textarea id="legenda" rows={4} value={legenda} maxLength={2000} onChange={(e) => setLegenda(e.target.value)} data-testid="post-text" />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="tags">{t("video.hashtags")}</Label>
        <Input id="tags" value={tags} placeholder={t("video.hashtagsPh")} onChange={(e) => setTags(e.target.value)} />
      </div>
      <div className="flex items-center justify-end gap-2">
        {save.isError && <span className="text-xs text-danger">{errorMessage(save.error, t)}</span>}
        {save.isSuccess && !dirty && <span className="text-xs text-success">{t("common.saved")}</span>}
        <Button size="sm" variant="outline" disabled={!dirty || save.isPending} onClick={() => save.mutate()} data-testid="post-save">
          {t("common.save")}
        </Button>
      </div>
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
    <section className="space-y-2 rounded-2xl border border-border bg-surface p-5">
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
  const nav = useNavigate();
  const qc = useQueryClient();
  const q = useAd(id);
  const account = useAccount();
  const del = useMutation({
    mutationFn: () => api.deleteAd(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: keys.ads });
      void nav("/meus-videos");
    },
  });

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

  return (
    <div>
      {back}
      <div className="grid gap-8 lg:grid-cols-[minmax(280px,380px)_minmax(0,1fr)]">
        <div className="space-y-4 lg:sticky lg:top-10 lg:self-start">
          <PhoneFrame className="mx-auto max-w-[380px]">
            {ad.video ? (
              <video
                key={ad.video}
                src={ad.video}
                poster={ad.capa ?? undefined}
                controls
                playsInline
                preload="metadata"
                className="absolute inset-0 h-full w-full bg-black object-contain"
                data-testid="player"
              />
            ) : (
              ad.foto && <img src={ad.foto} alt="" className="absolute inset-0 h-full w-full object-contain opacity-50" />
            )}
          </PhoneFrame>
          {ad.demonstracao && <p className="text-center text-xs font-medium text-warning">{t("video.demoVideo")}</p>}
        </div>

        <div className="min-w-0 space-y-6">
          <header className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge state={ad.estado} />
              <span className="text-xs text-muted-foreground">{formatDate(ad.criado, true)}</span>
            </div>
            <h1 className="text-[26px] leading-tight font-semibold break-words">{ad.nome}</h1>
            {ad.estado === "pronto" && ad.video && (
              <div className="flex flex-wrap gap-2">
                <Button asChild className="bg-brand text-brand-foreground hover:bg-brand-hover">
                  <a href={ad.video} download={ad.arquivo} data-testid="download">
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
              <PostEditor ad={ad} />
              <CaptionStylePicker ad={ad} />
              <PublishPanel ad={ad} />
            </>
          )}

          <section className="rounded-2xl border border-border bg-surface p-5">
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

          <Dialog>
            <DialogTrigger asChild>
              <Button variant="ghost" size="sm" className="text-muted-foreground hover:text-danger">
                <Trash2 aria-hidden /> {t("video.delete")}
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>{t("video.delete")}</DialogTitle>
                <DialogDescription>{t("video.deleteConfirm")}</DialogDescription>
              </DialogHeader>
              {del.isError && <p className="text-[13px] text-danger">{errorMessage(del.error, t)}</p>}
              <DialogFooter>
                <DialogClose asChild>
                  <Button variant="ghost">{t("common.cancel")}</Button>
                </DialogClose>
                <Button variant="destructive" onClick={() => del.mutate()} disabled={del.isPending}>
                  {t("common.remove")}
                </Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        </div>
      </div>
    </div>
  );
}
