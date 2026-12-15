import { Clapperboard, Gauge, Library, Plus, Send, UserRound } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, ScrollRestoration, useLocation } from "react-router";
import { Lockup, Mark } from "@/components/brand/Logo";
import { Button } from "@/components/ui/button";
import { useAccount } from "@/hooks/queries";
import { cn } from "@/lib/utils";
import { LanguageMenu, ThemeMenu } from "./Preferences";


const NAV = [
  { to: "/", key: "nav.home", icon: Gauge, end: true },
  { to: "/criar", key: "nav.create", icon: Plus, end: false },
  { to: "/meus-videos", key: "nav.library", icon: Library, end: false },
  { to: "/publicacoes", key: "nav.publishing", icon: Send, end: false },
  { to: "/meu-plano", key: "nav.plan", icon: Clapperboard, end: false },
] as const;

function Allowance({ compact = false }: { compact?: boolean }) {
  const { t } = useTranslation();
  const { data } = useAccount();
  if (!data) return <div className={cn("h-9 rounded-lg bg-surface-2", compact ? "w-20" : "w-full")} />;
  const c = data.conta;
  if (!c.plano) {
    return (
      <Link
        to="/meu-plano"
        className="block rounded-lg px-2.5 py-2 text-xs text-muted-foreground transition-colors hover:bg-surface-2 hover:text-foreground"
      >
        {t("shell.noPlan")} · <span className="font-medium text-brand-ink">{t("shell.choosePlan")}</span>
      </Link>
    );
  }
  const pct = c.videos_total ? Math.min(100, ((c.videos_usados + c.videos_em_producao) / c.videos_total) * 100) : 0;
  if (compact) {
    return (
      <Link
        to="/meu-plano"
        className="touch-link tabular inline-flex h-8 items-center gap-1.5 rounded-full border border-border bg-surface px-3 text-xs font-medium"
        aria-label={t("shell.allowance")}
        data-testid="allowance-chip"
      >
        <span className="size-1.5 rounded-full bg-brand" aria-hidden />
        {t("common.videosLeft", { count: c.videos_restantes })}
      </Link>
    );
  }
  return (
    <Link to="/meu-plano" className="group block rounded-xl border border-border bg-surface p-3 shadow-xs transition-colors hover:border-border-strong" data-testid="allowance">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-xs font-medium">{c.plano.nome}</span>
        <span className="tabular text-2xs text-muted-foreground">
          {c.videos_usados + c.videos_em_producao}/{c.videos_total}
        </span>
      </div>
      <div className="mt-2 h-1 overflow-hidden rounded-full bg-surface-3" role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100} aria-label={t("shell.allowance")}>
        <div className="h-full rounded-full bg-brand transition-[width] duration-500" style={{ width: `${pct}%` }} />
      </div>
      <p className="mt-2 text-2xs text-muted-foreground">{t("common.videosLeft", { count: c.videos_restantes })}</p>
    </Link>
  );
}

function SideNav() {
  const { t } = useTranslation();
  return (
    <nav aria-label={t("nav.main")} className="flex flex-col gap-0.5">
      {NAV.map(({ to, key, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          className={({ isActive }) =>
            cn(
              "group relative flex h-9 items-center gap-2.5 rounded-lg px-2.5 text-[13.5px] font-medium text-muted-foreground transition-colors",
              "hover:bg-surface-2 hover:text-foreground",
              isActive && "bg-surface text-foreground shadow-xs hairline",
            )
          }
        >
          {({ isActive }) => (
            <>
              <Icon className={cn("size-4 shrink-0", isActive && "text-brand-ink")} aria-hidden />
              {t(key)}
            </>
          )}
        </NavLink>
      ))}
    </nav>
  );
}

function MobileTabs() {
  const { t } = useTranslation();
  return (
    <nav
      aria-label={t("nav.main")}
      className="glass fixed inset-x-0 bottom-0 z-40 border-t border-border pb-[env(safe-area-inset-bottom)] lg:hidden"
    >
      <ul className="mx-auto grid h-16 max-w-lg grid-cols-5">
        {NAV.map(({ to, key, icon: Icon, end }) => (
          <li key={to} className="contents">
            <NavLink
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  "flex flex-col items-center justify-center gap-1 text-[10.5px] font-medium text-muted-foreground transition-colors",
                  isActive && "text-foreground",
                )
              }
            >
              {({ isActive }) => (
                <>
                  <span
                    className={cn(
                      "grid h-7 w-11 place-items-center rounded-full transition-colors",
                      isActive && (to === "/criar" ? "bg-brand text-brand-foreground" : "bg-surface-3"),
                      !isActive && to === "/criar" && "bg-brand-soft text-brand-ink",
                    )}
                  >
                    <Icon className="size-[18px]" aria-hidden />
                  </span>
                  <span className="max-w-full truncate px-0.5">{t(key)}</span>
                </>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export function AppShell() {
  const { t } = useTranslation();
  const { data } = useAccount();
  const { pathname } = useLocation();
  const demo = data?.demonstracao;
  return (
    <div className="min-h-dvh">
      <a
        href="#conteudo"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2 focus:shadow-md"
      >
        {t("shell.skip")}
      </a>

      {/* barra lateral (desktop) */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 flex-col border-r border-border bg-background px-3 pt-4 pb-3 lg:flex">
        <Link to="/" className="mb-6 flex h-8 items-center px-2" aria-label="Cenara">
          <Lockup />
        </Link>
        <SideNav />
        <div className="mt-auto space-y-3">
          <Allowance />
          <div className="flex items-center justify-between border-t border-border pt-3">
            <NavLink
              to="/minha-conta"
              className={({ isActive }) =>
                cn(
                  "flex min-w-0 items-center gap-2 rounded-lg px-1.5 py-1 text-[13px] text-muted-foreground hover:text-foreground",
                  isActive && "text-foreground",
                )
              }
            >
              <span className="grid size-7 shrink-0 place-items-center rounded-full bg-surface-3">
                <UserRound className="size-3.5" aria-hidden />
              </span>
              <span className="truncate">{t("nav.account")}</span>
            </NavLink>
            <div className="flex items-center">
              <LanguageMenu />
              <ThemeMenu />
            </div>
          </div>
        </div>
      </aside>

      {/* barra superior (celular e tablet) */}
      <header className="glass sticky top-0 z-30 flex h-14 items-center justify-between gap-2 border-b border-border px-4 lg:hidden">
        <Link to="/" aria-label="Cenara" className="flex items-center gap-2">
          <Mark className="size-6" />
          <span className="sr-only">Cenara</span>
        </Link>
        <div className="flex items-center gap-1">
          <Allowance compact />
          <LanguageMenu />
          <ThemeMenu />
          <Button asChild variant="ghost" size="icon-sm" aria-label={t("nav.account")}>
            <Link to="/minha-conta">
              <UserRound />
            </Link>
          </Button>
        </div>
      </header>

      <div className="lg:pl-60">
        {demo && (
          <div className="border-b border-border bg-warning-soft px-4 py-2 text-center text-xs text-warning" data-testid="demo-banner">
            {t("shell.demoBanner")}
          </div>
        )}
        <main
          id="conteudo"
          key={pathname.startsWith("/anuncio/") ? "anuncio" : pathname}
          className="mx-auto w-full max-w-[1200px] px-4 pt-6 pb-28 sm:px-6 lg:px-10 lg:pt-10 lg:pb-16"
        >
          <Outlet />
        </main>
      </div>
      <MobileTabs />
      <ScrollRestoration />
    </div>
  );
}
