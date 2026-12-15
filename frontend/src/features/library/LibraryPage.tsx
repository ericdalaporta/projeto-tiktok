import { useMemo, useState } from "react";
import { Film, Plus, Search } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";
import { EmptyState, ErrorState, PageHeader } from "@/components/layout/States";
import { AdThumb } from "@/components/media/Thumb";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useAds, useDrafts } from "@/hooks/queries";
import type { AdState } from "@/types/api";
import { DraftsSection } from "./Drafts";

const PER_PAGE = 24;
const FILTERS = ["all", "pronto", "produzindo", "falhou"] as const;
type Filter = (typeof FILTERS)[number];

export default function LibraryPage() {
  const { t } = useTranslation();
  const ads = useAds();
  const drafts = useDrafts();
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState(params.get("q") ?? "");
  const filter = (FILTERS.includes(params.get("estado") as Filter) ? params.get("estado") : "all") as Filter;
  const page = Math.max(1, Number(params.get("p") ?? 1) || 1);

  const all = ads.data?.anuncios ?? [];
  const filtered = useMemo(() => {
    const term = q.trim().toLocaleLowerCase();
    return all.filter((a) => (filter === "all" || a.estado === (filter as AdState)) && (!term || a.nome.toLocaleLowerCase().includes(term)));
  }, [all, q, filter]);
  const pages = Math.max(1, Math.ceil(filtered.length / PER_PAGE));
  const cur = Math.min(page, pages);
  const shown = filtered.slice((cur - 1) * PER_PAGE, cur * PER_PAGE);

  const update = (k: string, v: string) =>
    setParams((p) => {
      const n = new URLSearchParams(p);
      if (v) n.set(k, v);
      else n.delete(k);
      if (k !== "p") n.delete("p");
      return n;
    });

  const counts = useMemo(() => {
    const c: Record<string, number> = { all: all.length };
    for (const a of all) c[a.estado] = (c[a.estado] ?? 0) + 1;
    return c;
  }, [all]);

  return (
    <div>
      <PageHeader
        title={t("library.title")}
        subtitle={ads.data ? t("library.count", { count: all.length }) : undefined}
        actions={
          <Button asChild>
            <Link to="/criar">
              <Plus aria-hidden /> {t("nav.create")}
            </Link>
          </Button>
        }
      />
      <DraftsSection drafts={drafts.data?.rascunhos ?? []} />
      {all.length > 0 && (
        <div className="mb-6 flex flex-col gap-2 sm:flex-row sm:items-center">
          <div className="relative flex-1 sm:max-w-sm">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                update("q", e.target.value);
              }}
              placeholder={t("library.search")}
              aria-label={t("library.search")}
              className="pl-9"
              type="search"
            />
          </div>
          <Select value={filter} onValueChange={(v) => update("estado", v === "all" ? "" : v)}>
            <SelectTrigger className="sm:w-48" aria-label={t("library.filter")} data-testid="library-filter">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {FILTERS.map((f) => (
                <SelectItem key={f} value={f} data-testid={`filter-${f}`}>
                  {t(`library.filters.${f}`)} {counts[f] ? `(${counts[f]})` : ""}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      )}

      {ads.isError ? (
        <ErrorState error={ads.error} onRetry={() => void ads.refetch()} />
      ) : ads.isPending ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5">
          {Array.from({ length: 10 }, (_, i) => (
            <div key={i} className="aspect-[9/16] animate-pulse rounded-xl bg-surface-2" />
          ))}
        </div>
      ) : all.length === 0 ? (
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
          <div className="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5" data-testid="library-grid">
            {shown.map((a) => (
              <AdThumb key={a.id} ad={a} />
            ))}
          </div>
          {pages > 1 && (
            <nav className="mt-8 flex items-center justify-center gap-3" aria-label={t("library.page", { page: cur, pages })}>
              <Button variant="outline" size="sm" disabled={cur <= 1} onClick={() => update("p", String(cur - 1))}>
                {t("library.prev")}
              </Button>
              <span className="tabular text-[13px] text-muted-foreground">{t("library.page", { page: cur, pages })}</span>
              <Button variant="outline" size="sm" disabled={cur >= pages} onClick={() => update("p", String(cur + 1))}>
                {t("library.next")}
              </Button>
            </nav>
          )}
        </>
      )}
    </div>
  );
}
