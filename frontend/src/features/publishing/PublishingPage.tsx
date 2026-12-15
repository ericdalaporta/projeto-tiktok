import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, Lock, Send, ShoppingBag, Video } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { EmptyState, ErrorState, PageHeader, PageSkeleton, Section } from "@/components/layout/States";
import { PublicationCalendar } from "@/components/publishing/Calendar";
import { PublicationRow } from "@/components/publishing/PublishPanel";
import { Button } from "@/components/ui/button";
import { keys, useConnectDemo, useDisconnect, usePublications, useTikTok } from "@/hooks/queries";
import { api } from "@/services/api";
import { timeZone } from "@/lib/format";

const ACTIVE = new Set(["agendada", "enviando", "processando", "incerta", "reautorizar", "consentimento"]);

export default function PublishingPage() {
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

  if (tiktok.isPending || pubs.isPending) return <PageSkeleton />;
  if (tiktok.isError) return <ErrorState error={tiktok.error} onRetry={() => void tiktok.refetch()} />;
  if (pubs.isError) return <ErrorState error={pubs.error} onRetry={() => void pubs.refetch()} />;

  const list = pubs.data.publicacoes;
  const upcoming = list.filter((p) => ACTIVE.has(p.estado));
  const history = list.filter((p) => !ACTIVE.has(p.estado));
  const accounts = tiktok.data.contas;

  return (
    <div className="space-y-8">
      <PageHeader title={t("publishing.title")} subtitle={t("publishing.subtitle")} />
      <div className="flex items-start gap-3 rounded-xl border border-border bg-warning-soft p-4 text-[13px] text-warning" data-testid="sim-banner">
        <FlaskConical className="mt-0.5 size-4 shrink-0" aria-hidden />
        <p>{t("publishing.simBanner")}</p>
      </div>

      <PublicationCalendar items={list} />

      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="space-y-8">
          <Section title={t("publishing.upcoming")} action={<span className="text-2xs text-muted-foreground">{t("publishing.timezone", { tz: timeZone() })}</span>}>
            {upcoming.length === 0 && history.length === 0 ? (
              <EmptyState
                icon={<Send className="size-5" aria-hidden />}
                title={t("publishing.empty")}
                body={t("publishing.emptyBody")}
                action={
                  <Button asChild variant="outline">
                    <Link to="/meus-videos">{t("nav.library")}</Link>
                  </Button>
                }
              />
            ) : upcoming.length === 0 ? (
              <p className="rounded-xl border border-dashed border-border-strong px-4 py-4 text-[13px] text-muted-foreground">{t("home.publishingEmpty")}</p>
            ) : (
              <ul className="divide-y divide-border overflow-hidden rounded-xl border border-border bg-surface">
                {upcoming.map((p) => (
                  <div key={p.id}>
                    <Link to={`/anuncio/${p.video}`} className="touch-link block px-4 pt-3 text-[13px] font-medium hover:underline">
                      {p.legenda.split("\n")[0] || "—"}
                    </Link>
                    <PublicationRow p={p} onCancel={() => cancel.mutate(p.id)} busy={cancel.isPending} />
                  </div>
                ))}
              </ul>
            )}
          </Section>
          {history.length > 0 && (
            <Section title={t("publishing.history")}>
              <ul className="divide-y divide-border overflow-hidden rounded-xl border border-border bg-surface">
                {history.map((p) => (
                  <div key={p.id}>
                    <Link to={`/anuncio/${p.video}`} className="touch-link block px-4 pt-3 text-[13px] font-medium hover:underline">
                      {p.legenda.split("\n")[0] || "—"}
                    </Link>
                    <PublicationRow p={p} />
                  </div>
                ))}
              </ul>
            </Section>
          )}
        </div>

        <aside className="space-y-6">
          <Section title={t("publishing.accounts")}>
            <div className="space-y-3 rounded-xl border border-border bg-surface p-4">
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
              <Button variant="outline" size="sm" className="w-full" onClick={() => connect.mutate(t("publishing.demoName"))} disabled={connect.isPending}>
                {t("publishing.connectDemo")}
              </Button>
            </div>
          </Section>
          <Section title={t("publishing.kinds.title")}>
            <ul className="space-y-2">
              <li className="flex gap-3 rounded-xl border border-border bg-surface p-4">
                <Video className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
                <div className="space-y-1">
                  <p className="flex items-center gap-2 text-[13px] font-semibold">
                    {t("publishing.kinds.regular")}
                    <span className="rounded-full bg-warning-soft px-1.5 text-[10px] font-semibold text-warning">{t("publishing.kinds.simulated")}</span>
                  </p>
                  <p className="text-xs text-muted-foreground">{t("publishing.kinds.regularBody")}</p>
                </div>
              </li>
              <li className="flex gap-3 rounded-xl border border-border bg-surface-2/60 p-4">
                <ShoppingBag className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
                <div className="space-y-1">
                  <p className="flex items-center gap-2 text-[13px] font-semibold text-muted-foreground">
                    {t("publishing.kinds.shop")}
                    <span className="inline-flex items-center gap-1 rounded-full bg-surface-3 px-1.5 text-[10px] font-semibold">
                      <Lock className="size-2.5" aria-hidden /> {t("publishing.kinds.unavailable")}
                    </span>
                  </p>
                  <p className="text-xs text-muted-foreground">{t("publishing.kinds.shopBody")}</p>
                </div>
              </li>
            </ul>
          </Section>
        </aside>
      </div>
    </div>
  );
}
