import { useMemo } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { dayKey, groupByDay } from "@/lib/plans";
import { cn } from "@/lib/utils";
import type { PublicationPlan } from "@/types/api";
import { PLAN_TONE } from "./PlanDetail";

/** Calendário do mês (fuso do navegador). Cada dia mostra as publicações planejadas com a miniatura, a hora e o nome;
 *  tocar no dia abre o painel do dia (ver, planejar outra, editar). No celular, pontos no lugar dos nomes. */
export function PublicationCalendar({
  plans,
  month,
  onMonth,
  selected,
  onSelect,
}: {
  plans: PublicationPlan[];
  month: Date;
  onMonth: (d: Date) => void;
  selected: string | null;
  onSelect: (day: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const today = new Date();
  const byDay = useMemo(() => groupByDay(plans), [plans]);
  const hour = useMemo(() => new Intl.DateTimeFormat(i18n.language, { hour: "2-digit", minute: "2-digit" }), [i18n.language]);
  const long = useMemo(() => new Intl.DateTimeFormat(i18n.language, { day: "numeric", month: "long" }), [i18n.language]);

  const offset = (month.getDay() + 6) % 7; // semana começa na segunda
  const start = new Date(month.getFullYear(), month.getMonth(), 1 - offset);
  const days = Array.from({ length: 42 }, (_, i) => new Date(start.getFullYear(), start.getMonth(), start.getDate() + i));
  const weekdays = Array.from({ length: 7 }, (_, i) =>
    new Intl.DateTimeFormat(i18n.language, { weekday: "short" }).format(new Date(2024, 0, 1 + i)),
  );
  const title = new Intl.DateTimeFormat(i18n.language, { month: "long", year: "numeric" }).format(month);
  const shift = (n: number) => onMonth(new Date(month.getFullYear(), month.getMonth() + n, 1));

  return (
    <section className="card overflow-hidden" data-testid="calendar">
      <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-3">
        <h2 className="text-[15px] font-semibold first-letter:uppercase" aria-live="polite">
          {title}
        </h2>
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="sm" onClick={() => onMonth(new Date(today.getFullYear(), today.getMonth(), 1))}>
            {t("publishing.calendar.today")}
          </Button>
          <Button variant="ghost" size="icon-sm" onClick={() => shift(-1)} aria-label={t("publishing.calendar.prev")} data-testid="calendar-prev">
            <ChevronLeft />
          </Button>
          <Button variant="ghost" size="icon-sm" onClick={() => shift(1)} aria-label={t("publishing.calendar.next")} data-testid="calendar-next">
            <ChevronRight />
          </Button>
        </div>
      </div>
      <div className="grid grid-cols-7 border-b border-border text-center text-2xs font-medium text-muted-foreground" aria-hidden>
        {weekdays.map((w) => (
          <div key={w} className="py-2 capitalize">
            {w.replace(".", "")}
          </div>
        ))}
      </div>
      <div className="grid grid-cols-7">
        {days.map((d, i) => {
          const k = dayKey(d);
          const inMonth = d.getMonth() === month.getMonth();
          const isToday = k === dayKey(today);
          const isSelected = k === selected;
          const list = byDay.get(k) ?? [];
          const label = `${long.format(d)}${list.length ? ` · ${t("publishing.calendar.count", { count: list.length })}` : ""}`;
          return (
            <button
              key={k}
              type="button"
              onClick={() => onSelect(k)}
              aria-pressed={isSelected}
              aria-label={label}
              data-testid="calendar-day"
              data-day={k}
              data-count={list.length}
              className={cn(
                "group relative flex min-h-16 flex-col items-stretch justify-start border-border p-1 text-left transition-colors outline-none hover:bg-surface-2/70 focus-visible:z-10 focus-visible:ring-[3px] focus-visible:ring-ring sm:min-h-26 sm:p-1.5",
                i % 7 !== 6 && "border-r",
                i < 35 && "border-b",
                !inMonth && "bg-surface-2/50",
                isSelected && "bg-tint-soft/60 hover:bg-tint-soft/70",
              )}
            >
              <span
                className={cn(
                  "tabular inline-grid size-6 shrink-0 place-items-center self-start rounded-full text-[11.5px]",
                  isToday ? "bg-foreground font-semibold text-background" : inMonth ? "text-foreground" : "text-subtle-foreground",
                  isSelected && !isToday && "ring-1 ring-foreground",
                )}
              >
                {d.getDate()}
              </span>
              <span className="mt-0.5 block space-y-0.5 max-sm:hidden">
                {list.slice(0, 2).map((p) => {
                  const img = p.video_info.capa || p.video_info.foto;
                  return (
                    <span key={p.id} className={cn("flex items-center gap-1 overflow-hidden rounded-md py-0.5 pr-1 pl-0.5 text-[10.5px] font-medium", PLAN_TONE[p.estado])} data-testid="calendar-entry">
                      {img ? <img src={img} alt="" className="aspect-[9/16] w-3 shrink-0 rounded-[3px] object-cover" /> : <span className="aspect-[9/16] w-3 shrink-0 rounded-[3px] bg-surface-3" />}
                      <span className="tabular shrink-0">{hour.format(new Date(p.quando))}</span>
                      <span className="truncate">{p.video_info.nome ?? "—"}</span>
                    </span>
                  );
                })}
                {list.length > 2 && <span className="block px-1 text-[10px] text-muted-foreground">+{list.length - 2}</span>}
              </span>
              {list.length > 0 && (
                <span className="mt-1 flex gap-0.5 px-0.5 sm:hidden" aria-hidden>
                  {list.slice(0, 3).map((p) => (
                    <span key={p.id} className="size-1.5 rounded-full bg-foreground" />
                  ))}
                </span>
              )}
            </button>
          );
        })}
      </div>
    </section>
  );
}
