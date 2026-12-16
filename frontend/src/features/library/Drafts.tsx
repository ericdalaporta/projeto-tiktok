import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Copy, FileClock, Loader2, MoreHorizontal, Pencil, PenLine, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { toast } from "sonner";
import { errorMessage } from "@/components/layout/States";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { keys } from "@/hooks/queries";
import { formatDate } from "@/lib/format";
import { exampleMedia } from "@/lib/media";
import { cn } from "@/lib/utils";
import { api } from "@/services/api";
import type { SavedDraft } from "@/types/api";
import { draftTitle, STEPS } from "./filters";

const continueUrl = (id: string) => `/criar?rascunho=${encodeURIComponent(id)}`;

/** Um rascunho da criação: escolhas guardadas, nada produzido. Continuar abre a criação onde parou; renomear,
 *  duplicar e excluir não usam a franquia. */
export function DraftCard({ draft }: { draft: SavedDraft }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const nav = useNavigate();
  const [rename, setRename] = useState(false);
  const [remove, setRemove] = useState(false);
  const title = draftTitle(draft) || t("library.drafts.untitled");
  const [name, setName] = useState(title);
  const poster = draft.modo ? exampleMedia(draft.modo).poster : "";
  const step = Math.min(Math.max(draft.etapa, 0), STEPS.length - 1);

  const refresh = () => void qc.invalidateQueries({ queryKey: keys.drafts });
  const doRename = useMutation({
    mutationFn: () => api.renameDraft(draft.id, name.trim()),
    onSuccess: () => {
      setRename(false);
      refresh();
      toast.success(t("library.renamed"));
    },
  });
  const doDuplicate = useMutation({
    mutationFn: () => api.duplicateDraft(draft.id),
    onSuccess: () => {
      refresh();
      toast.success(t("library.drafts.duplicated"));
    },
    onError: (e) => toast.error(errorMessage(e, t)),
  });
  const doDelete = useMutation({
    mutationFn: () => api.deleteDraft(draft.id),
    onSuccess: () => {
      setRemove(false);
      refresh();
      toast.success(t("library.drafts.deleted"));
    },
  });

  return (
    <div className="group relative" data-testid="draft-card" data-id={draft.id}>
      <Link to={continueUrl(draft.id)} className="block focus-visible:outline-none" aria-label={t("library.drafts.continueName", { name: title })}>
        <div className="relative aspect-[9/16] overflow-hidden rounded-xl border border-dashed border-border-strong bg-surface-2 transition-shadow duration-200 group-hover:shadow-[var(--shadow-card-hover)] group-focus-visible:ring-[3px] group-focus-visible:ring-ring">
          {draft.foto ? (
            <img src={draft.foto} alt="" loading="lazy" className="absolute inset-0 h-full w-full object-contain p-4" />
          ) : poster ? (
            <img src={poster} alt="" loading="lazy" className="absolute inset-0 h-full w-full object-cover opacity-40 grayscale" />
          ) : (
            <FileClock className="absolute inset-0 m-auto size-6 text-muted-foreground" aria-hidden />
          )}
          <span className="absolute top-2 left-2 inline-flex items-center gap-1 rounded-full bg-surface/95 px-2 py-0.5 text-2xs font-medium text-muted-foreground shadow-xs backdrop-blur">
            <PenLine className="size-3" aria-hidden /> {t("library.status.rascunho")}
          </span>
          <div className="absolute inset-x-2 bottom-2 rounded-lg bg-surface/95 px-2 py-1.5 shadow-xs backdrop-blur" data-testid="draft-progress">
            <div className="flex items-center justify-between gap-2 text-2xs">
              <span className="truncate font-medium">{t(`create.steps.${STEPS[step] ?? "setup"}`)}</span>
              <span className="tabular shrink-0 text-muted-foreground">{t("library.drafts.step", { n: step + 1, total: STEPS.length })}</span>
            </div>
            <div className="mt-1 flex gap-0.5" aria-hidden>
              {STEPS.map((s, i) => (
                <span key={s} className={cn("h-1 flex-1 rounded-full", i <= step ? "bg-foreground" : "bg-surface-3")} />
              ))}
            </div>
          </div>
        </div>
        <div className="mt-2 space-y-0.5 px-0.5 pr-8">
          <p className="truncate text-[13px] font-medium">{title}</p>
          <p className="truncate text-2xs text-muted-foreground">
            {[draft.modo ? t(`modes.${draft.modo}.name`) : "", t("library.drafts.edited", { date: formatDate(draft.atualizado, true) })]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
      </Link>

      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant="secondary"
            size="icon-sm"
            aria-label={t("library.actions", { name: title })}
            className="absolute top-2 right-2 bg-surface/90 shadow-xs backdrop-blur hover:bg-surface lg:opacity-0 lg:group-focus-within:opacity-100 lg:group-hover:opacity-100 data-[state=open]:opacity-100"
            data-testid="draft-menu"
          >
            {doDuplicate.isPending ? <Loader2 className="animate-spin" /> : <MoreHorizontal />}
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-48">
          <DropdownMenuItem onSelect={() => void nav(continueUrl(draft.id))} data-testid="draft-continue">
            <PenLine /> {t("library.drafts.continue")}
          </DropdownMenuItem>
          <DropdownMenuItem
            onSelect={() => {
              setName(title);
              setRename(true);
            }}
            data-testid="draft-rename"
          >
            <Pencil /> {t("library.rename")}
          </DropdownMenuItem>
          <DropdownMenuItem onSelect={() => doDuplicate.mutate()} data-testid="draft-duplicate">
            <Copy /> {t("library.duplicate")}
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          <DropdownMenuItem variant="destructive" onSelect={() => setRemove(true)} data-testid="draft-delete">
            <Trash2 /> {t("library.delete")}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <Dialog open={rename} onOpenChange={(o) => !doRename.isPending && setRename(o)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("library.drafts.renameTitle")}</DialogTitle>
            <DialogDescription>{t("library.drafts.renameHint")}</DialogDescription>
          </DialogHeader>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (name.trim()) doRename.mutate();
            }}
            className="space-y-3"
          >
            <Input value={name} maxLength={80} onChange={(e) => setName(e.target.value)} aria-label={t("library.drafts.renameLabel")} autoFocus data-testid="draft-rename-input" />
            {doRename.isError && <p className="text-[13px] text-danger">{errorMessage(doRename.error, t)}</p>}
            <DialogFooter>
              <DialogClose asChild>
                <Button type="button" variant="ghost">
                  {t("common.cancel")}
                </Button>
              </DialogClose>
              <Button type="submit" disabled={!name.trim() || doRename.isPending} data-testid="draft-rename-save">
                {t("common.save")}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={remove} onOpenChange={(o) => !doDelete.isPending && setRemove(o)}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle>{t("library.drafts.deleteTitle")}</DialogTitle>
            <DialogDescription>{t("library.drafts.deleteBody")}</DialogDescription>
          </DialogHeader>
          {doDelete.isError && <p className="text-[13px] text-danger">{errorMessage(doDelete.error, t)}</p>}
          <DialogFooter>
            <DialogClose asChild>
              <Button variant="outline" disabled={doDelete.isPending}>
                {t("common.cancel")}
              </Button>
            </DialogClose>
            <Button variant="destructive" onClick={() => doDelete.mutate()} disabled={doDelete.isPending} data-testid="draft-delete-confirm">
              {t("library.drafts.delete")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
