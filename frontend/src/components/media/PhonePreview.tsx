import { useState } from "react";
import { Pause, Play, RotateCcw } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { ModeKey } from "@/types/api";
import { exampleMedia, prefersReducedMotion } from "@/lib/media";
import { cn } from "@/lib/utils";

/** O exemplo do modo escolhido, dentro da moldura do celular (Missão 8).
 *
 *  Defeito corrigido: a prévia principal e os cartões dividiam a regra "uma mídia por vez" (`playExclusive`). Passar o
 *  mouse num cartão pausava a prévia principal e nada a retomava — ficava congelada num quadro. Agora a prévia é
 *  independente: os vídeos são mudos, então tocar junto com um cartão não incomoda ninguém, e nada de fora a pausa.
 *  A fonte muda com o modo (`key` remonta o elemento, sem estado velho); erro de carregamento mostra o pôster e um botão
 *  para tentar de novo; quem pede menos movimento vê o pôster e toca quando quiser. */
export function PhonePreview({ mode, className, overlay }: { mode: ModeKey; className?: string; overlay?: React.ReactNode }) {
  const { t } = useTranslation();
  const media = exampleMedia(mode);
  const reduced = prefersReducedMotion();
  const [paused, setPaused] = useState(true);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [el, setEl] = useState<HTMLVideoElement | null>(null);

  const toggle = () => {
    if (!el) return;
    if (el.paused) void el.play().catch(() => setPaused(true));
    else el.pause();
  };

  return (
    <div className={cn("absolute inset-0", className)} data-testid="phone-preview" data-preview-mode={mode}>
      {failed ? (
        <>
          <img src={media.poster} alt="" className="absolute inset-0 h-full w-full object-cover" />
          <div className="absolute inset-x-3 bottom-14 flex flex-col items-center gap-2 rounded-xl bg-black/65 p-3 text-center text-xs text-white backdrop-blur-sm">
            {t("create.preview.failed")}
            <button
              type="button"
              onClick={() => {
                setFailed(false);
                setAttempt((n) => n + 1);
              }}
              className="inline-flex items-center gap-1.5 rounded-md bg-white/15 px-2.5 py-1 font-medium hover:bg-white/25"
            >
              <RotateCcw className="size-3.5" aria-hidden /> {t("common.retry")}
            </button>
          </div>
        </>
      ) : (
        <video
          key={`${mode}-${attempt}`}
          ref={setEl}
          src={media.video}
          poster={media.poster}
          muted
          loop
          playsInline
          autoPlay={!reduced}
          preload="auto"
          onPlay={() => setPaused(false)}
          onPause={() => setPaused(true)}
          onError={() => setFailed(true)}
          aria-label={t("create.preview.videoLabel", { mode: t(`modes.${mode}.name`) })}
          className="absolute inset-0 h-full w-full object-cover"
        />
      )}
      {overlay}
      <span className="pointer-events-none absolute top-2.5 left-2.5 rounded-md bg-black/50 px-1.5 py-0.5 text-[10px] font-medium text-white/90 backdrop-blur-sm">
        {t("modes.example")}
      </span>
      {!failed && (
        <button
          type="button"
          onClick={toggle}
          aria-label={paused ? t("create.preview.play") : t("create.preview.pause")}
          data-testid="preview-toggle"
          className="absolute right-2.5 bottom-2.5 grid size-8 place-items-center rounded-full bg-black/50 max-sm:size-10 text-white backdrop-blur-sm transition-colors hover:bg-black/70 focus-visible:ring-2 focus-visible:ring-white/70 focus-visible:outline-none"
        >
          {paused ? <Play className="ml-px size-3.5" aria-hidden /> : <Pause className="size-3.5" aria-hidden />}
        </button>
      )}
    </div>
  );
}
