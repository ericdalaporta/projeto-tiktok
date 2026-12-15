import { BRAND } from "@/app/brand";
import { cn } from "@/lib/utils";

/** O símbolo: um quadro vertical 9:16 aberto à direita (um "c" de cena) com o assunto no centro. */
export function Mark({ className, title }: { className?: string; title?: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      className={cn("size-6", className)}
      role={title ? "img" : undefined}
      aria-hidden={title ? undefined : true}
      aria-label={title}
      fill="none"
    >
      <path
        d="M24 11.5V7a5 5 0 0 0-5-5h-6a5 5 0 0 0-5 5v18a5 5 0 0 0 5 5h6a5 5 0 0 0 5-5v-4.5"
        stroke="currentColor"
        strokeWidth="3.4"
        strokeLinecap="round"
      />
      <circle cx="16" cy="16" r="3.4" fill="var(--brand, currentColor)" />
    </svg>
  );
}

/** O nome desenhado à mão (geométrico, traço único): "cenara". */
export function Wordmark({ className }: { className?: string }) {
  if (BRAND.custom) {
    return <span className={cn("text-[15px] font-semibold tracking-tight", className)}>{BRAND.name}</span>;
  }
  return (
    <svg viewBox="0 0 116 28" className={cn("h-4 w-auto", className)} role="img" aria-label={BRAND.name} fill="none">
      <g stroke="currentColor" strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round">
        <path d="M15.66 8.34A8 8 0 1 0 15.66 19.66" />
        <path d="M23 14H39A8 8 0 1 0 36.66 19.66" />
        <path d="M45 22V11a5 5 0 0 1 10 0v11" />
        <circle cx="69" cy="14" r="8" />
        <path d="M77 6v16" />
        <path d="M84 22V11a5 5 0 0 1 5-5h2" />
        <circle cx="103" cy="14" r="8" />
        <path d="M111 6v16" />
      </g>
    </svg>
  );
}

export function Lockup({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2 text-foreground", className)}>
      <Mark className="size-[22px]" />
      <Wordmark />
    </span>
  );
}
