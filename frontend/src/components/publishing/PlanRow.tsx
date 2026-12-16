import { ChevronRight, Film } from "lucide-react";
import { useTranslation } from "react-i18next";
import { PlanStateBadge } from "@/components/publishing/PlanDetail";
import { formatDate } from "@/lib/format";
import type { PublicationPlan } from "@/types/api";

/** Uma linha de plano de publicação (miniatura, nome, quando, situação): Publicações e Visão geral. */
export function PlanRow({ p, onOpen, showDate = true }: { p: PublicationPlan; onOpen: () => void; showDate?: boolean }) {
  const { i18n } = useTranslation();
  const img = p.video_info.capa || p.video_info.foto;
  const when = showDate
    ? formatDate(p.quando, true)
    : new Intl.DateTimeFormat(i18n.language, { hour: "2-digit", minute: "2-digit" }).format(new Date(p.quando));
  return (
    <li>
      <button
        type="button"
        onClick={onOpen}
        className="flex w-full items-center gap-3 px-3 py-2.5 text-left transition-colors hover:bg-surface-2/70 focus-visible:bg-surface-2 focus-visible:outline-none"
        data-testid="plan-row"
        data-id={p.id}
        data-state={p.estado}
      >
        <span className="relative aspect-[9/16] w-9 shrink-0 overflow-hidden rounded-md bg-surface-2">
          {img ? <img src={img} alt="" className="h-full w-full object-cover" loading="lazy" /> : <Film className="absolute inset-0 m-auto size-3.5 text-muted-foreground" aria-hidden />}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[13.5px] font-medium">{p.video_info.nome ?? "—"}</span>
          <span className="tabular block text-xs text-muted-foreground">{when}</span>
        </span>
        <PlanStateBadge state={p.estado} />
        <ChevronRight className="size-4 shrink-0 text-subtle-foreground" aria-hidden />
      </button>
    </li>
  );
}
