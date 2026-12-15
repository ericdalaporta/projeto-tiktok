import { useRef } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, FlaskConical, Loader2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { errorMessage, ErrorState, PageHeader, PageSkeleton } from "@/components/layout/States";
import { Button } from "@/components/ui/button";
import { keys, useAccount } from "@/hooks/queries";
import { api, newKey } from "@/services/api";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

export default function PlansPage() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const account = useAccount();
  const key = useRef(newKey("plano"));
  const sub = useMutation({
    mutationFn: (plano: string) => api.subscribe(plano, key.current),
    onSuccess: () => {
      key.current = newKey("plano");
      void qc.invalidateQueries({ queryKey: keys.account });
    },
  });
  if (account.isPending) return <PageSkeleton />;
  if (account.isError) return <ErrorState error={account.error} onRetry={() => void account.refetch()} />;
  const { conta, planos } = account.data;
  const current = conta.plano?.id;
  return (
    <div>
      <PageHeader title={t("plans.title")} subtitle={t("plans.subtitle")} />
      {conta.plano && (
        <div className="mb-6 flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl border border-border bg-surface px-4 py-3 text-[13px]">
          <span className="font-semibold">
            {t("plans.current")}: {conta.plano.nome}
          </span>
          <span className="text-muted-foreground">{t("common.videosLeft", { count: conta.videos_restantes })}</span>
          {conta.periodo_fim && <span className="text-muted-foreground">{t("plans.validUntil", { date: formatDate(conta.periodo_fim) })}</span>}
        </div>
      )}
      <div className="grid gap-4 md:grid-cols-3">
        {planos.map((p) => {
          const active = p.id === current;
          return (
            <article
              key={p.id}
              data-plan={p.id}
              className={cn(
                "flex flex-col rounded-2xl border bg-surface p-5 shadow-xs",
                active ? "border-brand ring-1 ring-brand" : "border-border",
              )}
            >
              <div className="flex items-center justify-between">
                <h2 className="text-[15px] font-semibold">{p.nome}</h2>
                {active && <span className="rounded-full bg-brand-soft px-2 py-0.5 text-2xs font-semibold text-brand-ink">{t("plans.active")}</span>}
              </div>
              <p className="mt-3">
                <span className="tabular text-[30px] font-semibold tracking-tight">{p.preco}</span>
                <span className="text-[13px] text-muted-foreground">{t("plans.perMonth")}</span>
              </p>
              <p className="mt-1 text-[13px] text-muted-foreground">{p.descricao}</p>
              <ul className="mt-4 space-y-2 text-[13px]">
                {[t("plans.videosMonth", { count: p.videos_mes }), t("plans.duration", { s: p.duracao_s }), ...p.inclui].map((x) => (
                  <li key={x} className="flex gap-2">
                    <Check className="mt-0.5 size-4 shrink-0 text-success" aria-hidden />
                    {x}
                  </li>
                ))}
              </ul>
              <Button
                className="mt-6"
                variant={active ? "outline" : "default"}
                disabled={sub.isPending}
                onClick={() => sub.mutate(p.id)}
                data-testid={`subscribe-${p.id}`}
              >
                {sub.isPending && sub.variables === p.id && <Loader2 className="animate-spin" aria-hidden />}
                {t("plans.choose")}
              </Button>
            </article>
          );
        })}
      </div>
      {sub.isError && <p className="mt-4 text-[13px] text-danger">{errorMessage(sub.error, t)}</p>}
      {sub.isSuccess && <p className="mt-4 text-[13px] text-success">{t("plans.subscribed")}</p>}
      <p className="mt-6 flex items-center gap-2 text-xs text-muted-foreground">
        <FlaskConical className="size-3.5" aria-hidden /> {t("plans.simNote")}
      </p>
    </div>
  );
}
