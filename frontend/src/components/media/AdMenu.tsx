import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Copy, Download, Loader2, MoreHorizontal, Pencil, Play, RotateCw, Send, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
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
import { fromDuplicate } from "@/features/create/draft";
import { keys } from "@/hooks/queries";
import { api } from "@/services/api";
import type { Ad, AdListItem } from "@/types/api";
import { cn } from "@/lib/utils";

type Item = AdListItem & Partial<Pick<Ad, "arquivo">>;

/** Ações de um vídeo. Só aparece o que se aplica: vídeo que não terminou não tem "Assistir", "Baixar" nem "Publicar". */
export function AdMenu({ ad, className, inPage = false }: { ad: Item; className?: string; inPage?: boolean }) {
  const { t } = useTranslation();
  const nav = useNavigate();
  const qc = useQueryClient();
  const [rename, setRename] = useState(false);
  const [remove, setRemove] = useState(false);
  const [name, setName] = useState(ad.nome);
  const ready = ad.estado === "pronto" && !!ad.video;

  const refresh = () => {
    void qc.invalidateQueries({ queryKey: keys.ads });
    void qc.invalidateQueries({ queryKey: keys.ad(ad.id) });
  };
  const doRename = useMutation({
    mutationFn: () => api.editAd(ad.id, { nome: name.trim() }),
    onSuccess: () => {
      setRename(false);
      refresh();
      toast.success(t("library.renamed"));
    },
  });
  const doDelete = useMutation({
    mutationFn: () => api.deleteAd(ad.id),
    onSuccess: () => {
      setRemove(false);
      void qc.invalidateQueries({ queryKey: keys.ads });
      toast.success(t("library.deleted"));
      if (inPage) void nav("/meus-videos");
    },
  });
  // Duplicar = um RASCUNHO guardado com as mesmas escolhas (aparece em Rascunhos). Nada é gerado nem cobrado.
  const duplicate = useMutation({
    mutationFn: async () => api.saveDraft(fromDuplicate((await api.duplicate(ad.id)).rascunho), 0),
    onSuccess: (r) => {
      void qc.invalidateQueries({ queryKey: keys.drafts });
      toast.success(t("library.duplicated"));
      void nav(`/criar?rascunho=${encodeURIComponent(r.id)}`);
    },
    onError: (e) => toast.error(errorMessage(e, t)),
  });

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant={inPage ? "outline" : "secondary"}
            size="icon-sm"
            aria-label={t("library.actions", { name: ad.nome })}
            className={cn(!inPage && "bg-surface/90 shadow-xs backdrop-blur hover:bg-surface", className)}
            data-testid="ad-menu"
          >
            {duplicate.isPending ? <Loader2 className="animate-spin" /> : <MoreHorizontal />}
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-48">
          {ready && !inPage && (
            <DropdownMenuItem onSelect={() => void nav(`/anuncio/${ad.id}`)}>
              <Play /> {t("library.watch")}
            </DropdownMenuItem>
          )}
          {ready && (
            <DropdownMenuItem asChild>
              <a href={ad.video!} download={ad.arquivo ?? `${ad.nome}.mp4`}>
                <Download /> {t("video.download")}
              </a>
            </DropdownMenuItem>
          )}
          {ad.estado === "falhou" && !inPage && (
            <DropdownMenuItem onSelect={() => void nav(`/anuncio/${ad.id}`)}>
              <RotateCw /> {t("video.retry")}
            </DropdownMenuItem>
          )}
          {ad.foto && (
            <DropdownMenuItem onSelect={() => duplicate.mutate()} data-testid="menu-duplicate">
              <Copy /> {t("library.duplicate")}
            </DropdownMenuItem>
          )}
          <DropdownMenuItem
            onSelect={() => {
              setName(ad.nome);
              setRename(true);
            }}
            data-testid="menu-rename"
          >
            <Pencil /> {t("library.rename")}
          </DropdownMenuItem>
          {ready && (
            <DropdownMenuItem onSelect={() => void nav(`/anuncio/${ad.id}#publicar`)}>
              <Send /> {t("library.publish")}
            </DropdownMenuItem>
          )}
          {ad.estado !== "produzindo" && (
            <>
              <DropdownMenuSeparator />
              <DropdownMenuItem variant="destructive" onSelect={() => setRemove(true)} data-testid="menu-delete">
                <Trash2 /> {t("library.delete")}
              </DropdownMenuItem>
            </>
          )}
        </DropdownMenuContent>
      </DropdownMenu>

      <Dialog open={rename} onOpenChange={setRename}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("library.rename")}</DialogTitle>
            <DialogDescription>{t("library.renameHint")}</DialogDescription>
          </DialogHeader>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (name.trim()) doRename.mutate();
            }}
            className="space-y-3"
          >
            <Input value={name} maxLength={80} onChange={(e) => setName(e.target.value)} aria-label={t("library.renameLabel")} autoFocus data-testid="rename-input" />
            {doRename.isError && <p className="text-[13px] text-danger">{errorMessage(doRename.error, t)}</p>}
            <DialogFooter>
              <DialogClose asChild>
                <Button type="button" variant="ghost">
                  {t("common.cancel")}
                </Button>
              </DialogClose>
              <Button type="submit" disabled={!name.trim() || doRename.isPending} data-testid="rename-save">
                {t("common.save")}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={remove} onOpenChange={setRemove}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("library.delete")}</DialogTitle>
            <DialogDescription>{t("video.deleteConfirm")}</DialogDescription>
          </DialogHeader>
          {doDelete.isError && <p className="text-[13px] text-danger">{errorMessage(doDelete.error, t)}</p>}
          <DialogFooter>
            <DialogClose asChild>
              <Button variant="ghost">{t("common.cancel")}</Button>
            </DialogClose>
            <Button variant="destructive" onClick={() => doDelete.mutate()} disabled={doDelete.isPending} data-testid="delete-confirm">
              {t("common.remove")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
