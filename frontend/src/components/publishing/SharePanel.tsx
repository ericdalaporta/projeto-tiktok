import { useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Check, Copy, Download, FlaskConical, Inbox, Loader2, Share2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import { errorMessage } from "@/components/layout/States";
import { Button } from "@/components/ui/button";
import { keys, useDraftUploads, useTikTok } from "@/hooks/queries";
import { api, newKey } from "@/services/api";
import type { Ad, DraftUpload } from "@/types/api";
import { cn } from "@/lib/utils";

/** O texto que o cliente cola no TikTok: descrição + hashtags (o modo rascunho do TikTok não leva a descrição). */
export function postText(ad: Pick<Ad, "legenda" | "hashtags">): string {
  return `${ad.legenda}\n\n${ad.hashtags.join(" ")}`.trim();
}

/** Compartilhar o ARQUIVO pelo menu nativo (Web Share API nível 2). Sem suporte: devolve "unsupported" e a tela
 *  oferece baixar + copiar. Cancelar o menu não é erro. */
export async function shareVideoFile(url: string, filename: string, text: string): Promise<"shared" | "cancelled" | "unsupported"> {
  const nav = globalThis.navigator as Navigator | undefined;
  if (!nav?.share || !nav.canShare) return "unsupported";
  const blob = await (await fetch(url, { credentials: "same-origin" })).blob();
  const file = new File([blob], filename, { type: "video/mp4" });
  if (!nav.canShare({ files: [file] })) return "unsupported";
  try {
    await nav.share({ files: [file], text });
    return "shared";
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") return "cancelled";
    throw e;
  }
}

/** O navegador PROMETE compartilhar arquivos? (a confirmação final é o canShare com o arquivo, no clique) */
export function canShareFiles(): boolean {
  const nav = globalThis.navigator as Navigator | undefined;
  return typeof nav?.share === "function" && typeof nav?.canShare === "function";
}

const TONE: Record<DraftUpload["estado"], string> = {
  preparado: "bg-info-soft text-info",
  upload_iniciado: "bg-info-soft text-info",
  enviado: "bg-info-soft text-info",
  aguardando_cliente: "bg-warning-soft text-warning",
  publicado_verificado: "bg-success-soft text-success",
  falhou: "bg-danger-soft text-danger",
  desconhecido: "bg-surface-2 text-muted-foreground",
};

/** Revisar e levar o vídeo ao TikTok: compartilhar (menu nativo), baixar, copiar o texto, o passo a passo no app
 *  (produto e rótulo de IA) e o envio como rascunho (SIMULADO enquanto a integração oficial não existe). */
export function SharePanel({ ad, src }: { ad: Ad; src: string }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [copied, setCopied] = useState(false);
  const [shareMsg, setShareMsg] = useState("");
  const [sharing, setSharing] = useState(false);
  const supportsShare = canShareFiles();
  const tiktok = useTikTok();
  const drafts = useDraftUploads(ad.id);
  const accounts = tiktok.data?.contas ?? [];
  const key = useRef(newKey("rasc"));
  const text = postText(ad);

  const send = useMutation({
    mutationFn: () => api.sendDraft(ad.id, { conta: accounts[0]!.id, chave: key.current }),
    onSuccess: () => {
      key.current = newKey("rasc");
      void qc.invalidateQueries({ queryKey: keys.draftUploads(ad.id) });
    },
  });

  async function copy() {
    await navigator.clipboard?.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }
  async function share() {
    setSharing(true);
    setShareMsg("");
    try {
      const r = await shareVideoFile(src, ad.arquivo, text);
      if (r === "unsupported") setShareMsg(t("share.unsupported"));
    } catch {
      setShareMsg(t("share.failed"));
    } finally {
      setSharing(false);
    }
  }

  const realPerson = drafts.data?.pessoa_real ?? false;
  const envios = drafts.data?.envios ?? [];
  const active = envios.some((e) => e.estado !== "falhou");

  return (
    <section className="space-y-4 card p-5" aria-labelledby="share-title" data-testid="share-panel">
      <div className="space-y-1">
        <h2 id="share-title" className="text-[15px] font-semibold">
          {t("share.title")}
        </h2>
        <p className="text-[13px] text-muted-foreground">{t("share.subtitle")}</p>
      </div>

      <div className="flex flex-wrap gap-2">
        {supportsShare && (
          <Button onClick={() => void share()} disabled={sharing} data-testid="share-video">
            {sharing ? <Loader2 className="animate-spin" aria-hidden /> : <Share2 aria-hidden />} {t("share.share")}
          </Button>
        )}
        <Button asChild variant={supportsShare ? "outline" : "default"}>
          <a href={src} download={ad.arquivo} data-testid="share-download">
            <Download aria-hidden /> {t("share.download")}
          </a>
        </Button>
        <Button variant="outline" onClick={() => void copy()} data-testid="share-copy">
          {copied ? <Check aria-hidden /> : <Copy aria-hidden />} {copied ? t("video.copied") : t("share.copy")}
        </Button>
      </div>
      {shareMsg && (
        <p role="status" className="text-xs text-muted-foreground">
          {shareMsg}
        </p>
      )}
      {supportsShare && <p className="text-2xs text-subtle-foreground">{t("share.textNote")}</p>}

      {ad.chamada_carrinho && (
        <p className="flex items-start gap-2 rounded-xl bg-warning-soft p-3 text-[13px] text-warning" data-testid="share-cart-warning">
          <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden /> {t("share.cartWarning")}
        </p>
      )}

      <div className="rounded-xl bg-surface-2 p-4">
        <p className="mb-2 text-[13px] font-semibold">{t("share.stepsTitle")}</p>
        <ol className="list-decimal space-y-1.5 pl-5 text-[13px] text-muted-foreground" data-testid="share-steps">
          <li>{t("share.steps.open")}</li>
          <li>{t("share.steps.paste")}</li>
          <li>{t("share.steps.product")}</li>
          <li>{t("share.steps.ai")}</li>
          <li>{t("share.steps.publish")}</li>
        </ol>
      </div>

      <div className="space-y-3 border-t border-border pt-4" data-testid="draft-upload">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="flex items-center gap-1.5 text-[13px] font-semibold">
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
      </div>
    </section>
  );
}
