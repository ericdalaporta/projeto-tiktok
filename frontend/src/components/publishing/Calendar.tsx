import { useMemo, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { Button } from "@/components/ui/button";
import type { Publication } from "@/types/api";
import { cn } from "@/lib/utils";

const TONE: Record<string, string> = {
  agendada: "bg-surface-3 text-foreground",
  enviando: "bg-tint-soft text-foreground",
  processando: "bg-tint-soft text-foreground",
  publicada: "bg-success-soft text-success",
  falhou: "bg-danger-soft text-danger",
  cancelada: "bg-surface-2 text-muted-foreground line-through",
};

function dayKey(d: Date) {
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
}

/** Calendário do mês (fuso do navegador): cada publicação no dia em que foi agendada ou publicada. */
export function PublicationCalendar({ items }: { items: Publication[] }) {
  const { t, i18n } = useTranslation();
  const today = new Date();
  const [month, setMonth] = useState(() => new Date(today.getFullYear(), today.getMonth(), 1));
  const byDay = useMemo(() => {
    const m = new Map<string, Publication[]>();
    for (const p of items) {
      const when = p.agendado ?? p.publicado_em ?? p.criado;
      if (!when) continue;
      const d = new Date(when);
      if (Number.isNaN(d.getTime())) continue;
      const k = dayKey(d);
      m.set(k, [...(m.get(k) ?? []), p]);
    }
    return m;
  }, [items]);

  const first = new Date(month);
  const offset = (first.getDay() + 6) % 7; // semana começa na segunda
  const start = new Date(first.getFullYear(), first.getMonth(), 1 - offset);
  const days = Array.from({ length: 42 }, (_, i) => new Date(start.getFullYear(), start.getMonth(), start.getDate() + i));
  const weekdays = Array.from({ length: 7 }, (_, i) =>
    new Intl.DateTimeFormat(i18n.language, { weekday: "short" }).format(new Date(2024, 0, 1 + i)),
  );
  const title = new Intl.DateTimeFormat(i18n.language, { month: "long", year: "numeric" }).format(month);
  const shift = (n: number) => setMonth((m) => new Date(m.getFullYear(), m.getMonth() + n, 1));

  return (
    <section className="rounded-2xl border border-border bg-surface shadow-xs" data-testid="calendar">
      <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-3">
        <h2 className="text-[15px] font-semibold capitalize">{title}</h2>
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="sm" onClick={() => setMonth(new Date(today.getFullYear(), today.getMonth(), 1))}>
            {t("publishing.calendar.today")}
          </Button>
          <Button variant="ghost" size="icon-sm" onClick={() => shift(-1)} aria-label={t("publishing.calendar.prev")}>
            <ChevronLeft />
          </Button>
          <Button variant="ghost" size="icon-sm" onClick={() => shift(1)} aria-label={t("publishing.calendar.next")}>
            <ChevronRight />
          </Button>
        </div>
      </div>
      <div className="grid grid-cols-7 border-b border-border text-center text-2xs font-medium text-muted-foreground">
        {weekdays.map((w) => (
          <div key={w} className="py-2 capitalize">
            {w.replace(".", "")}
          </div>
        ))}
      </div>
      <div className="grid grid-cols-7">
        {days.map((d, i) => {
          const inMonth = d.getMonth() === month.getMonth();
          const isToday = dayKey(d) === dayKey(today);
          const list = byDay.get(dayKey(d)) ?? [];
          return (
            <div
              key={i}
              className={cn(
                "min-h-16 border-border p-1 sm:min-h-24 sm:p-1.5",
                i % 7 !== 6 && "border-r",
                i < 35 && "border-b",
                !inMonth && "bg-surface-2/50",
              )}
            >
              <span
                className={cn(
                  "tabular inline-grid size-6 place-items-center rounded-full text-[11.5px]",
                  isToday ? "bg-foreground font-semibold text-background" : inMonth ? "text-foreground" : "text-subtle-foreground",
                )}
              >
                {d.getDate()}
              </span>
              <ul className="mt-0.5 space-y-0.5">
                {list.slice(0, 2).map((p) => (
                  <li key={p.id}>
                    <Link
                      to={`/anuncio/${p.video}`}
                      className={cn("block truncate rounded px-1 py-0.5 text-[10.5px] font-medium max-sm:hidden", TONE[p.estado] ?? "bg-surface-2")}
                      title={p.legenda}
                    >
                      {new Intl.DateTimeFormat(i18n.language, { hour: "2-digit", minute: "2-digit" }).format(new Date(p.agendado ?? p.publicado_em ?? p.criado ?? ""))}{" "}
                      {p.legenda.split("\n")[0]}
                    </Link>
                  </li>
                ))}
                {list.length > 0 && <li className="size-1.5 rounded-full bg-foreground sm:hidden" aria-label={t("publishing.calendar.count", { count: list.length })} />}
                {list.length > 2 && <li className="px-1 text-[10px] text-muted-foreground max-sm:hidden">+{list.length - 2}</li>}
              </ul>
            </div>
          );
        })}
      </div>
    </section>
  );
}
