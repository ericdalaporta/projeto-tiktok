import { useEffect, useRef, useState } from "react";
import { Check, Copy } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { copyText } from "@/lib/clipboard";

/** Botão de copiar honesto: "Copiado" só quando copiou. Sem permissão ou sem suporte, mostra o texto selecionado
 *  para copiar à mão. Copiar não usa a franquia nem chama o servidor. */
export function CopyButton({
  text,
  label,
  testId,
  size = "sm",
  variant = "outline",
}: {
  text: string;
  label: string;
  testId?: string;
  size?: "sm" | "xs" | "default";
  variant?: "outline" | "ghost" | "secondary";
}) {
  const { t } = useTranslation();
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const area = useRef<HTMLTextAreaElement>(null);
  useEffect(() => () => clearTimeout(timer.current), []);
  useEffect(() => {
    if (state === "failed") area.current?.select();
  }, [state]);
  useEffect(() => setState((s) => (s === "failed" ? "idle" : s)), [text]);

  async function copy() {
    const r = await copyText(text);
    clearTimeout(timer.current);
    if (r === "copied") {
      setState("copied");
      timer.current = setTimeout(() => setState("idle"), 1800);
    } else setState("failed");
  }

  return (
    <>
      <Button type="button" size={size} variant={variant} onClick={() => void copy()} data-testid={testId} data-copy-state={state}>
        {state === "copied" ? <Check aria-hidden /> : <Copy aria-hidden />} {state === "copied" ? t("video.copied") : label}
      </Button>
      <span className="sr-only" role="status">
        {state === "copied" ? t("video.copied") : ""}
      </span>
      {state === "failed" && (
        <div className="w-full basis-full space-y-1.5" data-testid="manual-copy">
          <p className="text-xs text-warning" role="alert">
            {t("share.copyFailed")}
          </p>
          <textarea
            ref={area}
            readOnly
            value={text}
            rows={4}
            onFocus={(e) => e.currentTarget.select()}
            aria-label={t("share.copyManual")}
            className="w-full resize-none rounded-lg border border-border bg-surface-2 p-2.5 text-xs leading-relaxed"
          />
        </div>
      )}
    </>
  );
}
