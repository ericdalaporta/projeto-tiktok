import { useRef } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, Inbox, Loader2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { errorMessage } from "@/components/layout/States";
import { Button } from "@/components/ui/button";
import { keys, useDraftUploads, useTikTok } from "@/hooks/queries";
import { api, newKey } from "@/services/api";
import type { Ad, DraftUpload } from "@/types/api";
import { cn } from "@/lib/utils";

const TONE: Record<DraftUpload["estado"], string> = {
  preparado: "bg-info-soft text-info",
  upload_iniciado: "bg-info-soft text-info",
  enviado: "bg-info-soft text-info",
  aguardando_cliente: "bg-warning-soft text-warning",
  publicado_verificado: "bg-success-soft text-success",
  falhou: "bg-danger-soft text-danger",
  desconhecido: "bg-surface-2 text-muted-foreground",
};

/** Envio como rascunho para a caixa de entrada do TikTok: SIMULADO enquanto a integração oficial não existe. Vídeo com
 *  pessoa real nunca é enviado pela Cenara (a mesma regra da publicação automática). */
export function DraftUploadPanel({ ad }: { ad: Pick<Ad, "id"> }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const tiktok = useTikTok();
  const drafts = useDraftUploads(ad.id);
  const accounts = tiktok.data?.contas ?? [];
  const key = useRef(newKey("rasc"));
  const send = useMutation({
    mutationFn: () => api.sendDraft(ad.id, { conta: accounts[0]!.id, chave: key.current }),
    onSuccess: () => {
      key.current = newKey("rasc");
      void qc.invalidateQueries({ queryKey: keys.draftUploads(ad.id) });
    },
  });
  const realPerson = drafts.data?.pessoa_real ?? false;
  const envios = drafts.data?.envios ?? [];
  const active = envios.some((e) => e.estado !== "falhou");

  return (
    <section className="space-y-3 card p-5" data-testid="draft-upload">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-1.5 text-[14px] font-semibold">
          <Inbox className="size-4" aria-hidden /> {t("share.draft.title")}
        </p>
        <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-warning-soft px-2 py-0.5 text-2xs font-semibold text-warning">
          <FlaskConical className="size-3" aria-hidden /> {t("publishing.kinds.simulated")}
        </span>
      </div>
      <p className="text-xs text-muted-foreground">{t("share.draft.hint")}</p>
      {realPerson ? (
        <p className="text-xs text-danger" data-testid="draft-real-person">
          {t("share.draft.realPerson")}
        </p>
      ) : accounts.length === 0 ? (
        <p className="text-xs text-muted-foreground">{t("share.draft.needsAccount")}</p>
      ) : (
        <Button size="sm" variant="outline" onClick={() => send.mutate()} disabled={send.isPending || active} data-testid="draft-send">
          {send.isPending && <Loader2 className="animate-spin" aria-hidden />} {t("share.draft.send")}
        </Button>
      )}
      {send.isError && (
        <p role="alert" className="text-xs text-danger">
          {errorMessage(send.error, t)}
        </p>
      )}
      {envios.length > 0 && (
        <ul className="space-y-1.5">
          {envios.map((e) => (
            <li key={e.id} className="flex flex-wrap items-center gap-2 text-[13px]" data-testid="draft-state" data-state={e.estado}>
              <span className={cn("rounded-full px-2 py-0.5 text-2xs font-semibold", TONE[e.estado])}>{t(`share.draft.states.${e.estado}`)}</span>
              {e.estado === "aguardando_cliente" && <span className="text-xs text-muted-foreground">{t("share.draft.finishInApp")}</span>}
              {e.erro && <span className="w-full text-xs text-danger">{e.erro}</span>}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
