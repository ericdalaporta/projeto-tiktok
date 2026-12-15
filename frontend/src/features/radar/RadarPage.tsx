import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Info, Search, Star, TrendingDown, TrendingUp } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { ErrorState, PageHeader, PageSkeleton } from "@/components/layout/States";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { EMPTY_DRAFT, saveDraft } from "@/features/create/draft";
import { useRadar } from "@/hooks/queries";
import { api } from "@/services/api";
import type { RadarProduct } from "@/types/api";
import { cn } from "@/lib/utils";

function Trend({ p }: { p: RadarProduct }) {
  const { t } = useTranslation();
  const Icon = p.tendencia === "caindo" ? TrendingDown : TrendingUp;
  return (
    <span className="inline-flex items-center gap-1 text-2xs text-muted-foreground">
      <Icon className="size-3.5" aria-hidden /> {t(`radar.trend.${p.tendencia}`)}
    </span>
  );
}

/** Radar de produtos. Só demonstração (produtos e números fictícios, rotulados) até existir fonte licenciada. */
export default function RadarPage() {
  const { t } = useTranslation();
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const [categoria, setCategoria] = useState("");
  const [ordem, setOrdem] = useState("tendencia");
  const [aberto, setAberto] = useState("");
  const radar = useRadar({ q: q.trim(), categoria, ordem });
  const detalhe = useQuery({ queryKey: ["radar-produto", aberto], queryFn: () => api.radarProduct(aberto), enabled: !!aberto });

  if (radar.isPending) return <PageSkeleton />;
  if (radar.isError) return <ErrorState error={radar.error} onRetry={() => void radar.refetch()} />;
  const r = radar.data;
  const criar = () => {
    const p = detalhe.data?.produto;
    if (!p) return;
    // o rascunho leva nome, preço e o modo sugerido; a foto do produto continua sendo do cliente
    saveDraft({ ...EMPTY_DRAFT, nome: p.nome, preco: p.preco, mode: p.modo_sugerido }, 0);
    void nav("/criar");
  };

  return (
    <div className="space-y-6">
      <PageHeader title={t("radar.title")} subtitle={t("radar.subtitle")} />
      {r.aviso && (
        <p className="flex items-start gap-2 rounded-xl border border-border bg-info-soft px-4 py-3 text-[13px]" data-testid="radar-demo">
          <Info className="mt-0.5 size-4 shrink-0 text-info" aria-hidden /> {r.aviso}
        </p>
      )}
      {!r.disponivel ? (
        <p className="rounded-xl border border-dashed border-border-strong px-4 py-5 text-[13px] text-muted-foreground" data-testid="radar-unavailable">
          {r.motivo}
        </p>
      ) : (
        <>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
              <Input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("radar.search")} aria-label={t("radar.search")} className="pl-9" />
            </div>
            <select
              value={ordem}
              onChange={(e) => setOrdem(e.target.value)}
              aria-label={t("radar.sort")}
              className="h-10 sm:h-9 rounded-lg border border-border bg-surface px-3 text-[13px]"
            >
              {Object.entries(r.ordens ?? {}).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </div>
          <div role="radiogroup" aria-label={t("radar.categories")} className="flex gap-1.5 overflow-x-auto pb-1 scrollbar-none">
            {[["", t("radar.all")] as [string, string], ...Object.entries(r.categorias ?? {})].map(([k, v]) => (
              <button
                key={k || "todas"}
                type="button"
                role="radio"
                aria-checked={categoria === k}
                onClick={() => setCategoria(k)}
                className={cn(
                  "h-8 shrink-0 rounded-full border px-3 text-[13px] transition-colors",
                  categoria === k ? "border-foreground bg-foreground text-background" : "border-border text-muted-foreground hover:text-foreground",
                )}
              >
                {v}
              </button>
            ))}
          </div>
          {(r.produtos ?? []).length === 0 ? (
            <p className="rounded-xl border border-dashed border-border-strong px-4 py-5 text-[13px] text-muted-foreground">{t("radar.empty")}</p>
          ) : (
            <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3" data-testid="radar-list">
              {(r.produtos ?? []).map((p) => (
                <li key={p.id}>
                  <button
                    type="button"
                    onClick={() => setAberto(p.id)}
                    className="flex w-full flex-col gap-2 rounded-xl border border-border bg-surface p-4 text-left shadow-xs transition-shadow hover:shadow-md"
                  >
                    <span className="flex items-start justify-between gap-2">
                      <span className="text-[14px] font-semibold">{p.nome}</span>
                      <span className="shrink-0 rounded-full bg-surface-2 px-2 py-0.5 text-2xs">{p.categoria_nome}</span>
                    </span>
                    <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px]">
                      <span className="tabular font-medium">{p.preco}</span>
                      <span className="text-muted-foreground">{t("radar.commission", { n: p.comissao_pct })}</span>
                      <span className="inline-flex items-center gap-0.5 text-muted-foreground">
                        <Star className="size-3.5" aria-hidden /> {p.avaliacao.toFixed(1)}
                      </span>
                    </span>
                    <Trend p={p} />
                  </button>
                </li>
              ))}
            </ul>
          )}
          <details className="text-2xs text-subtle-foreground">
            <summary className="cursor-pointer">{t("radar.sources")}</summary>
            <ul className="mt-2 space-y-1">
              {r.fontes.map((f) => (
                <li key={f.id}>
                  {f.nome}: {f.disponivel ? t("radar.sourceOn") : f.motivo}
                </li>
              ))}
            </ul>
          </details>
        </>
      )}
      <Dialog open={!!aberto} onOpenChange={(o) => !o && setAberto("")}>
        <DialogContent data-testid="radar-detail">
          {detalhe.data ? (
            <>
              <DialogHeader>
                <DialogTitle>{detalhe.data.produto.nome}</DialogTitle>
                <DialogDescription>{detalhe.data.aviso}</DialogDescription>
              </DialogHeader>
              <div className="space-y-3 text-[13px]">
                <p>{detalhe.data.produto.por_que}</p>
                <ul className="list-disc space-y-1 pl-5 text-muted-foreground">
                  {detalhe.data.produto.ideias.map((x) => (
                    <li key={x}>{x}</li>
                  ))}
                </ul>
                <p className="text-muted-foreground">{t("radar.photoNote")}</p>
              </div>
              <Button onClick={criar} data-testid="radar-create">
                {t("radar.create")}
              </Button>
            </>
          ) : (
            <>
              <DialogTitle className="sr-only">{t("radar.title")}</DialogTitle>
              <div className="h-32 animate-pulse rounded-xl bg-surface-2" />
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
