import { Gauge, Library, Plus, Send, Settings } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, ScrollRestoration, useLocation } from "react-router";
import { Lockup, Mark } from "@/components/brand/Logo";
import { BRAND } from "@/app/brand";
import { useAccount } from "@/hooks/queries";
import { cn } from "@/lib/utils";
import { Notifications } from "./Notifications";
import { LanguageMenu, ThemeMenu } from "./Preferences";

const NAV = [
  { to: "/", key: "nav.home", icon: Gauge, end: true },
  { to: "/criar", key: "nav.create", icon: Plus, end: false },
  { to: "/meus-videos", key: "nav.library", icon: Library, end: false },
  { to: "/publicacoes", key: "nav.publishing", icon: Send, end: false },
  { to: "/configuracoes", key: "nav.settings", icon: Settings, end: false, short: "nav.settingsShort" },
] as const;

/** O plano no rodapé da barra lateral: discreto, só a contagem de vídeos (nada de saldo ou custo). */
function PlanPanel({ compact = false }: { compact?: boolean }) {
  const { t } = useTranslation();
  const { data } = useAccount();
  if (!data) return <div className={cn("h-9 rounded-lg bg-surface-2", compact ? "w-20" : "w-full")} />;
  const c = data.conta;
  if (!c.plano) {
    return (
      <Link
        to="/configuracoes#plano"
        className="block rounded-xl border border-dashed border-border-strong px-3 py-2.5 text-xs text-muted-foreground transition-colors hover:text-foreground"
      >
        {t("shell.noPlan")} · <span className="font-medium text-foreground">{t("shell.choosePlan")}</span>
      </Link>
    );
  }
  const used = c.videos_usados + c.videos_em_producao;
  const pct = c.videos_total ? Math.min(100, (used / c.videos_total) * 100) : 0;
  if (compact) {
    return (
      <Link
        to="/configuracoes#plano"
        className="touch-link tabular inline-flex h-8 items-center rounded-full border border-border bg-surface px-3 text-xs font-medium"
        aria-label={t("shell.allowance")}
        data-testid="allowance-chip"
      >
        {t("common.videosLeft", { count: c.videos_restantes })}
      </Link>
    );
  }
  return (
    <Link
      to="/configuracoes#plano"
      className="block rounded-xl border border-border bg-surface p-3 shadow-xs transition-colors hover:border-border-strong"
      data-testid="allowance"
    >
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-xs font-semibold">{t("shell.planName", { name: c.plano.nome })}</span>
        <span className="tabular text-2xs text-muted-foreground">
          {used}/{c.videos_total}
        </span>
      </div>
      <div
        className="mt-2 h-1 overflow-hidden rounded-full bg-surface-3"
        role="progressbar"
        aria-valuenow={Math.round(pct)}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={t("shell.allowance")}
      >
        <div className="h-full rounded-full bg-tint transition-[width] duration-500" style={{ width: `${pct}%` }} />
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
              "flex h-9 items-center gap-2.5 rounded-lg px-2.5 text-[13.5px] font-medium text-muted-foreground transition-colors",
              "hover:bg-surface-2 hover:text-foreground",
              isActive && "bg-surface text-foreground shadow-xs hairline",
            )
          }
        >
          <Icon className="size-4 shrink-0" aria-hidden />
          {t(key)}
        </NavLink>
      ))}
    </nav>
  );
}

function MobileTabs() {
  const { t } = useTranslation();
  return (
    <nav aria-label={t("nav.main")} className="glass fixed inset-x-0 bottom-0 z-40 border-t border-border pb-[env(safe-area-inset-bottom)] lg:hidden">
      <ul className="mx-auto grid h-16 max-w-lg grid-cols-5">
        {NAV.map(({ to, key, icon: Icon, end, ...rest }) => (
          <li key={to} className="contents">
            <NavLink
              to={to}
              end={end}
              className={({ isActive }) =>
                cn("flex flex-col items-center justify-center gap-1 text-[10.5px] font-medium text-muted-foreground transition-colors", isActive && "text-foreground")
              }
            >
              {({ isActive }) => (
                <>
                  <span
                    className={cn(
                      "grid h-7 w-11 place-items-center rounded-full transition-colors",
                      to === "/criar" ? "bg-foreground text-background" : isActive && "bg-surface-3",
                    )}
                  >
                    <Icon className="size-[18px]" aria-hidden />
                  </span>
                  <span className="max-w-full truncate px-0.5">{t("short" in rest ? rest.short : key)}</span>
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
        <div className="mb-6 flex h-8 items-center justify-between pl-2">
          <Link to="/" className="flex items-center" aria-label={BRAND.name}>
            <Lockup />
          </Link>
          <Notifications />
        </div>
        <SideNav />
        <div className="mt-auto space-y-3">
          <PlanPanel />
          <div className="flex items-center justify-between border-t border-border pt-3">
            <span className="truncate px-1.5 text-xs text-muted-foreground">{data?.conta.cliente.nome ?? ""}</span>
            <div className="flex items-center">
              <LanguageMenu />
              <ThemeMenu />
            </div>
          </div>
        </div>
      </aside>

      {/* barra superior (celular e tablet) */}
      <header className="glass sticky top-0 z-30 flex h-14 items-center justify-between gap-2 border-b border-border px-4 lg:hidden">
        <Link to="/" aria-label={BRAND.name} className="-m-2 flex items-center gap-2 p-2">
          <Mark className="size-6" />
          <span className="sr-only">{BRAND.name}</span>
        </Link>
        <div className="flex items-center gap-1">
          <PlanPanel compact />
          <Notifications />
          <LanguageMenu />
          <ThemeMenu />
        </div>
      </header>

      <div className="lg:pl-60">
        {demo && (
          <div className="border-b border-border bg-surface-2 px-4 py-1.5 text-center text-xs text-muted-foreground" data-testid="demo-banner">
            {t("shell.demoBanner")}
          </div>
        )}
        <main
          id="conteudo"
          key={pathname.startsWith("/anuncio/") ? "anuncio" : pathname}
          className="mx-auto w-full max-w-[1180px] px-4 pt-6 pb-28 sm:px-6 lg:px-10 lg:pt-9 lg:pb-16"
        >
          <Outlet />
        </main>
      </div>
      <MobileTabs />
      <ScrollRestoration />
    </div>
  );
}
