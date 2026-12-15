import type { ReactNode } from "react";
import { AlertCircle, RotateCw } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/services/api";
import { cn } from "@/lib/utils";

export function PageSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true">
      <Skeleton className="h-8 w-48" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 3 }, (_, i) => (
          <Skeleton key={i} className="h-40 rounded-xl" />
        ))}
      </div>
    </div>
  );
}

export function errorMessage(e: unknown, t: (k: "common.errorGeneric" | "common.errorOffline") => string): string {
  if (e instanceof ApiError) {
    if (e.status === 0) return t("common.errorOffline");
    if (e.message) return e.message;
  }
  return t("common.errorGeneric");
}

export function ErrorState({ error, onRetry, className }: { error: unknown; onRetry?: () => void; className?: string }) {
  const { t } = useTranslation();
  return (
    <div role="alert" className={cn("flex flex-col items-start gap-3 rounded-xl border border-border bg-surface p-5", className)}>
      <div className="flex items-center gap-2 font-medium">
        <AlertCircle className="size-4 text-danger" aria-hidden />
        {t("errors.title")}
      </div>
      <p className="text-muted-foreground">{errorMessage(error, t)}</p>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          <RotateCw aria-hidden /> {t("common.retry")}
        </Button>
      )}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  body,
  action,
  className,
}: {
  icon?: ReactNode;
  title: string;
  body?: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-3 rounded-2xl border border-dashed border-border-strong px-6 py-14 text-center", className)}>
      {icon && <div className="grid size-11 place-items-center rounded-xl bg-surface-2 text-muted-foreground">{icon}</div>}
      <div className="space-y-1">
        <p className="text-[15px] font-semibold">{title}</p>
        {body && <p className="mx-auto max-w-sm text-muted-foreground">{body}</p>}
      </div>
      {action}
    </div>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-col gap-3 sm:mb-8 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0 space-y-1">
        <h1 className="text-[26px] leading-tight font-semibold sm:text-[28px]">{title}</h1>
        {subtitle && <p className="max-w-2xl text-muted-foreground">{subtitle}</p>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function Section({ title, action, children, className }: { title: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cn("space-y-3", className)}>
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-[15px] font-semibold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}
