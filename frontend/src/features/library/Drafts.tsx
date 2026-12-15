import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FileClock, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { keys } from "@/hooks/queries";
import { formatDate } from "@/lib/format";
import { exampleMedia } from "@/lib/media";
import { api } from "@/services/api";
import type { SavedDraft } from "@/types/api";

const STEPS = ["setup", "custom", "review"] as const;

/** Criações guardadas pelo cliente ao sair da criação. Abrir continua de onde parou; nada aqui gera vídeo. */
export function DraftsSection({ drafts }: { drafts: SavedDraft[] }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [target, setTarget] = useState<SavedDraft | null>(null);
  const remove = useMutation({
    mutationFn: (id: string) => api.deleteDraft(id),
    onSuccess: () => {
      setTarget(null);
      void qc.invalidateQueries({ queryKey: keys.drafts });
      toast.success(t("library.drafts.deleted"));
    },
    onError: (e: Error) => toast.error(e.message),
  });

  if (!drafts.length) return null;
  return (
    <section className="mb-8" aria-labelledby="drafts-title" data-testid="drafts">
      <h2 id="drafts-title" className="mb-3 text-[15px] font-semibold tracking-tight">
        {t("library.drafts.title")} <span className="tabular font-normal text-muted-foreground">({drafts.length})</span>
      </h2>
      <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {drafts.map((r) => {
          const thumb = r.foto || (r.modo ? exampleMedia(r.modo).poster : "");
          return (
            <li key={r.id} className="card card-interactive flex items-center gap-3 p-3" data-testid={`draft-${r.id}`}>
              <div className="relative aspect-[9/16] w-12 shrink-0 overflow-hidden rounded-lg bg-surface-2">
                {thumb ? (
                  <img src={thumb} alt="" className="h-full w-full object-cover" loading="lazy" />
                ) : (
                  <FileClock className="absolute inset-0 m-auto size-4 text-muted-foreground" aria-hidden />
                )}
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate text-[13.5px] font-medium">{r.nome || t("library.drafts.untitled")}</p>
                <p className="truncate text-xs text-muted-foreground">
                  {[r.modo ? t(`modes.${r.modo}.name`) : "", t(`create.steps.${STEPS[r.etapa] ?? "setup"}`)]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
                <p className="text-xs text-muted-foreground">{t("library.drafts.edited", { date: formatDate(r.atualizado, true) })}</p>
              </div>
              <div className="flex shrink-0 items-center gap-1">
                <Button asChild size="sm" variant="outline">
                  <Link to={`/criar?rascunho=${encodeURIComponent(r.id)}`}>{t("library.drafts.continue")}</Link>
                </Button>
                <Button
                  size="icon-sm"
                  variant="ghost"
                  aria-label={t("library.drafts.delete")}
                  onClick={() => setTarget(r)}
                  data-testid={`draft-delete-${r.id}`}
                >
                  <Trash2 aria-hidden />
                </Button>
              </div>
            </li>
          );
        })}
      </ul>
      <Dialog open={!!target} onOpenChange={(o) => !o && !remove.isPending && setTarget(null)}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle>{t("library.drafts.deleteTitle")}</DialogTitle>
            <DialogDescription>{t("library.drafts.deleteBody")}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setTarget(null)} disabled={remove.isPending}>
              {t("common.cancel")}
            </Button>
            <Button
              variant="destructive"
              onClick={() => target && remove.mutate(target.id)}
              disabled={remove.isPending}
              data-testid="draft-delete-confirm"
            >
              {t("library.drafts.delete")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
