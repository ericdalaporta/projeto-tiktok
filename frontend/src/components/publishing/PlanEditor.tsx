import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, Film, Loader2, RotateCw, Sparkles } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { toast } from "sonner";
import { errorMessage } from "@/components/layout/States";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { keys, useAd, useAds } from "@/hooks/queries";
import { formatDate, timeZone } from "@/lib/format";
import { dayKey, localParts, parseTags, planText, suggestedTime, TAGS_MAX, TAGS_MIN, TEXT_MAX, toUtcIso, utf16Length } from "@/lib/plans";
import { cn } from "@/lib/utils";
import { api, newKey } from "@/services/api";
import type { PublicationPlan } from "@/types/api";
import { CopyButton } from "./CopyButton";

interface Fields {
  video: string;
  date: string;
  time: string;
  legenda: string;
  tags: string;
}

function tomorrow(): string {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  return dayKey(d);
}

function initial(plan: PublicationPlan | null | undefined, videoId: string | undefined, day: string | undefined): Fields {
  if (plan) return { video: plan.video, ...localParts(plan.quando), legenda: plan.legenda, tags: plan.hashtags.join(" ") };
  const date = day && day >= dayKey(new Date()) ? day : tomorrow();
  return { video: videoId ?? "", date, time: suggestedTime(date), legenda: "", tags: "" };
}

/** O editor da publicação planejada (o ÚNICO lugar onde a descrição e as hashtags são editadas). Serve aos dois
 *  caminhos: do vídeo (Meus vídeos → Planejar publicação) e do calendário (dia → escolher um vídeo pronto). Salvar
 *  não publica nada e não usa a franquia. */
