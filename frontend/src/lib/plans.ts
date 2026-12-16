import { ACTIVE_PLAN_STATES, type PlanState, type PublicationPlan } from "@/types/api";

/** Datas do planejamento no fuso do NAVEGADOR (o servidor guarda em UTC): o dia do calendário é o dia local. */
const pad = (n: number) => String(n).padStart(2, "0");

/** "2026-12-24" (dia local). */
export function dayKey(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** "2026-12" (mês local). */
export function monthKey(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
}

export function parseDay(k: string | null | undefined): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(k ?? "");
  if (!m) return null;
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  return d.getMonth() === Number(m[2]) - 1 ? d : null;
}

export function parseMonth(k: string | null | undefined): Date | null {
  const m = /^(\d{4})-(\d{2})$/.exec(k ?? "");
  if (!m || Number(m[2]) < 1 || Number(m[2]) > 12) return null;
  return new Date(Number(m[1]), Number(m[2]) - 1, 1);
}

/** Dia + hora digitados (no fuso do navegador) → ISO em UTC para o servidor. "" se inválido. */
export function toUtcIso(date: string, time: string): string {
  const d = parseDay(date);
  const t = /^(\d{2}):(\d{2})$/.exec(time);
  if (!d || !t || Number(t[1]) > 23 || Number(t[2]) > 59) return "";
  d.setHours(Number(t[1]), Number(t[2]), 0, 0);
  return d.toISOString();
}

/** ISO (UTC) → dia e hora locais para os campos do editor. */
export function localParts(iso: string): { date: string; time: string } {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return { date: "", time: "" };
  return { date: dayKey(d), time: `${pad(d.getHours())}:${pad(d.getMinutes())}` };
}

export const isActive = (s: PlanState) => ACTIVE_PLAN_STATES.includes(s);

/** Planos ativos agrupados pelo dia local, cada dia em ordem de horário. Cancelados não ocupam o calendário. */
export function groupByDay(plans: PublicationPlan[]): Map<string, PublicationPlan[]> {
  const m = new Map<string, PublicationPlan[]>();
  for (const p of [...plans].sort((a, b) => a.quando.localeCompare(b.quando))) {
    if (p.estado === "cancelado") continue;
    const d = new Date(p.quando);
    if (Number.isNaN(d.getTime())) continue;
    const k = dayKey(d);
    m.set(k, [...(m.get(k) ?? []), p]);
  }
  return m;
}

/** O texto que vai para o TikTok: descrição + hashtags. */
export function planText(legenda: string, hashtags: string[]): string {
  return `${legenda.trim()}\n\n${hashtags.join(" ")}`.trim();
}

/** "garrafa, #Casa  #casa verão" → ["#garrafa", "#Casa", "#verão"] (sem repetidas, sem pontuação). */
export function parseTags(raw: string): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const piece of raw.split(/[\s,]+/)) {
    const w = piece.replace(/^#+/, "").replace(/[^\p{L}\p{N}_]/gu, "");
    if (!w || /^\d+$/.test(w) || w.length > 30) continue;
    const k = w.toLocaleLowerCase();
    if (seen.has(k)) continue;
    seen.add(k);
    out.push(`#${w}`);
  }
  return out;
}

/** Unidades UTF-16 (o TikTok conta assim): emojis contam 2. */
export const utf16Length = (s: string) => s.length;

export const TEXT_MAX = 2200;
export const TAGS_MIN = 3;
export const TAGS_MAX = 6;

/** Sugestão de horário: no dia escolhido às 18h; hoje, a próxima hora cheia (pelo menos 30 min à frente). */
export function suggestedTime(date: string, now = new Date()): string {
  if (date !== dayKey(now)) return "18:00";
  const d = new Date(now.getTime() + 30 * 60_000);
  d.setMinutes(0, 0, 0);
  d.setHours(d.getHours() + 1);
  return d.getDate() === now.getDate() ? `${pad(d.getHours())}:00` : "23:59";
}
