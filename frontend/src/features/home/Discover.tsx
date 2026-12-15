import { ArrowRight, Info, Lightbulb, TrendingUp } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { MODE_ORDER } from "@/components/creation/ModeGallery";
import { Button } from "@/components/ui/button";
import { EMPTY_DRAFT, type Draft, type StartState } from "@/features/create/draft";
import { useProfile, useRadar } from "@/hooks/queries";
import { exampleMedia } from "@/lib/media";
import type { ModeKey } from "@/types/api";

function DemoBadge() {
  const { t } = useTranslation();
  return <span className="rounded-full bg-surface-2 px-2 py-0.5 text-2xs font-semibold">{t("insights.demoBadge")}</span>;
}

/** "Como meu conteúdo está performando?": os números do perfil no último mês. Até existir a conexão oficial com o
 *  TikTok, só a conta de demonstração vê números, sempre rotulados como fictícios; cliente real vê só o motivo. */
export function Performance() {
  const { t, i18n } = useTranslation();
  const profile = useProfile();
  const d = profile.data;
  const a = d?.analise;
  const m = a?.ultimos_30_dias;
  const n = (v: number | undefined) => (v === undefined ? "—" : new Intl.NumberFormat(i18n.language).format(v));
  return (
    <section className="card p-5" data-testid="profile-insights" aria-label={t("insights.section")}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-[13px] text-muted-foreground">{t("insights.period")}</p>
        {d?.demonstracao && <DemoBadge />}
      </div>
      {profile.isPending ? (
        <div className="mt-4 h-24 animate-pulse rounded-xl bg-surface-2" />
      ) : !d?.disponivel || !a?.suficiente || !m ? (
        <p className="mt-4 flex items-start gap-2 rounded-xl border border-dashed border-border-strong px-4 py-3 text-[13px] text-muted-foreground" data-testid="insights-unavailable">
          <Info className="mt-0.5 size-4 shrink-0" aria-hidden /> {d?.motivo || a?.motivo || t("insights.unavailable")}
        </p>
      ) : (
        <>
          <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            <div className="well col-span-2 px-4 py-3 sm:col-span-1">
              <dt className="text-2xs text-muted-foreground">{t("insights.views")}</dt>
              <dd className="tabular text-[22px] leading-tight font-semibold">{n(m.views)}</dd>
              {m.variacao_views_pct !== null && (
                <dd className="tabular text-2xs text-muted-foreground" data-testid="views-change">
                  {t("insights.change", { value: `${m.variacao_views_pct > 0 ? "+" : ""}${m.variacao_views_pct}%` })}
                </dd>
              )}
            </div>
            {(
              [
                ["likes", m.likes],
                ["comments", m.comments],
                ["shares", m.shares],
                ["followers", d.seguidores],
              ] as const
            ).map(([k, v]) => (
              <div key={k} className="well px-4 py-3">
                <dt className="text-2xs text-muted-foreground">{t(`insights.${k}`)}</dt>
                <dd className="tabular text-[22px] leading-tight font-semibold">{n(v)}</dd>
              </div>
            ))}
          </dl>
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[13px] text-muted-foreground">
            <span>{t("insights.posted", { count: m.videos })}</span>
            {(a.recomendacoes ?? [])
              .filter((r) => r.confianca !== "—")
              .slice(0, 2)
              .map((r) => (
                <span key={r.titulo} className="inline-flex items-center gap-1.5 text-foreground">
                  <Lightbulb className="size-3.5 text-muted-foreground" aria-hidden /> {r.titulo}
                </span>
              ))}
          </div>
          {d.aviso && <p className="mt-2 text-2xs text-subtle-foreground">{d.aviso}</p>}
        </>
      )}
    </section>
  );
}

/** "O que devo criar agora?": oportunidades de produto do radar (demonstração, rotulada) e modos que a pessoa ainda
 *  não usou. Cada sugestão abre a criação já preenchida; nada aqui gera vídeo nem promete alcance. */
export function CreateNext({ usedModes }: { usedModes: ModeKey[] }) {
  const { t } = useTranslation();
  const nav = useNavigate();
  const radar = useRadar({ q: "", categoria: "", ordem: "tendencia" });
  const products = radar.data?.disponivel ? (radar.data.produtos ?? []) : [];
  const uses = (mm: ModeKey) => usedModes.filter((x) => x === mm).length;
  const modes = [...MODE_ORDER].sort((x, y) => uses(x) - uses(y));
  const fresh = modes.filter((mm) => uses(mm) === 0);
  const pickedProducts = products.slice(0, fresh.length ? 2 : 3);
  const pickedModes = (fresh.length ? fresh : modes).slice(0, 3 - pickedProducts.length);
  const start = (s: Partial<Draft>) => void nav("/criar", { state: { start: { ...EMPTY_DRAFT, ...s } } satisfies StartState });

  if (radar.isPending) return <div className="h-40 animate-pulse rounded-2xl bg-surface-2" />;
  return (
    <div className="space-y-3" data-testid="create-next">
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {pickedProducts.map((p) => (
          <li key={p.id} className="card card-interactive flex flex-col gap-3 p-4" data-testid={`next-product-${p.id}`}>
            <div className="flex items-start justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-2xs font-medium text-muted-foreground">
                <TrendingUp className="size-3.5" aria-hidden /> {t("next.product")} · {t(`radar.trend.${p.tendencia}`)}
              </span>
              {p.demonstracao && <DemoBadge />}
            </div>
            <div className="min-w-0 flex-1">
              <p className="line-clamp-2 text-[14px] font-semibold">{p.nome}</p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {p.categoria_nome} · {p.preco} · {t("radar.commission", { n: p.comissao_pct })}
              </p>
              <p className="mt-1.5 text-xs">{t("next.suggested", { mode: t(`modes.${p.modo_sugerido}.name`) })}</p>
            </div>
            <Button size="sm" variant="outline" className="self-start" onClick={() => start({ nome: p.nome, preco: p.preco, mode: p.modo_sugerido })}>
              {t("next.create")} <ArrowRight aria-hidden />
            </Button>
          </li>
        ))}
        {pickedModes.map((mm) => (
          <li key={mm} className="card card-interactive flex gap-3 p-4" data-testid={`next-mode-${mm}`}>
            <img src={exampleMedia(mm).poster} alt="" className="aspect-[9/16] w-14 shrink-0 rounded-lg object-cover" loading="lazy" />
            <div className="flex min-w-0 flex-1 flex-col gap-2">
              <div className="min-w-0 flex-1">
                <p className="text-2xs font-medium text-muted-foreground">{fresh.length ? t("next.mode") : t("modes.title")}</p>
                <p className="text-[14px] font-semibold">{t(`modes.${mm}.name`)}</p>
                <p className="line-clamp-2 text-xs text-muted-foreground">{t(`modes.${mm}.short`)}</p>
              </div>
              <Button size="sm" variant="outline" className="self-start" onClick={() => start({ mode: mm })}>
                {t("next.create")} <ArrowRight aria-hidden />
              </Button>
            </div>
          </li>
        ))}
      </ul>
      {products.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 text-2xs text-subtle-foreground">
          <span>{radar.data?.demonstracao ? t("next.demo") : ""}</span>
          <Link to="/radar" className="touch-link inline-flex items-center gap-1 text-[13px] font-medium text-muted-foreground hover:text-foreground" data-testid="radar-link">
            {t("next.more")} <ArrowRight className="size-3.5" aria-hidden />
          </Link>
        </div>
      )}
    </div>
  );
}