export function PlanEditor({
  open,
  onOpenChange,
  plan,
  videoId,
  day,
  onSaved,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  plan?: PublicationPlan | null;
  videoId?: string;
  day?: string;
  onSaved?: (p: PublicationPlan) => void;
}) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const ads = useAds();
  const [f, setF] = useState<Fields>(() => initial(plan, videoId, day));
  const [start, setStart] = useState<Fields>(f);
  const [touchedText, setTouchedText] = useState(false);
  const [ask, setAsk] = useState(false);
  const [error, setError] = useState("");
  const key = useRef(newKey("plano"));

  // cada abertura começa do zero (ou do plano escolhido). Só a abertura e o id importam: o plano recarregado em
  // segundo plano não apaga o que o cliente está digitando.
  const planRef = useRef(plan);
  planRef.current = plan;
  const planId = plan?.id;
  useEffect(() => {
    if (!open) return;
    const i = initial(planRef.current, videoId, day);
    setF(i);
    setStart(i);
    setTouchedText(!!planRef.current);
    setAsk(false);
    setError("");
  }, [open, planId, videoId, day]);

  const ready = useMemo(() => (ads.data?.anuncios ?? []).filter((a) => a.estado === "pronto" && !!a.video), [ads.data]);
  const ad = useAd(f.video, open && !!f.video);

  // texto inicial: o do vídeo escolhido (sugestão ou o que o cliente já ajustou), enquanto ninguém mexeu no texto
  useEffect(() => {
    if (!open || touchedText || !ad.data || ad.data.id !== f.video) return;
    const next = { legenda: ad.data.legenda, tags: ad.data.hashtags.join(" ") };
    setF((x) => ({ ...x, ...next }));
    if (!plan) setStart((x) => (x.video === ad.data!.id ? { ...x, ...next } : x));
  }, [open, ad.data, f.video, touchedText, plan]);

  const tags = parseTags(f.tags);
  const text = planText(f.legenda, tags);
  const length = utf16Length(text);
  const iso = toUtcIso(f.date, f.time);
  const dirty = (Object.keys(f) as (keyof Fields)[]).some((k) => f[k] !== start[k]);
  const selected = ready.find((a) => a.id === f.video);
  const thumb = selected?.capa || selected?.foto || plan?.video_info.capa || plan?.video_info.foto || "";

  const timeChanged = !plan || f.date !== start.date || f.time !== start.time;

  function validate(): string {
    if (!f.video) return t("planning.errors.video");
    if (!iso) return t("planning.errors.when");
    // a hora que já passou só é recusada se mudou: corrigir o texto na hora de publicar continua possível
    if (timeChanged && new Date(iso).getTime() < Date.now() - 60_000) return t("planning.errors.past");
    if (tags.length > TAGS_MAX) return t("planning.errors.tooManyTags", { max: TAGS_MAX });
    if (length > TEXT_MAX) return t("planning.errors.tooLong", { max: TEXT_MAX });
    return "";
  }

  const save = useMutation({
    mutationFn: () => {
      const body = { video: f.video, quando: iso, fuso: timeZone(), legenda: f.legenda.trim(), hashtags: tags };
      if (!plan) return api.createPlan({ ...body, chave: key.current });
      // editar: a hora só vai se mudou (corrigir o texto de um plano cuja hora passou continua possível)
      const { quando, fuso, ...texto } = body;
      return api.editPlan(plan.id, timeChanged ? body : texto);
    },
    onSuccess: (p) => {
      key.current = newKey("plano");
      void qc.invalidateQueries({ queryKey: keys.plans });
      toast.success(t(plan ? "planning.updated" : "planning.saved", { date: formatDate(p.quando, true) }));
      onSaved?.(p);
      onOpenChange(false);
    },
  });

  function submit() {
    const e = validate();
    setError(e);
    if (!e) save.mutate();
  }
  function restore() {
    const s = ad.data?.sugestao ?? (ad.data ? { legenda: ad.data.legenda, hashtags: ad.data.hashtags } : null);
    if (!s) return;
    setTouchedText(true);
    setF((x) => ({ ...x, legenda: s.legenda, tags: s.hashtags.join(" ") }));
  }
  function requestClose(next: boolean) {
    if (next) return onOpenChange(true);
    if (save.isPending) return;
    if (dirty && !ask) return setAsk(true);
    onOpenChange(false);
  }

  return (
    <Dialog open={open} onOpenChange={requestClose}>
      <DialogContent
        className="max-h-[100dvh] overflow-y-auto max-sm:inset-0 max-sm:top-0 max-sm:left-0 max-sm:h-[100dvh] max-sm:max-w-none max-sm:translate-x-0 max-sm:translate-y-0 max-sm:rounded-none sm:max-h-[92dvh] sm:max-w-xl"
        data-testid="plan-editor"
      >
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <CalendarClock className="size-4.5 text-muted-foreground" aria-hidden /> {t(plan ? "planning.editTitle" : "planning.newTitle")}
          </DialogTitle>
          <DialogDescription>{t("planning.editorHint")}</DialogDescription>
        </DialogHeader>

        <div className="space-y-5">
          <div className="flex items-start gap-3">
            <div className="relative aspect-[9/16] w-14 shrink-0 overflow-hidden rounded-lg border border-border bg-surface-2">
              {thumb ? <img src={thumb} alt="" className="h-full w-full object-cover" /> : <Film className="absolute inset-0 m-auto size-4 text-muted-foreground" aria-hidden />}
            </div>
            <div className="min-w-0 flex-1 space-y-1.5">
              <Label htmlFor="plan-video">{t("planning.video")}</Label>
              {ads.isPending ? (
                <div className="h-9 animate-pulse rounded-lg bg-surface-2" />
              ) : ready.length === 0 && !plan ? (
                <p className="text-[13px] text-muted-foreground" data-testid="plan-no-videos">
                  {t("planning.noReady")}{" "}
                  <Link to="/criar" className="font-medium text-foreground underline underline-offset-2">
                    {t("nav.create")}
                  </Link>
                </p>
              ) : (
                <Select
                  value={f.video}
                  onValueChange={(v) => setF((x) => ({ ...x, video: v }))}
                  disabled={!!plan && !plan.editavel}
                >
                  <SelectTrigger id="plan-video" className="w-full" data-testid="plan-video">
                    <SelectValue placeholder={t("planning.pickVideo")} />
                  </SelectTrigger>
                  <SelectContent>
                    {ready.map((a) => (
                      <SelectItem key={a.id} value={a.id}>
                        {a.nome}
                      </SelectItem>
                    ))}
                    {plan && !ready.some((a) => a.id === plan.video) && <SelectItem value={plan.video}>{plan.video_info.nome ?? "—"}</SelectItem>}
                  </SelectContent>
                </Select>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="plan-date">{t("planning.date")}</Label>
              <Input id="plan-date" type="date" value={f.date} min={dayKey(new Date())} onChange={(e) => setF((x) => ({ ...x, date: e.target.value }))} data-testid="plan-date" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="plan-time">{t("planning.time")}</Label>
              <Input id="plan-time" type="time" value={f.time} onChange={(e) => setF((x) => ({ ...x, time: e.target.value }))} data-testid="plan-time" />
            </div>
            <p className="col-span-2 -mt-1 text-2xs text-subtle-foreground" data-testid="plan-timezone">
              {t("planning.timezone", { tz: timeZone() })}
            </p>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-baseline justify-between gap-2">
              <Label htmlFor="plan-text">{t("planning.description")}</Label>
              <span className={cn("tabular text-2xs", length > TEXT_MAX ? "text-danger" : "text-subtle-foreground")} data-testid="plan-count">
                {length}/{TEXT_MAX}
              </span>
            </div>
            <Textarea
              id="plan-text"
              rows={5}
              value={f.legenda}
              onChange={(e) => {
                setTouchedText(true);
                setF((x) => ({ ...x, legenda: e.target.value }));
              }}
              aria-describedby="plan-text-hint"
              data-testid="plan-text"
            />
            <p id="plan-text-hint" className="text-2xs text-subtle-foreground">
              {t("planning.descriptionHint")}
            </p>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="plan-tags">{t("planning.hashtags")}</Label>
            <Input
              id="plan-tags"
              value={f.tags}
              placeholder="#achadinhos #casa"
              onChange={(e) => {
                setTouchedText(true);
                setF((x) => ({ ...x, tags: e.target.value }));
              }}
              aria-describedby="plan-tags-hint"
              data-testid="plan-tags"
            />
            <p id="plan-tags-hint" className={cn("text-2xs", tags.length > TAGS_MAX ? "text-danger" : tags.length < TAGS_MIN ? "text-warning" : "text-subtle-foreground")}>
              {t("planning.hashtagsHint", { min: TAGS_MIN, max: TAGS_MAX, count: tags.length })}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" size="sm" variant="ghost" onClick={restore} disabled={!ad.data} data-testid="plan-restore">
              <RotateCw aria-hidden /> {t("video.restoreText")}
            </Button>
            <CopyButton text={text} label={t("planning.copy")} testId="plan-copy" />
          </div>
          <p className="flex items-start gap-2 rounded-xl bg-surface-2 p-3 text-xs text-muted-foreground">
            <Sparkles className="mt-0.5 size-3.5 shrink-0" aria-hidden /> {t("planning.aiNote")}
          </p>

          {(error || save.isError) && (
            <p role="alert" className="text-[13px] text-danger" data-testid="plan-error">
              {error || errorMessage(save.error, t)}
            </p>
          )}
        </div>

        {/* fica sempre à vista em telas baixas (1366×768): o conteúdo rola por trás */}
        <DialogFooter className="sticky bottom-0 z-10 -mx-6 -mb-6 gap-2 border-t border-border bg-[var(--card-surface)] px-6 py-4 max-sm:pb-[max(1rem,env(safe-area-inset-bottom))]">
          {ask ? (
            <div className="flex w-full flex-wrap items-center justify-end gap-2" data-testid="plan-discard-ask">
              <span className="mr-auto text-[13px] font-medium">{t("planning.discardAsk")}</span>
              <Button type="button" variant="outline" onClick={() => setAsk(false)}>
                {t("planning.keepEditing")}
              </Button>
              <Button type="button" variant="destructive" onClick={() => onOpenChange(false)} data-testid="plan-discard">
                {t("planning.discard")}
              </Button>
            </div>
          ) : (
            <>
              <Button type="button" variant="ghost" onClick={() => requestClose(false)} disabled={save.isPending}>
                {t("common.cancel")}
              </Button>
              <Button type="button" onClick={submit} disabled={save.isPending || (!!plan && !plan.editavel)} data-testid="plan-save">
                {save.isPending && <Loader2 className="animate-spin" aria-hidden />} {t(plan ? "common.save" : "planning.save")}
              </Button>
            </>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
