import { useState, type FormEvent } from "react";
import { ArrowRight, ChevronDown, Info, Link2, Loader2, Search } from "lucide-react";
import { useTranslation } from "react-i18next";
import { ErrorState, PageHeader, PageSkeleton } from "@/components/layout/States";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useStartFromProduct } from "@/features/radar/start";
import { useRadar } from "@/hooks/queries";
import { ApiError, api } from "@/services/api";
import type { RadarProduct } from "@/types/api";
import { cn } from "@/lib/utils";

/** Importar por link: a Cenara lê UMA página que o cliente pediu (https, só endereço público, robots.txt) e preenche
 *  os campos da criação, que continuam editáveis. TikTok é recusado com educação. */
function ImportCard() {
  const { t } = useTranslation();
  const { fromImport } = useStartFromProduct();
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (busy) return;
    const link = url.trim();
    if (!link) {
      setError(t("radar.import.empty"));
      return;
    }
    setBusy(true);
    setError("");
    try {
      const r = await api.importProduct(link);
      fromImport(r);
    } catch (err) {
      setError(err instanceof ApiError && err.message ? err.message : t("radar.import.failed"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="card p-5" data-testid="import-card" aria-labelledby="import-title">
      <div className="flex items-start gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-surface-2 text-muted-foreground">
          <Link2 className="size-4" aria-hidden />
        </span>
        <div className="min-w-0">
          <h2 id="import-title" className="text-[15px] font-semibold">
            {t("radar.import.title")}
          </h2>
          <p className="mt-0.5 text-[13px] text-muted-foreground">{t("radar.import.hint")}</p>
        </div>
      </div>
      <form onSubmit={submit} className="mt-4 flex flex-col gap-2 sm:flex-row" noValidate>
        <Input
          type="url"
          inputMode="url"
          autoComplete="off"
          spellCheck={false}
          value={url}
          onChange={(e) => {
            setUrl(e.target.value);
            if (error) setError("");
          }}
          placeholder="https://"
          aria-label={t("radar.import.label")}
          aria-invalid={!!error}
          aria-describedby={error ? "import-error" : undefined}
          className="h-11 flex-1 sm:h-10"
          data-testid="import-url"
        />
        <Button type="submit" disabled={busy} className="h-11 sm:h-10" data-testid="import-submit">
          {busy ? <Loader2 className="animate-spin" aria-hidden /> : null}
          {busy ? t("radar.import.busy") : t("radar.import.submit")}
        </Button>
      </form>
      {error && (
        <p id="import-error" role="alert" className="mt-2 text-[13px] text-destructive" data-testid="import-error">
          {error}
        </p>
      )}
      <p className="mt-3 text-2xs text-subtle-foreground">{t("radar.import.note")}</p>
    </section>
  );
}

function ProductCard({ p, busy, onCreate }: { p: RadarProduct; busy: boolean; onCreate: () => void }) {
  const { t } = useTranslation();
  return (
    <li className="card flex flex-col overflow-hidden" data-testid="radar-card" data-id={p.id}>
      <div className="relative aspect-[3/4] bg-surface-2">
        <img src={p.imagem} alt={t("radar.imageAlt", { name: p.nome })} loading="lazy" className="size-full object-cover" />
        {p.imagem_ilustracao && (
          <span className="absolute top-2 left-2 rounded-full bg-background/85 px-2 py-0.5 text-2xs font-semibold backdrop-blur">
            {t("radar.illustration")}
          </span>
        )}
      </div>
      <div className="flex flex-1 flex-col gap-2 p-4">
        <div className="space-y-1">
          <p className="truncate text-2xs font-medium tracking-wide text-muted-foreground uppercase">{p.categoria_nome}</p>
          <h3 className="line-clamp-2 min-h-[2.6em] text-[14px] leading-[1.3] font-semibold">{p.nome}</h3>
        </div>
        <p className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-[13px]">
          <span className="tabular font-medium">{p.preco}</span>
          {p.preco_exemplo && <span className="text-2xs text-muted-foreground">{t("radar.examplePrice")}</span>}
        </p>
        <p className="text-2xs text-subtle-foreground" data-testid="radar-source">
          {t("radar.sourceLine", { source: p.fonte, updated: p.atualizado })}
        </p>
        <Button
          variant="outline"
          className="mt-auto h-10 self-stretch sm:self-start"
          disabled={busy}
          onClick={onCreate}
          data-testid="radar-create"
          aria-label={t("radar.createName", { name: p.nome })}
        >
          {busy ? <Loader2 className="animate-spin" aria-hidden /> : null}
          {t("radar.create")} <ArrowRight aria-hidden />
        </Button>
      </div>
    </li>
  );
}

/** Produtos em alta (Missão 10; antes "Radar"). Sem fonte licenciada contratada (docs/FONTES_PRODUTOS.md), a conta de
 *  demonstração vê produtos de EXEMPLO rotulados, com ilustração própria e sem métrica inventada; o cliente real vê
 *  o motivo. Importar por link funciona para todos. */
export default function RadarPage() {
  const { t } = useTranslation();
  const [q, setQ] = useState("");
  const [categoria, setCategoria] = useState("");
  const [ordem, setOrdem] = useState("nome");
  const radar = useRadar({ q: q.trim(), categoria, ordem });
  const { busy, fromDemo } = useStartFromProduct();

  if (radar.isPending) return <PageSkeleton />;
  if (radar.isError) return <ErrorState error={radar.error} onRetry={() => void radar.refetch()} />;
  const r = radar.data;
  const produtos = r.produtos ?? [];

  return (
    <div className="space-y-6">
      <PageHeader title={t("radar.title")} subtitle={t("radar.subtitle")} />
      <ImportCard />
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
              <Input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("radar.search")} aria-label={t("radar.search")} className="h-11 pl-9 sm:h-10" />
            </div>
            {/* nativo (no celular abre o seletor do sistema), com a aparência dos outros seletores */}
            <div className="relative">
              <select
                value={ordem}
                onChange={(e) => setOrdem(e.target.value)}
                aria-label={t("radar.sort")}
                className="h-11 w-full appearance-none rounded-lg border border-border bg-surface pr-9 pl-3 text-[14px] font-medium transition-colors outline-none hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-ring sm:h-10 sm:w-auto"
                data-testid="radar-sort"
              >
                {Object.entries(r.ordens ?? {}).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
              <ChevronDown className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            </div>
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
                  "h-10 shrink-0 rounded-full border px-3.5 text-[13px] transition-colors sm:h-8",
                  categoria === k ? "border-foreground bg-foreground text-background" : "border-border text-muted-foreground hover:text-foreground",
                )}
              >
                {v}
              </button>
            ))}
          </div>
          {produtos.length === 0 ? (
            <p className="rounded-xl border border-dashed border-border-strong px-4 py-5 text-[13px] text-muted-foreground">{t("radar.empty")}</p>
          ) : (
            <ul className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4" data-testid="radar-list">
              {produtos.map((p) => (
                <ProductCard key={p.id} p={p} busy={busy === p.id} onCreate={() => void fromDemo(p)} />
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
    </div>
  );
}
