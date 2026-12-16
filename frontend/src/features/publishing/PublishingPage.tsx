import { useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CalendarPlus, ChevronRight, Film, FlaskConical, Info, Send } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";
import { EmptyState, ErrorState, PageHeader, PageSkeleton, Section } from "@/components/layout/States";
import { PublicationCalendar } from "@/components/publishing/Calendar";
import { PlanDetail, PlanStateBadge } from "@/components/publishing/PlanDetail";
import { PlanEditor } from "@/components/publishing/PlanEditor";
import { PublicationRow } from "@/components/publishing/PublishPanel";
import { Button } from "@/components/ui/button";
import { keys, useConnectDemo, useDisconnect, usePlans, usePublications, useTikTok } from "@/hooks/queries";
import { formatDate, timeZone } from "@/lib/format";
import { dayKey, groupByDay, isActive, monthKey, parseDay, parseMonth } from "@/lib/plans";
import { api } from "@/services/api";
import type { PublicationPlan } from "@/types/api";

const SIM_ACTIVE = new Set(["agendada", "enviando", "processando", "incerta", "reautorizar", "consentimento"]);

function PlanRow({ p, onOpen, showDate = true }: { p: PublicationPlan; onOpen: () => void; showDate?: boolean }) {
  const { i18n } = useTranslation();
  const img = p.video_info.capa || p.video_info.foto;
  const when = showDate
    ? formatDate(p.quando, true)
    : new Intl.DateTimeFormat(i18n.language, { hour: "2-digit", minute: "2-digit" }).format(new Date(p.quando));
  return (
    <li>
      <button
        type="button"
        onClick={onOpen}
        className="flex w-full items-center gap-3 px-3 py-2.5 text-left transition-colors hover:bg-surface-2/70 focus-visible:bg-surface-2 focus-visible:outline-none"
        data-testid="plan-row"
        data-id={p.id}
        data-state={p.estado}
      >
        <span className="relative aspect-[9/16] w-9 shrink-0 overflow-hidden rounded-md bg-surface-2">
          {img ? <img src={img} alt="" className="h-full w-full object-cover" loading="lazy" /> : <Film className="absolute inset-0 m-auto size-3.5 text-muted-foreground" aria-hidden />}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[13.5px] font-medium">{p.video_info.nome ?? "—"}</span>
          <span className="tabular block text-xs text-muted-foreground">{when}</span>
        </span>
        <PlanStateBadge state={p.estado} />
        <ChevronRight className="size-4 shrink-0 text-subtle-foreground" aria-hidden />
      </button>
    </li>
  );
}

/** Simulação da publicação automática (Direct Post) com contas de demonstração: separada do planejamento, para nunca
 *  parecer publicação de verdade. */
