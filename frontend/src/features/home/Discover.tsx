import { ArrowRight, Info, Lightbulb, TrendingUp } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { useProfile } from "@/hooks/queries";

/** Visão geral → "Descobrir": a análise do perfil e o atalho do radar. Até existir a conexão oficial com o TikTok e
 *  uma fonte de produtos licenciada, só a conta de demonstração vê números — e eles vêm rotulados como fictícios. */
export function Discover() {
  const { t } = useTranslation();
  const profile = useProfile();
  const d = profile.data;
  const a = d?.analise;
  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
      <section className="rounded-2xl border border-border bg-surface p-5 shadow-xs" data-testid="profile-insights" aria-labelledby="insights-title">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h3 id="insights-title" className="text-[14.5px] font-semibold">
              {t("insights.title")}
            </h3>
            <p className="text-[13px] text-muted-foreground">{t("insights.subtitle")}</p>
          </div>
          {d?.demonstracao && <span className="rounded-full bg-surface-2 px-2 py-0.5 text-2xs font-semibold">{t("insights.demoBadge")}</span>}
        </div>
        {profile.isPending ? (
          <div className="mt-4 h-24 animate-pulse rounded-xl bg-surface-2" />
        ) : !d?.disponivel || !a?.suficiente ? (
          <p className="mt-4 flex items-start gap-2 rounded-xl border border-dashed border-border-strong px-4 py-3 text-[13px] text-muted-foreground" data-testid="insights-unavailable">
            <Info className="mt-0.5 size-4 shrink-0" aria-hidden /> {d?.motivo || a?.motivo || t("insights.unavailable")}
          </p>
        ) : (
          <>
            <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {(
                [
                  [t("insights.median"), a.mediana_views?.toLocaleString()],
                  [t("insights.engagement"), `${a.engajamento_mediano_pct}%`],
                  [t("insights.perWeek"), String(a.por_semana)],
                  [t("insights.videos"), String(a.videos)],
                ] as [string, string][]
              ).map(([k, v]) => (
                <div key={k} className="rounded-xl bg-surface-2 px-3 py-2.5">
                  <dt className="text-2xs text-muted-foreground">{k}</dt>
                  <dd className="tabular text-[18px] font-semibold">{v}</dd>
                </div>
              ))}
            </dl>
            <ul className="mt-4 space-y-2.5">
              {(a.recomendacoes ?? []).slice(0, 3).map((r) => (
                <li key={r.titulo} className="flex gap-2.5 text-[13px]">
                  <Lightbulb className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
                  <span>
                    <span className="font-medium">{r.titulo}</span>
                    {r.confianca !== "—" && <span className="ml-1.5 text-2xs text-subtle-foreground">{t("insights.confidence", { level: r.confianca })}</span>}
                    <span className="block text-muted-foreground">{r.porque}</span>
                  </span>
                </li>
              ))}
            </ul>
            <p className="mt-3 text-2xs text-subtle-foreground">{d.aviso}</p>
          </>
        )}
      </section>
      <Link
        to="/radar"
        className="group flex flex-col justify-between rounded-2xl border border-border bg-surface p-5 shadow-xs transition-shadow hover:shadow-md"
        data-testid="radar-link"
      >
        <div className="space-y-1.5">
          <span className="grid size-9 place-items-center rounded-lg bg-surface-2">
            <TrendingUp className="size-4" aria-hidden />
          </span>
          <p className="text-[14.5px] font-semibold">{t("radar.title")}</p>
          <p className="text-[13px] text-muted-foreground">{t("radar.teaser")}</p>
        </div>
        <span className="mt-4 inline-flex items-center gap-1 text-[13px] font-medium">
          {t("radar.open")} <ArrowRight className="size-3.5 transition-transform group-hover:translate-x-0.5" aria-hidden />
        </span>
      </Link>
    </div>
  );
}
