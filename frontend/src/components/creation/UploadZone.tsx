import { useCallback, useEffect, useId, useRef, useState } from "react";
import { ImagePlus, Loader2, RefreshCw, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/components/layout/States";
import { ApiError, uploadImage } from "@/services/api";
import { cn } from "@/lib/utils";

const TYPES = ["image/png", "image/jpeg", "image/webp"];
const MAX = 20 * 1024 * 1024;

/** Envio de imagem: arrastar, colar (Ctrl+V), escolher ou tirar foto no celular; progresso, troca e validação. */
export function UploadZone({
  label,
  hint,
  value,
  onChange,
  pasteTarget = false,
  size = "lg",
  badge,
  required = false,
  testId,
}: {
  label: string;
  hint?: string;
  value: string;
  onChange: (url: string) => void;
  pasteTarget?: boolean;
  size?: "lg" | "sm";
  badge?: string;
  required?: boolean;
  testId?: string;
}) {
  const { t } = useTranslation();
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState("");

  const send = useCallback(
    async (file: File | undefined | null) => {
      if (!file) return;
      setError("");
      if (!TYPES.includes(file.type)) return setError(t("create.product.invalidType"));
      if (file.size > MAX) return setError(t("create.product.tooLarge"));
      setProgress(0);
      try {
        const r = await uploadImage(file, setProgress);
        onChange(r.url);
      } catch (e) {
        // 415: o conteúdo não é imagem (a mensagem do servidor também cita vídeo, que aqui não se aplica)
        setError(e instanceof ApiError && e.status === 415 ? t("create.product.invalidType") : errorMessage(e, t));
      } finally {
        setProgress(null);
      }
    },
    [onChange, t],
  );

  useEffect(() => {
    if (!pasteTarget) return;
    const onPaste = (e: ClipboardEvent) => {
      const f = Array.from(e.clipboardData?.files ?? []).find((x) => x.type.startsWith("image/"));
      if (f) {
        e.preventDefault();
        void send(f);
      }
    };
    window.addEventListener("paste", onPaste);
    return () => window.removeEventListener("paste", onPaste);
  }, [pasteTarget, send]);

  const busy = progress !== null;
  return (
    <div className="space-y-2" data-testid={testId}>
      <div className="flex items-center justify-between gap-2">
        <label htmlFor={id} className="text-[13px] font-medium">
          {label}
          {required && <span className="ml-1 text-muted-foreground" aria-hidden>*</span>}
        </label>
        {badge && <span className="rounded-full bg-surface-2 px-2 py-0.5 text-2xs font-medium text-muted-foreground">{badge}</span>}
      </div>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDrag(true);
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          void send(e.dataTransfer.files?.[0]);
        }}
        className={cn(
          "relative flex items-center gap-4 rounded-xl border border-dashed transition-colors",
          size === "lg" ? "min-h-40 p-4" : "min-h-24 p-3",
          drag ? "border-tint bg-tint-soft" : value ? "border-border bg-surface" : "border-border-strong bg-surface hover:bg-surface-2/60",
        )}
      >
        {value ? (
          <>
            <img
              src={value}
              alt=""
              className={cn("shrink-0 rounded-lg border border-border bg-surface-2 object-contain", size === "lg" ? "h-32 w-24" : "h-16 w-12")}
            />
            <div className="min-w-0 flex-1 space-y-2">
              <p className="text-[13px] text-muted-foreground">{hint}</p>
              <div className="flex flex-wrap gap-2">
                <Button type="button" variant="outline" size="sm" onClick={() => input.current?.click()} disabled={busy}>
                  <RefreshCw aria-hidden /> {t("common.replace")}
                </Button>
                <Button type="button" variant="ghost" size="sm" onClick={() => onChange("")} disabled={busy}>
                  <X aria-hidden /> {t("common.remove")}
                </Button>
              </div>
            </div>
          </>
        ) : (
          <button
            type="button"
            onClick={() => input.current?.click()}
            className="flex w-full flex-col items-center justify-center gap-2 text-center"
            disabled={busy}
          >
            <span className="grid size-10 place-items-center rounded-xl bg-surface-2 text-muted-foreground">
              {busy ? <Loader2 className="size-5 animate-spin" aria-hidden /> : <ImagePlus className="size-5" aria-hidden />}
            </span>
            <span className="text-[13px] text-muted-foreground">
              {busy ? (
                t("create.product.uploading", { pct: Math.round((progress ?? 0) * 100) })
              ) : (
                <>
                  {pasteTarget ? t("create.product.drop") : null}{" "}
                  <span className="font-medium text-foreground underline underline-offset-2">{t("create.product.pick")}</span>
                </>
              )}
            </span>
            {hint && !busy && <span className="max-w-xs text-2xs text-subtle-foreground">{hint}</span>}
          </button>
        )}
        {busy && (
          <div className="absolute inset-x-3 bottom-2 h-1 overflow-hidden rounded-full bg-surface-3">
            <div className="h-full bg-tint transition-[width]" style={{ width: `${Math.round((progress ?? 0) * 100)}%` }} />
          </div>
        )}
        <input
          ref={input}
          id={id}
          type="file"
          aria-required={required || undefined}
          accept={TYPES.join(",")}
          className="sr-only"
          onChange={(e) => {
            void send(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
      </div>
      {error && (
        <p role="alert" className="text-[13px] text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