function SimulatedPublishing() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const tiktok = useTikTok();
  const pubs = usePublications();
  const connect = useConnectDemo();
  const disconnect = useDisconnect();
  const cancel = useMutation({
    mutationFn: (id: string) => api.cancelPublication(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: keys.publications }),
  });
  const list = pubs.data?.publicacoes ?? [];
  const accounts = tiktok.data?.contas ?? [];
  return (
    <details className="group card" data-testid="sim-section">
      <summary className="flex cursor-pointer list-none items-center gap-2 px-5 py-4 text-[14px] font-semibold [&::-webkit-details-marker]:hidden">
        <FlaskConical className="size-4 text-warning" aria-hidden /> {t("publishing.sim.title")}
        <span className="ml-auto text-xs font-normal text-muted-foreground">{t("publishing.sim.summary")}</span>
        <ChevronRight className="size-4 text-muted-foreground transition-transform group-open:rotate-90" aria-hidden />
      </summary>
      <div className="space-y-5 border-t border-border p-5">
        <div className="flex items-start gap-3 rounded-xl bg-warning-soft p-4 text-[13px] text-warning" data-testid="sim-banner">
          <FlaskConical className="mt-0.5 size-4 shrink-0" aria-hidden />
          <p>{t("publishing.simBanner")}</p>
        </div>
        <div className="grid gap-5 lg:grid-cols-2">
          <div className="space-y-3">
            <p className="text-[13px] font-semibold">{t("publishing.accounts")}</p>
            {accounts.length === 0 ? (
              <p className="text-[13px] text-muted-foreground">{t("publishing.noAccounts")}</p>
            ) : (
              <ul className="space-y-2">
                {accounts.map((a) => (
                  <li key={a.id} className="flex items-center gap-3" data-testid="account">
                    <span className="grid size-8 place-items-center rounded-full bg-surface-3 text-xs font-semibold uppercase">{a.apelido.slice(0, 1)}</span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-[13px] font-medium">{a.apelido}</span>
                      <span className="block text-2xs text-warning">{t("publishing.demoAccount")}</span>
                    </span>
                    <Button variant="ghost" size="xs" onClick={() => disconnect.mutate(a.id)} disabled={disconnect.isPending}>
                      {t("publishing.disconnect")}
                    </Button>
                  </li>
                ))}
              </ul>
            )}
            <Button variant="outline" size="sm" onClick={() => connect.mutate(t("publishing.demoName"))} disabled={connect.isPending}>
              {t("publishing.connectDemo")}
            </Button>
          </div>
          <div className="space-y-3">
            <p className="text-[13px] font-semibold">{t("publishing.sim.list")}</p>
            {list.length === 0 ? (
              <p className="text-[13px] text-muted-foreground">{t("publishing.sim.empty")}</p>
            ) : (
              <ul className="divide-y divide-border overflow-hidden tile">
                {list.map((p) => (
                  <div key={p.id}>
                    <Link to={`/anuncio/${p.video}`} className="touch-link block px-4 pt-3 text-[13px] font-medium hover:underline">
                      {p.legenda.split("\n")[0] || "—"}
                    </Link>
                    <PublicationRow p={p} onCancel={SIM_ACTIVE.has(p.estado) ? () => cancel.mutate(p.id) : undefined} busy={cancel.isPending} />
                  </div>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </details>
  );
}

/** Publicações: o planejamento. Calendário do mês, o painel do dia, as próximas e o histórico. Nada aqui publica
 *  sozinho: na hora marcada o vídeo fica pronto para o cliente compartilhar no TikTok. */
export default function PublishingPage() {
  const { t, i18n } = useTranslation();
  const plans = usePlans();
  const [params, setParams] = useSearchParams();
  const today = dayKey(new Date());
  const day = parseDay(params.get("dia")) ? params.get("dia")! : today;
  const month = parseMonth(params.get("mes")) ?? new Date(parseDay(day)!.getFullYear(), parseDay(day)!.getMonth(), 1);
  const openId = params.get("plano");
  const [editor, setEditor] = useState<{ plan?: PublicationPlan | null; day?: string } | null>(null);

  const set = (changes: Record<string, string | null>) =>
    setParams(
      (p) => {
        const n = new URLSearchParams(p);
        for (const [k, v] of Object.entries(changes)) {
          if (v) n.set(k, v);
          else n.delete(k);
        }
        return n;
      },
      { replace: true },
    );

  const all = useMemo(() => plans.data?.planos ?? [], [plans.data]);
  const byDay = useMemo(() => groupByDay(all), [all]);
  const upcoming = useMemo(() => all.filter((p) => isActive(p.estado)), [all]);
  const history = useMemo(() => all.filter((p) => !isActive(p.estado)).reverse(), [all]);
  const dayList = byDay.get(day) ?? [];
  const open = all.find((p) => p.id === openId) ?? null;
  const dayLabel = new Intl.DateTimeFormat(i18n.language, { weekday: "long", day: "numeric", month: "long" }).format(parseDay(day)!);

  if (plans.isPending) return <PageSkeleton />;
  if (plans.isError) return <ErrorState error={plans.error} onRetry={() => void plans.refetch()} />;

  return (
    <div className="space-y-8">
      <PageHeader
        title={t("publishing.title")}
        subtitle={t("publishing.subtitle")}
        actions={
          <Button onClick={() => setEditor({ day: day >= today ? day : today })} data-testid="plan-new">
            <CalendarPlus aria-hidden /> {t("planning.newTitle")}
          </Button>
        }
      />
      <p className="flex items-start gap-3 rounded-xl border border-border bg-surface p-4 text-[13px] text-muted-foreground" data-testid="plans-note">
        <Info className="mt-0.5 size-4 shrink-0" aria-hidden /> {t("planning.howItWorks")}
      </p>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_340px]">
        <PublicationCalendar plans={all} month={month} onMonth={(d) => set({ mes: monthKey(d) })} selected={day} onSelect={(k) => set({ dia: k })} />
        <section className="card self-start" aria-labelledby="day-title" data-testid="day-panel" data-day={day}>
          <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-3">
            <h2 id="day-title" className="text-[15px] font-semibold first-letter:uppercase">
              {dayLabel}
            </h2>
            <span className="text-2xs text-muted-foreground">{t("publishing.calendar.count", { count: dayList.length })}</span>
          </div>
          {dayList.length > 0 ? (
            <ul className="divide-y divide-border">
              {dayList.map((p) => (
                <PlanRow key={p.id} p={p} showDate={false} onOpen={() => set({ plano: p.id })} />
              ))}
            </ul>
          ) : (
            <p className="px-4 py-5 text-[13px] text-muted-foreground">{t("planning.dayEmpty")}</p>
          )}
          <div className="border-t border-border p-3">
            <Button variant="outline" className="w-full" onClick={() => setEditor({ day })} disabled={day < today} data-testid="plan-on-day">
              <CalendarPlus aria-hidden /> {t("planning.onThisDay")}
            </Button>
          </div>
        </section>
      </div>

      <div className="grid gap-8 lg:grid-cols-2">
        <Section title={t("planning.upcoming")} action={<span className="text-2xs text-muted-foreground">{t("publishing.timezone", { tz: timeZone() })}</span>}>
          {all.length === 0 ? (
            <EmptyState
              icon={<Send className="size-5" aria-hidden />}
              title={t("planning.empty")}
              body={t("planning.emptyBody")}
              action={
                <Button asChild variant="outline">
                  <Link to="/meus-videos">{t("nav.library")}</Link>
                </Button>
              }
            />
          ) : upcoming.length === 0 ? (
            <p className="rounded-xl border border-dashed border-border-strong px-4 py-4 text-[13px] text-muted-foreground">{t("planning.noUpcoming")}</p>
          ) : (
            <ul className="divide-y divide-border overflow-hidden tile" data-testid="plans-upcoming">
              {upcoming.map((p) => (
                <PlanRow key={p.id} p={p} onOpen={() => set({ plano: p.id, dia: dayKey(new Date(p.quando)) })} />
              ))}
            </ul>
          )}
        </Section>
        {history.length > 0 && (
          <Section title={t("publishing.history")}>
            <ul className="divide-y divide-border overflow-hidden tile" data-testid="plans-history">
              {history.slice(0, 30).map((p) => (
                <PlanRow key={p.id} p={p} onOpen={() => set({ plano: p.id })} />
              ))}
            </ul>
          </Section>
        )}
      </div>

      <SimulatedPublishing />

      <PlanDetail
        plan={open}
        open={!!open}
        onOpenChange={(o) => !o && set({ plano: null })}
        onEdit={(p) => {
          set({ plano: null });
          setEditor({ plan: p });
        }}
      />
      <PlanEditor
        open={!!editor}
        onOpenChange={(o) => !o && setEditor(null)}
        plan={editor?.plan}
        day={editor?.day}
        onSaved={(p) => {
          const d = new Date(p.quando);
          set({ dia: dayKey(d), mes: monthKey(d) });
        }}
      />
    </div>
  );
}
