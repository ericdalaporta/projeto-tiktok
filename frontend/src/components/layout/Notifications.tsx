import { useEffect, useRef, useState } from "react";
import { Bell, CircleAlert, CircleCheck } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useAds } from "@/hooks/queries";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

const SEEN = "cenara.avisos.vistos";

function readSeen(): string[] {
  try {
    const v = JSON.parse(localStorage.getItem(SEEN) ?? "[]") as unknown;
    return Array.isArray(v) ? (v as string[]) : [];
  } catch {
    return [];
  }
}

/** Avisos: vídeos que ficaram prontos ou não terminaram. Também avisa na hora (toast) quando muda nesta sessão. */
export function Notifications() {
  const { t } = useTranslation();
  const { data } = useAds();
  const [seen, setSeen] = useState<string[]>(readSeen);
  const prev = useRef<Map<string, string> | null>(null);
  const list = (data?.anuncios ?? []).filter((a) => a.estado === "pronto" || a.estado === "falhou").slice(0, 8);
  const key = (a: { id: string; estado: string }) => `${a.id}:${a.estado}`;
  const unseen = list.filter((a) => !seen.includes(key(a))).length;

  useEffect(() => {
    if (!data) return;
    const now = new Map(data.anuncios.map((a) => [a.id, a.estado]));
    if (prev.current) {
      for (const a of data.anuncios) {
        if (prev.current.get(a.id) === "produzindo" && a.estado === "pronto") toast.success(t("notifications.ready", { name: a.nome }));
        if (prev.current.get(a.id) === "produzindo" && a.estado === "falhou") toast.error(t("notifications.failed", { name: a.nome }));
      }
    }
    prev.current = now;
  }, [data, t]);

  function markAll() {
    const next = [...new Set([...seen, ...list.map(key)])].slice(-200);
    setSeen(next);
    try {
      localStorage.setItem(SEEN, JSON.stringify(next));
    } catch {
      /* ignora */
    }
  }

  return (
    <Popover onOpenChange={(o) => !o && markAll()}>
      <PopoverTrigger asChild>
        <Button variant="ghost" size="icon-sm" aria-label={t("notifications.title")} className="relative" data-testid="notifications">
          <Bell />
          {unseen > 0 && <span className="absolute top-1.5 right-1.5 size-1.5 rounded-full bg-foreground" aria-hidden />}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80 p-0">
        <div className="flex items-center justify-between border-b border-border px-3 py-2.5">
          <p className="text-[13px] font-semibold">{t("notifications.title")}</p>
          {unseen > 0 && <span className="text-2xs text-muted-foreground">{t("notifications.new", { count: unseen })}</span>}
        </div>
        {list.length === 0 ? (
          <p className="px-3 py-6 text-center text-[13px] text-muted-foreground">{t("notifications.empty")}</p>
        ) : (
          <ul className="max-h-80 divide-y divide-border overflow-y-auto">
            {list.map((a) => (
              <li key={a.id}>
                <Link to={`/anuncio/${a.id}`} className={cn("flex items-start gap-2.5 px-3 py-2.5 text-[13px] hover:bg-surface-2", !seen.includes(key(a)) && "bg-surface-2/60")}>
                  {a.estado === "pronto" ? (
                    <CircleCheck className="mt-0.5 size-4 shrink-0 text-success" aria-hidden />
                  ) : (
                    <CircleAlert className="mt-0.5 size-4 shrink-0 text-danger" aria-hidden />
                  )}
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium">{a.nome}</span>
                    <span className="block text-xs text-muted-foreground">
                      {a.estado === "pronto" ? t("notifications.readyShort") : t("notifications.failedShort")} · {formatDate(a.criado, true)}
                    </span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </PopoverContent>
    </Popover>
  );
}
