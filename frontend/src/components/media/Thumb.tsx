import { AlertTriangle, Loader2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { AdListItem, AdState } from "@/types/api";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

export function StatusBadge({ state, className }: { state: AdState; className?: string }) {
  const { t } = useTranslation();
  const tone: Record<AdState, string> = {
    pronto: "bg-success-soft text-success",
    produzindo: "bg-info-soft text-info",
    falhou: "bg-danger-soft text-danger",
    rascunho: "bg-surface-2 text-muted-foreground",
  };
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-2xs font-semibold", tone[state], className)}>
      {state === "produzindo" && <Loader2 className="size-3 animate-spin" aria-hidden />}
      {state === "falhou" && <AlertTriangle className="size-3" aria-hidden />}
      {t(`library.status.${state}`)}
    </span>
  );
}

/** Miniatura vertical (9:16) de um projeto: capa do vídeo pronto ou a foto do produto. */
export function AdThumb({ ad, className }: { ad: AdListItem; className?: string }) {
  const { t } = useTranslation();
  const img = ad.capa || ad.foto;
  return (
    <Link
      to={`/anuncio/${ad.id}`}
      className={cn("group block focus-visible:outline-none", className)}
      data-testid="ad-thumb"
      data-state={ad.estado}
    >
      <div className="relative aspect-[9/16] overflow-hidden rounded-xl border border-border bg-surface-2 shadow-xs transition-shadow duration-200 group-hover:shadow-md group-focus-visible:ring-[3px] group-focus-visible:ring-ring">
        {img && (
          <img
            src={img}
            alt=""
            loading="lazy"
            className={cn(
              "absolute inset-0 h-full w-full transition-transform duration-500 group-hover:scale-[1.03]",
              ad.capa ? "object-cover" : "object-contain p-3",
              ad.estado !== "pronto" && "opacity-70",
            )}
          />
        )}
        <div className="absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-black/50 to-transparent" aria-hidden />
        <StatusBadge state={ad.estado} className="absolute top-2 left-2 shadow-xs" />
        {ad.demonstracao && (
          <span className="absolute bottom-2 left-2 rounded-full bg-black/60 px-1.5 py-0.5 text-[10px] font-semibold text-white backdrop-blur">
            {t("common.demo")}
          </span>
        )}
      </div>
      <div className="mt-2 space-y-0.5 px-0.5">
        <p className="truncate text-[13px] font-medium">{ad.nome}</p>
        <p className="text-2xs text-muted-foreground">{formatDate(ad.criado)}</p>
      </div>
    </Link>
  );
}
