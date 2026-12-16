import { useEffect, useMemo, useState } from "react";
import { FileClock, Film, Plus, Search } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";
import { EmptyState, ErrorState, PageHeader } from "@/components/layout/States";
import { AdThumb } from "@/components/media/Thumb";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAds, useDrafts } from "@/hooks/queries";
import { DraftCard } from "./Drafts";
import { filterAds, filterDrafts, modesIn, ORDERS, readQuery, STATES, STEP_FILTERS, type Tab } from "./filters";

const PER_PAGE = 24;
const GRID = "grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5";

function Skeletons() {
  return (
    <div className={GRID}>
      {Array.from({ length: 10 }, (_, i) => (
        <div key={i} className="aspect-[9/16] animate-pulse rounded-xl bg-surface-2" />
      ))}
    </div>
  );
}

/** Meus vídeos: duas abas que nunca se misturam. "Vídeos" são os gerados (prontos, em produção ou com problema);
 *  "Rascunhos" são criações guardadas que ainda não viraram vídeo. Aba, busca, filtros e ordem ficam na URL. */
export default function LibraryPage() {
  const { t } = useTranslation();
  const ads = useAds();
  const drafts = useDrafts();
  const [params, setParams] = useSearchParams();
  const query = useMemo(() => readQuery(params), [params]);
  const [q, setQ] = useState(query.q);
  useEffect(() => setQ(query.q), [query.q]);

  const allAds = useMemo(() => ads.data?.anuncios ?? [], [ads.data]);
  const allDrafts = useMemo(() => drafts.data?.rascunhos ?? [], [drafts.data]);
  const videos = useMemo(() => filterAds(allAds, query), [allAds, query]);
  const saved = useMemo(() => filterDrafts(allDrafts, query), [allDrafts, query]);
  const modes = useMemo(() => modesIn(query.tab === "videos" ? allAds : allDrafts), [query.tab, allAds, allDrafts]);

  const pages = Math.max(1, Math.ceil(videos.length / PER_PAGE));
  const cur = Math.min(query.page, pages);
  const shown = videos.slice((cur - 1) * PER_PAGE, cur * PER_PAGE);

  const update = (changes: Record<string, string>) =>
    setParams(
      (p) => {
        const n = new URLSearchParams(p);
        for (const [k, v] of Object.entries(changes)) {
          if (v) n.set(k, v);
          else n.delete(k);
        }
        if (!("p" in changes)) n.delete("p");
        return n;
      },
      { replace: true },
    );
  const setTab = (tab: string) => update({ aba: tab === "videos" ? "" : tab, estado: "", etapa: "", modo: "" });

  const total = query.tab === "videos" ? allAds.length : allDrafts.length;
  const loading = query.tab === "videos" ? ads.isPending : drafts.isPending;

  return (
    <div>
      <PageHeader
        title={t("library.title")}
        subtitle={ads.data ? t("library.count", { count: allAds.length }) : undefined}
        actions={
          <Button asChild>
            <Link to="/criar">
              <Plus aria-hidden /> {t("nav.create")}
            </Link>
          </Button>
        }
      />
      <Tabs value={query.tab} onValueChange={setTab} className="gap-5">
        <TabsList className="h-10 w-full sm:w-fit" aria-label={t("library.tabsLabel")}>
          {(["videos", "rascunhos"] as Tab[]).map((k) => {
            const n = k === "videos" ? allAds.length : allDrafts.length;
            return (
              <TabsTrigger key={k} value={k} className="px-4" data-testid={`tab-${k}`}>
                {t(`library.tabs.${k}`)}
                <span className="tabular rounded-full bg-surface-2 px-1.5 text-2xs text-muted-foreground" data-testid={`tab-count-${k}`}>
                  {n}
                </span>
              </TabsTrigger>
            );
          })}
        </TabsList>

        {total > 0 && (
          <div className="flex flex-col gap-2 md:flex-row md:items-center" data-testid="library-toolbar">
            <div className="relative md:max-w-xs md:flex-1">
              <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
              <Input
                value={q}
                onChange={(e) => {
                  setQ(e.target.value);
                  update({ q: e.target.value });
                }}
                placeholder={t("library.search")}
                aria-label={t("library.search")}
                className="pl-9"
                type="search"
                data-testid="library-search"
              />
            </div>
            <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap">
              <Select value={query.modo || "all"} onValueChange={(v) => update({ modo: v === "all" ? "" : v })}>
                <SelectTrigger className="w-full sm:w-44" aria-label={t("library.modeFilter")} data-testid="library-mode">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">{t("library.allModes")}</SelectItem>
                  {modes.map((m) => (
                    <SelectItem key={m} value={m}>
                      {t(`modes.${m}.name`)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              {query.tab === "videos" ? (
                <Select value={query.estado} onValueChange={(v) => update({ estado: v === "all" ? "" : v })}>
                  <SelectTrigger className="w-full sm:w-44" aria-label={t("library.filter")} data-testid="library-filter">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {STATES.map((f) => (
                      <SelectItem key={f} value={f} data-testid={`filter-${f}`}>
                        {t(`library.filters.${f}`)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : (
                <Select value={query.etapa} onValueChange={(v) => update({ etapa: v === "all" ? "" : v })}>
                  <SelectTrigger className="w-full sm:w-44" aria-label={t("library.stepFilter")} data-testid="library-step">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {STEP_FILTERS.map((f) => (
                      <SelectItem key={f} value={f}>
                        {f === "all" ? t("library.allSteps") : t(`create.steps.${f}`)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
              <Select value={query.ordem} onValueChange={(v) => update({ ordem: v === "recentes" ? "" : v })}>
                <SelectTrigger className="col-span-2 w-full sm:col-span-1 sm:w-40" aria-label={t("library.sort")} data-testid="library-sort">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {ORDERS.map((o) => (
                    <SelectItem key={o} value={o}>
                      {t(`library.orders.${o}`)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
        )}

        <TabsContent value="videos" data-testid="panel-videos">
          {ads.isError ? (
            <ErrorState error={ads.error} onRetry={() => void ads.refetch()} />
          ) : loading ? (
            <Skeletons />
          ) : allAds.length === 0 ? (
            <EmptyState
              icon={<Film className="size-5" aria-hidden />}
              title={t("library.empty")}
              body={t("library.emptyBody")}
              action={
                <Button asChild>
                  <Link to="/criar">{t("nav.create")}</Link>
                </Button>
              }
            />
          ) : shown.length === 0 ? (
            <EmptyState title={t("library.noResults")} />
          ) : (
            <>
              <div className={GRID} data-testid="library-grid">
                {shown.map((a) => (
                  <AdThumb key={a.id} ad={a} />
                ))}
              </div>
              {pages > 1 && (
                <nav className="mt-8 flex items-center justify-center gap-3" aria-label={t("library.page", { page: cur, pages })}>
                  <Button variant="outline" size="sm" disabled={cur <= 1} onClick={() => update({ p: String(cur - 1) })}>
                    {t("library.prev")}
                  </Button>
                  <span className="tabular text-[13px] text-muted-foreground">{t("library.page", { page: cur, pages })}</span>
                  <Button variant="outline" size="sm" disabled={cur >= pages} onClick={() => update({ p: String(cur + 1) })}>
                    {t("library.next")}
                  </Button>
                </nav>
              )}
            </>
          )}
        </TabsContent>

        <TabsContent value="rascunhos" data-testid="panel-rascunhos">
          {drafts.isError ? (
            <ErrorState error={drafts.error} onRetry={() => void drafts.refetch()} />
          ) : loading ? (
            <Skeletons />
          ) : allDrafts.length === 0 ? (
            <EmptyState icon={<FileClock className="size-5" aria-hidden />} title={t("library.drafts.empty")} body={t("library.drafts.emptyBody")} />
          ) : saved.length === 0 ? (
            <EmptyState title={t("library.noResults")} />
          ) : (
            <div className={GRID} data-testid="drafts-grid">
              {saved.map((r) => (
                <DraftCard key={r.id} draft={r} />
              ))}
            </div>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
