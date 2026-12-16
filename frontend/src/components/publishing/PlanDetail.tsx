import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CalendarClock, Check, CircleSlash, Film, Pencil, Send, Share2, Undo2, XCircle } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { errorMessage } from "@/components/layout/States";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { keys } from "@/hooks/queries";
import { formatDate } from "@/lib/format";
import { planText } from "@/lib/plans";
import { cn } from "@/lib/utils";
import { api } from "@/services/api";
import type { PlanState, PublicationPlan } from "@/types/api";
import { CopyButton } from "./CopyButton";
import { SharePanel } from "./SharePanel";

export const PLAN_TONE: Record<PlanState, string> = {
  planejado: "bg-surface-3 text-foreground",
  pronto: "bg-tint-soft text-foreground",
  aguardando_tiktok: "bg-warning-soft text-warning",
  informado: "bg-success-soft text-success",
  confirmado: "bg-success text-white",
  falhou: "bg-danger-soft text-danger",
  cancelado: "bg-surface-2 text-muted-foreground",
};

export function PlanStateBadge({ state, className }: { state: PlanState; className?: string }) {
  const { t } = useTranslation();
  return (
    <span className={cn("inline-flex items-center rounded-full px-2 py-0.5 text-2xs font-semibold whitespace-nowrap", PLAN_TONE[state], className)} data-testid="plan-state" data-state={state}>
      {t(`planning.states.${state}`)}
    </span>
  );
}

type Action = "aguardando_tiktok" | "informado" | "falhou" | "planejado";
const ACTION_ICON: Record<Action, typeof Send> = { aguardando_tiktok: Send, informado: Check, falhou: XCircle, planejado: Undo2 };
const isAction = (s: PlanState): s is Action => s in ACTION_ICON;

/** Uma publicação planejada: ver, editar, levar ao TikTok (compartilhar com o texto DESTA publicação) e dizer o que
 *  aconteceu. A Cenara não publica e não confirma publicação: os estados vêm do que o cliente informa. */
