import { AlertTriangle, Loader2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { AdListItem, AdState } from "@/types/api";
import { formatDate, formatSeconds } from "@/lib/format";
import { cn } from "@/lib/utils";
import { AdMenu } from "./AdMenu";

/** Estado discreto: um ponto e uma palavra; "pronto" nem aparece na miniatura (é o normal). */
export function StatusBadge({ state, className }: { state: AdState; className?: string }) {
  const { t } = useTranslation();
  const tone: Record<AdState, string> = {
    pronto: "text-success",
    produzindo: "text-foreground",
    falhou: "text-danger",
    rascunho: "text-muted-foreground",
  };
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full bg-surface/95 px-2 py-0.5 text-2xs font-medium shadow-xs backdrop-blur", tone[state], className)}>
      {state === "produzindo" ? (
        <Loader2 className="size-3 animate-spin" aria-hidden />
      ) : state === "falhou" ? (
        <AlertTriangle className="size-3" aria-hidden />
      ) : (
        <span className="size-1.5 rounded-full bg-current" aria-hidden />
      )}
      {t(`library.status.${state}`)}
    </span>
  );
}

/** Miniatura vertical (9:16) de um projeto: capa do vídeo pronto ou a foto do produto. Vídeo que falhou nunca toca. */
export function AdThumb({ ad, className, menu = true }: { ad: AdListItem; className?: string; menu?: boolean }) {
  const { t } = useTranslation();
  const img = ad.capa || ad.foto;
  return (
    <div className={cn("group relative", className)} data-testid="ad-thumb" data-state={ad.estado}>
      <Link to={`/anuncio/${ad.id}`} className="block focus-visible:outline-none">
        <div className="relative aspect-[9/16] overflow-hidden rounded-xl border border-[var(--card-border)] bg-surface-2 shadow-[var(--shadow-card)] transition-shadow duration-200 group-hover:shadow-[var(--shadow-card-hover)] group-focus-visible:ring-[3px] group-focus-visible:ring-ring">
          {img && (
            <img
              src={img}
              alt=""
              loading="lazy"
              className={cn(
                "absolute inset-0 h-full w-full transition-transform duration-500 group-hover:scale-[1.02]",
                ad.capa ? "object-cover" : "object-contain p-4",
                ad.estado !== "pronto" && "opacity-60 grayscale-[30%]",
              )}
            />
          )}
          {ad.estado !== "pronto" && <StatusBadge state={ad.estado} className="absolute bottom-2 left-2" />}
          {ad.estado === "pronto" && ad.duracao_s ? (
            <span className="tabular absolute bottom-2 left-2 rounded-md bg-black/55 px-1.5 py-0.5 text-[10.5px] font-medium text-white backdrop-blur-sm">
              {formatSeconds(ad.duracao_s)}
            </span>
          ) : null}
          {ad.demonstracao && (
            <span className="absolute top-2 left-2 rounded-md bg-black/55 px-1.5 py-0.5 text-[10px] font-medium text-white backdrop-blur-sm">
              {t("common.demo")}
            </span>
          )}
        </div>
        <div className="mt-2 space-y-0.5 px-0.5 pr-8">
          <p className="truncate text-[13px] font-medium">{ad.nome}</p>
          <p className="truncate text-2xs text-muted-foreground">
            {[ad.modo ? t(`modes.${ad.modo}.name`) : "", formatDate(ad.criado)].filter(Boolean).join(" · ")}
          </p>
        </div>
      </Link>
      {menu && <AdMenu ad={ad} className="absolute top-2 right-2 opacity-100 transition-opacity lg:opacity-0 lg:group-focus-within:opacity-100 lg:group-hover:opacity-100 data-[state=open]:opacity-100" />}
    </div>
  );
}
