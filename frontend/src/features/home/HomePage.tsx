import { ArrowRight, CalendarClock, ImagePlus, Play, Plus, Shapes } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { useState } from "react";
import { MODE_ORDER, ModeExample } from "@/components/creation/ModeGallery";
import { ErrorState, PageSkeleton, Section } from "@/components/layout/States";
import { AdThumb } from "@/components/media/Thumb";
import { Button } from "@/components/ui/button";
import { useAccount, useAds, usePublications } from "@/hooks/queries";
import { formatDate, timeZone } from "@/lib/format";
import { Discover } from "./Discover";

function Onboarding() {
  const { t } = useTranslation();
  const steps = [
    { icon: ImagePlus, title: t("home.step1"), body: t("home.step1Body") },
    { icon: Shapes, title: t("home.step2"), body: t("home.step2Body") },
    { icon: Play, title: t("home.step3"), body: t("home.step3Body") },
  ];
  return (
    <section className="rounded-2xl border border-border bg-surface p-5 sm:p-6" data-testid="onboarding">
      <h2 className="text-[15px] font-semibold">{t("home.emptyTitle")}</h2>
      <ol className="mt-4 grid gap-4 sm:grid-cols-3">
        {steps.map(({ icon: Icon, title, body }, i) => (
          <li key={title} className="flex gap-3">
            <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-surface-2 text-foreground">
              <Icon className="size-4" aria-hidden />
            </span>
            <div>
              <p className="text-[13.5px] font-semibold">
                <span className="tabular mr-1 text-subtle-foreground">{i + 1}.</span>
                {title}
              </p>
              <p className="text-[13px] text-muted-foreground">{body}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

/** Os modos com o exemplo ilustrativo de cada um (toca ao passar o mouse, um por vez). */
function ModeStrip() {
  const { t } = useTranslation();
  const [hover, setHover] = useState("");
  return (
    <div className="-mx-4 flex snap-x gap-3 overflow-x-auto px-4 pb-1 scrollbar-none sm:mx-0 sm:grid sm:grid-cols-4 sm:px-0 xl:grid-cols-7">
      {MODE_ORDER.map((m) => (
        <Link
          key={m}
          to="/criar"
          onPointerEnter={(e) => e.pointerType === "mouse" && setHover(m)}
          onPointerLeave={() => setHover("")}
          className="group w-[42%] shrink-0 snap-start overflow-hidden rounded-xl border border-border bg-surface shadow-xs transition-shadow hover:shadow-md sm:w-auto"
        >
          <ModeExample mode={m} playing={hover === m} className="aspect-[4/5]" />
          <div className="border-t border-border p-3">
            <p className="text-[13px] font-semibold">{t(`modes.${m}.name`)}</p>
            <p className="line-clamp-2 text-2xs text-muted-foreground">{t(`modes.${m}.short`)}</p>
          </div>
        </Link>
      ))}
    </div>
  );
}

export function HomePage() {
  const { t } = useTranslation();
  const account = useAccount();
  const ads = useAds();
  const pubs = usePublications();

  if (account.isPending) return <PageSkeleton />;
  if (account.isError) return <ErrorState error={account.error} onRetry={() => void account.refetch()} />;
  const c = account.data.conta;
  const list = ads.data?.anuncios ?? [];
  const producing = list.filter((a) => a.estado === "produzindo");
  const recent = list.filter((a) => a.estado !== "produzindo").slice(0, 6);
  const upcoming = (pubs.data?.publicacoes ?? []).filter((p) => ["agendada", "enviando", "processando"].includes(p.estado)).slice(0, 4);
  const recentPubs = (pubs.data?.publicacoes ?? []).slice(0, 4);

  return (
    <div className="space-y-10">
      {/* topo: ação principal + franquia */}
      <section className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="flex items-center justify-between gap-6 overflow-hidden rounded-2xl border border-border bg-surface p-6 shadow-xs sm:p-8">
          <div className="min-w-0 max-w-md space-y-4">
            <div className="space-y-2">
              <h1 className="text-[28px] leading-[1.1] font-semibold sm:text-[32px]">{t("home.greeting")}</h1>
              <p className="text-muted-foreground">{t("home.ctaHint")}</p>
            </div>
            <Button asChild size="lg" data-testid="home-cta">
              <Link to="/criar">
                <Plus aria-hidden /> {t("home.cta")}
              </Link>
            </Button>
          </div>
          <div className="pointer-events-none hidden shrink-0 gap-2.5 py-3 xl:flex" aria-hidden>
            {(["pov_unboxing", "cinematico", "ugc_review"] as const).map((m, i) => (
              <div key={m} className="w-[76px] overflow-hidden rounded-xl border border-border shadow-md" style={{ transform: `translateY(${(i - 1) * 14}px)` }}>
                <ModeExample mode={m} playing={false} label={false} className="aspect-[9/16]" />
              </div>
            ))}
          </div>
        </div>
        <div className="flex flex-col justify-between rounded-2xl border border-border bg-surface p-5 shadow-xs" data-testid="home-allowance">
          {c.plano ? (
            <>
              <div className="flex items-center justify-between">
                <p className="text-[13px] font-medium text-muted-foreground">{t("home.allowanceTitle")}</p>
                <span className="rounded-full bg-surface-2 px-2 py-0.5 text-2xs font-semibold">{c.plano.nome}</span>
              </div>
              <div className="my-4">
                <p className="tabular text-[40px] leading-none font-semibold tracking-tight">{c.videos_restantes}</p>
                <p className="mt-1 text-[13px] text-muted-foreground">{t("common.videosLeft", { count: c.videos_restantes })}</p>
              </div>
              <div className="space-y-2">
                <div className="flex h-1.5 overflow-hidden rounded-full bg-surface-3">
                  <div className="bg-foreground" style={{ width: `${(c.videos_usados / Math.max(1, c.videos_total)) * 100}%` }} />
                  <div className="bg-tint" style={{ width: `${(c.videos_em_producao / Math.max(1, c.videos_total)) * 100}%` }} />
                </div>
                <div className="flex flex-wrap justify-between gap-x-3 text-2xs text-muted-foreground">
                  <span>{t("home.allowanceUsed", { used: c.videos_usados, total: c.videos_total })}</span>
                  {c.videos_em_producao > 0 && <span>{t("home.allowanceInProgress", { count: c.videos_em_producao })}</span>}
                  {c.periodo_fim && <span>{t("home.renews", { date: formatDate(c.periodo_fim) })}</span>}
                </div>
              </div>
            </>
          ) : (
            <div className="space-y-3">
              <p className="text-[15px] font-semibold">{t("home.noPlanTitle")}</p>
              <p className="text-[13px] text-muted-foreground">{t("home.noPlanBody")}</p>
              <Button asChild variant="outline" size="sm">
                <Link to="/configuracoes#plano">{t("shell.choosePlan")}</Link>
              </Button>
            </div>
          )}
        </div>
      </section>

      {producing.length > 0 && (
        <Section title={t("home.inProgress")}>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-6">
            {producing.map((a) => (
              <AdThumb key={a.id} ad={a} />
            ))}
          </div>
        </Section>
      )}

      {list.length === 0 && !ads.isPending ? (
        <Onboarding />
      ) : (
        <Section
          title={t("home.recentTitle")}
          action={
            <Link to="/meus-videos" className="touch-link inline-flex items-center gap-1 text-[13px] font-medium text-muted-foreground hover:text-foreground">
              {t("home.recentAll")} <ArrowRight className="size-3.5" aria-hidden />
            </Link>
          }
        >
          {ads.isError ? (
            <ErrorState error={ads.error} onRetry={() => void ads.refetch()} />
          ) : (
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-6">
              {ads.isPending
                ? Array.from({ length: 6 }, (_, i) => <div key={i} className="aspect-[9/16] animate-pulse rounded-xl bg-surface-2" />)
                : recent.map((a) => <AdThumb key={a.id} ad={a} />)}
            </div>
          )}
        </Section>
      )}

      <Section title={t("insights.section")}>
        <Discover />
      </Section>

      <Section
        title={t("home.modesTitle")}
        action={
          <Link to="/criar" className="touch-link inline-flex items-center gap-1 text-[13px] font-medium text-muted-foreground hover:text-foreground">
            {t("home.modesAll")} <ArrowRight className="size-3.5" aria-hidden />
          </Link>
        }
      >
        <ModeStrip />
      </Section>

      <Section
        title={t("home.publishingTitle")}
        action={
          <Link to="/publicacoes" className="touch-link inline-flex items-center gap-1 text-[13px] font-medium text-muted-foreground hover:text-foreground">
            {t("home.publishingAll")} <ArrowRight className="size-3.5" aria-hidden />
          </Link>
        }
      >
        {(upcoming.length ? upcoming : recentPubs).length === 0 ? (
          <p className="rounded-xl border border-dashed border-border-strong px-4 py-5 text-[13px] text-muted-foreground">{t("home.publishingEmpty")}</p>
        ) : (
          <ul className="divide-y divide-border rounded-xl border border-border bg-surface">
            {(upcoming.length ? upcoming : recentPubs).map((p) => (
              <li key={p.id} className="flex items-center gap-3 px-4 py-3 text-[13px]">
                <CalendarClock className="size-4 shrink-0 text-muted-foreground" aria-hidden />
                <span className="min-w-0 flex-1 truncate">{p.legenda || "—"}</span>
                <span className="shrink-0 text-muted-foreground tabular">{formatDate(p.agendado, true)}</span>
                <span className="shrink-0 rounded-full bg-surface-2 px-2 py-0.5 text-2xs font-semibold">{t(`publishing.states.${p.estado}`)}</span>
              </li>
            ))}
            <li className="px-4 py-2 text-2xs text-subtle-foreground">{t("publishing.timezone", { tz: timeZone() })}</li>
          </ul>
        )}
      </Section>
    </div>
  );
}