export function PlanDetail({
  plan,
  open,
  onOpenChange,
  onEdit,
}: {
  plan: PublicationPlan | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onEdit: (p: PublicationPlan) => void;
}) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [sharing, setSharing] = useState(false);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const change = useMutation({
    mutationFn: (estado: PlanState) => (estado === "cancelado" ? api.cancelPlan(plan!.id) : api.setPlanState(plan!.id, estado)),
    onSuccess: () => {
      setConfirmCancel(false);
      void qc.invalidateQueries({ queryKey: keys.plans });
    },
  });
  if (!plan) return null;
  const v = plan.video_info;
  const thumb = v.capa || v.foto || "";
  const text = planText(plan.legenda, plan.hashtags);
  const canShare = v.pronto && !!v.video && ["planejado", "pronto", "aguardando_tiktok", "falhou"].includes(plan.estado);
  const actions = (plan.proximos ?? []).filter(isAction).filter((s) => !(s === "planejado" && plan.estado === "falhou"));

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) {
          setSharing(false);
          setConfirmCancel(false);
        }
        onOpenChange(o);
      }}
    >
      <DialogContent
        className="max-h-[100dvh] overflow-y-auto max-sm:inset-0 max-sm:top-0 max-sm:left-0 max-sm:h-[100dvh] max-sm:max-w-none max-sm:translate-x-0 max-sm:translate-y-0 max-sm:rounded-none sm:max-h-[92dvh] sm:max-w-xl"
        data-testid="plan-detail"
      >
        <DialogHeader>
          <DialogTitle className="pr-6">{v.nome ?? t("planning.deletedVideo")}</DialogTitle>
          <DialogDescription className="flex flex-wrap items-center gap-2">
            <CalendarClock className="size-3.5" aria-hidden /> {formatDate(plan.quando, true)}
            <PlanStateBadge state={plan.estado} />
          </DialogDescription>
        </DialogHeader>

        <div className="flex gap-4">
          <div className="relative aspect-[9/16] w-20 shrink-0 overflow-hidden rounded-xl border border-border bg-surface-2">
            {thumb ? <img src={thumb} alt="" className="h-full w-full object-cover" /> : <Film className="absolute inset-0 m-auto size-5 text-muted-foreground" aria-hidden />}
          </div>
          <div className="min-w-0 flex-1 space-y-2">
            <p className="text-2xs font-semibold tracking-wide text-muted-foreground uppercase">{t("planning.description")}</p>
            <p className="line-clamp-5 text-[13px] whitespace-pre-line" data-testid="plan-detail-text">
              {plan.legenda || "—"}
            </p>
            {plan.hashtags.length > 0 && <p className="text-[13px] text-info">{plan.hashtags.join(" ")}</p>}
          </div>
        </div>

        {plan.estado === "pronto" && <p className="rounded-xl bg-tint-soft p-3 text-[13px]">{t("planning.readyNote")}</p>}
        {plan.estado === "cancelado" && plan.motivo && <p className="rounded-xl bg-surface-2 p-3 text-[13px] text-muted-foreground">{plan.motivo}</p>}
        {v.existe && !v.pronto && plan.estado !== "cancelado" && (
          <p className="flex items-start gap-2 rounded-xl bg-warning-soft p-3 text-[13px] text-warning">
            <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden /> {t("planning.videoNotReady")}
          </p>
        )}

        <div className="flex flex-wrap gap-2">
          {canShare && (
            <Button onClick={() => setSharing((s) => !s)} aria-expanded={sharing} data-testid="plan-share">
              <Share2 aria-hidden /> {t("planning.share")}
            </Button>
          )}
          {plan.editavel && (
            <Button variant="outline" onClick={() => onEdit(plan)} data-testid="plan-edit">
              <Pencil aria-hidden /> {t("common.edit")}
            </Button>
          )}
          {/* com o painel aberto, o "Copiar" dele é o mesmo texto: um botão só */}
          {!(sharing && canShare) && <CopyButton text={text} label={t("planning.copy")} testId="plan-detail-copy" size="default" />}
        </div>

        {sharing && canShare && (
          <SharePanel key={v.video} src={v.video!} filename={v.arquivo ?? "video.mp4"} text={text} cartWarning={!!v.chamada_carrinho} realPerson={!!v.pessoa_real} />
        )}

        {actions.length > 0 && (
          <div className="space-y-2 border-t border-border pt-4" data-testid="plan-actions">
            <p className="text-[13px] font-semibold">{t("planning.whatHappened")}</p>
            <div className="flex flex-wrap gap-2">
              {actions.map((s) => {
                const Icon = ACTION_ICON[s];
                return (
                  <Button key={s} size="sm" variant="outline" onClick={() => change.mutate(s)} disabled={change.isPending} data-testid={`plan-to-${s}`}>
                    <Icon aria-hidden /> {t(`planning.actions.${s}`)}
                  </Button>
                );
              })}
            </div>
            <p className="text-2xs text-subtle-foreground">{t("planning.honest")}</p>
          </div>
        )}

        {(plan.proximos ?? []).includes("cancelado") && (
          <div className="flex flex-wrap items-center gap-2 border-t border-border pt-4">
            {confirmCancel ? (
              <>
                <span className="mr-auto text-[13px]">{t("planning.cancelAsk")}</span>
                <Button size="sm" variant="ghost" onClick={() => setConfirmCancel(false)}>
                  {t("planning.keep")}
                </Button>
                <Button size="sm" variant="destructive" onClick={() => change.mutate("cancelado")} disabled={change.isPending} data-testid="plan-cancel-confirm">
                  {t("planning.cancel")}
                </Button>
              </>
            ) : (
              <Button size="sm" variant="ghost" className="text-danger" onClick={() => setConfirmCancel(true)} data-testid="plan-cancel">
                <CircleSlash aria-hidden /> {t("planning.cancel")}
              </Button>
            )}
          </div>
        )}
        {change.isError && (
          <p role="alert" className="text-[13px] text-danger">
            {errorMessage(change.error, t)}
          </p>
        )}
        {v.existe && (
          <Link to={`/anuncio/${plan.video}`} className="touch-link text-[13px] font-medium text-muted-foreground hover:text-foreground">
            {t("planning.openVideo")}
          </Link>
        )}
      </DialogContent>
    </Dialog>
  );
}
