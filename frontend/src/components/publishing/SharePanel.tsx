import { useRef, useState } from "react";
import { AlertTriangle, Download, Loader2, Share2, UserRound } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import type { Ad } from "@/types/api";
import { CopyButton } from "./CopyButton";

/** O texto que o cliente cola no TikTok: descrição + hashtags (o modo rascunho do TikTok não leva a descrição). */
export function postText(ad: Pick<Ad, "legenda" | "hashtags">): string {
  return `${ad.legenda}\n\n${ad.hashtags.join(" ")}`.trim();
}

/** O navegador PROMETE compartilhar arquivos? (a confirmação final é o canShare com o arquivo, no clique) */
export function canShareFiles(): boolean {
  const nav = globalThis.navigator as Navigator | undefined;
  return typeof nav?.share === "function" && typeof nav?.canShare === "function";
}

export type FetchOutcome = File | "expired" | "failed";
export type ShareOutcome = "shared" | "cancelled" | "unsupported" | "needs-tap" | "failed";

/** Baixa o vídeo para compartilhar como ARQUIVO. Confere a resposta antes de criar o arquivo: link vencido ou sem
 *  permissão ("expired"), erro do servidor, tipo que não é vídeo ou arquivo vazio ("failed"). */
export async function fetchVideoFile(url: string, filename: string): Promise<FetchOutcome> {
  let res: Response;
  try {
    res = await fetch(url, { credentials: "same-origin" });
  } catch {
    return "failed";
  }
  if ([401, 403, 404, 410].includes(res.status)) return "expired";
  if (!res.ok) return "failed";
  const type = (res.headers.get("content-type") ?? "").split(";")[0]!.trim().toLowerCase();
  if (!type.startsWith("video/")) return "failed";
  let blob: Blob;
  try {
    blob = await res.blob();                       // a conexão pode cair no meio do arquivo
  } catch {
    return "failed";
  }
  if (!blob.size) return "failed";
  return new File([blob], filename, { type: type === "video/quicktime" ? type : "video/mp4" });
}

/** Abre o menu nativo com o arquivo (Web Share nível 2). Cancelar o menu não é erro; perder o toque do usuário
 *  (o download demorou) pede um segundo toque em vez de falhar. */
export async function shareFile(file: File, text: string): Promise<ShareOutcome> {
  const nav = globalThis.navigator as (Navigator & { userActivation?: { isActive: boolean } }) | undefined;
  if (!nav?.share || !nav.canShare) return "unsupported";
  let ok = false;
  try {
    ok = nav.canShare({ files: [file] });
  } catch {
    ok = false;
  }
  if (!ok) return "unsupported";
  if (nav.userActivation && !nav.userActivation.isActive) return "needs-tap";
  try {
    await nav.share({ files: [file], text });
    return "shared";
  } catch (e) {
    const name = e instanceof DOMException || e instanceof Error ? e.name : "";
    if (name === "AbortError") return "cancelled";
    if (name === "NotAllowedError") return "needs-tap";
    if (name === "TypeError" || name === "DataError") return "unsupported";
    return "failed";
  }
}

/** Levar o vídeo ao TikTok com a ajuda da Cenara: compartilhar o arquivo (menu nativo), baixar, copiar o texto e o
 *  passo a passo no app. A Cenara não publica nem confirma publicação: quem publica é o cliente, no TikTok. */
export function SharePanel({
  src,
  filename,
  text,
  cartWarning = false,
  realPerson = false,
}: {
  src: string;
  filename: string;
  text: string;
  cartWarning?: boolean;
  realPerson?: boolean;
}) {
  const { t } = useTranslation();
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [again, setAgain] = useState(false);
  const running = useRef(false);
  const supportsShare = canShareFiles();

  async function share() {
    if (running.current) return; // clique duplo: um compartilhamento por vez
    running.current = true;
    setBusy(true);
    setMsg("");
    try {
      let f = file;
      if (!f) {
        const got = await fetchVideoFile(src, filename);
        if (got === "expired") return setMsg(t("share.expired"));
        if (got === "failed") return setMsg(t("share.failed"));
        f = got;
        setFile(got);
      }
      const r = await shareFile(f, text);
      setAgain(r === "needs-tap");
      if (r === "unsupported") setMsg(t("share.unsupported"));
      else if (r === "needs-tap") setMsg(t("share.tapAgain"));
      else if (r === "failed") setMsg(t("share.failed"));
      else if (r === "shared") setMsg(t("share.shared"));
    } finally {
      running.current = false;
      setBusy(false);
    }
  }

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
          <Button onClick={() => void share()} disabled={busy} data-testid={again ? "share-now" : "share-video"}>
            {busy ? <Loader2 className="animate-spin" aria-hidden /> : <Share2 aria-hidden />} {again ? t("share.shareNow") : t("share.share")}
          </Button>
        )}
        <Button asChild variant={supportsShare ? "outline" : "default"}>
          <a href={src} download={filename} data-testid="share-download">
            <Download aria-hidden /> {t("share.download")}
          </a>
        </Button>
        <CopyButton text={text} label={t("share.copy")} testId="share-copy" size="default" />
      </div>
      {msg && (
        <p role="status" className="text-xs text-muted-foreground" data-testid="share-status">
          {msg}
        </p>
      )}
      {supportsShare && <p className="text-2xs text-subtle-foreground">{t("share.textNote")}</p>}

      {cartWarning && (
        <p className="flex items-start gap-2 rounded-xl bg-warning-soft p-3 text-[13px] text-warning" data-testid="share-cart-warning">
          <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden /> {t("share.cartWarning")}
        </p>
      )}
      {realPerson && (
        <p className="flex items-start gap-2 rounded-xl bg-surface-2 p-3 text-[13px] text-muted-foreground" data-testid="share-real-person">
          <UserRound className="mt-0.5 size-4 shrink-0" aria-hidden /> {t("share.realPerson")}
        </p>
      )}

      <div className="rounded-xl bg-surface-2 p-4">
        <p className="mb-2 text-[13px] font-semibold">{t("share.stepsTitle")}</p>
        <ol className="list-decimal space-y-1.5 pl-5 text-[13px] text-muted-foreground" data-testid="share-steps">
          <li>{t("share.steps.open")}</li>
          <li>{t("share.steps.account")}</li>
          <li>{t("share.steps.paste")}</li>
          <li>{t("share.steps.ai")}</li>
          <li>{t("share.steps.publish")}</li>
        </ol>
      </div>
    </section>
  );
}
