import i18n from "@/i18n";

/** Fuso do navegador (o cliente agenda e vê horários no fuso dele). */
export function timeZone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
}

export function formatDate(value: number | string | null | undefined, withTime = false): string {
  if (value === null || value === undefined || value === "") return "";
  const d = typeof value === "number" ? new Date(value * (value < 1e12 ? 1000 : 1)) : new Date(value);
  if (Number.isNaN(d.getTime())) return "";
  return new Intl.DateTimeFormat(i18n.language, {
    day: "2-digit",
    month: "short",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : { year: "numeric" }),
  }).format(d);
}

export function formatSeconds(s: number | null | undefined): string {
  if (!s && s !== 0) return "";
  return new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 0 }).format(Math.round(s)) + " s";
}

/** "2026-12-15T14:30" (campo datetime-local, no fuso do navegador) → ISO em UTC para o servidor. */
export function localInputToUtc(value: string): string {
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? "" : d.toISOString();
}

export function localInputValue(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}

/** Preço do plano: o servidor manda "59.90" (reais); mostra "R$ 59,90" no idioma do app. Texto já formatado passa igual. */
export function formatPrice(v: string): string {
  if (!/^\d+(\.\d{1,2})?$/.test(v.trim())) return v;
  return new Intl.NumberFormat(i18n.language, { style: "currency", currency: "BRL" }).format(Number(v));
}
