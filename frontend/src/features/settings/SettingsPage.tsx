import { useEffect, useRef, useState, type ReactNode } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Loader2, Monitor, Moon, Sun } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router";
import { toast } from "sonner";
import { errorMessage, ErrorState, PageHeader, PageSkeleton } from "@/components/layout/States";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { keys, useAccount, usePreferences, useVoices } from "@/hooks/queries";
import { useTheme, type ThemeChoice } from "@/hooks/useTheme";
import { LANGUAGES } from "@/i18n";
import { api, newKey } from "@/services/api";
import { CAPTION_STYLES, type CaptionStyle, type Preferences, type VideoLanguage } from "@/types/api";
import { formatDate, formatPrice } from "@/lib/format";
import { cn } from "@/lib/utils";

function Block({ id, title, hint, children }: { id?: string; title: string; hint?: string; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-8 rounded-2xl border border-border bg-surface p-5 shadow-xs sm:p-6">
      <div className="mb-4 space-y-0.5">
        <h2 className="text-[15px] font-semibold">{title}</h2>
        {hint && <p className="text-[13px] text-muted-foreground">{hint}</p>}
      </div>
      {children}
    </section>
  );
}

function Row({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="space-y-0.5">
        <p className="text-[13.5px] font-medium">{label}</p>
        {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
      </div>
      <div className="sm:w-60">{children}</div>
    </div>
  );
}

function PlanSection() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const account = useAccount();
  const key = useRef(newKey("plano"));
  const sub = useMutation({
    mutationFn: (plano: string) => api.subscribe(plano, key.current),
    onSuccess: () => {
      key.current = newKey("plano");
      void qc.invalidateQueries({ queryKey: keys.account });
      toast.success(t("plans.subscribed"));
    },
  });
  if (!account.data) return null;
  const { conta, planos } = account.data;
  const current = conta.plano?.id;
  return (
    <Block id="plano" title={t("plans.title")} hint={t("plans.subtitle")}>
      {conta.plano && (
        <div className="mb-5 grid gap-3 rounded-xl bg-surface-2 p-4 sm:grid-cols-3" data-testid="current-plan">
          <div>
            <p className="text-2xs text-muted-foreground">{t("plans.current")}</p>
            <p className="text-[15px] font-semibold">{conta.plano.nome}</p>
          </div>
          <div>
            <p className="text-2xs text-muted-foreground">{t("plans.thisMonth")}</p>
            <p className="tabular text-[15px] font-semibold">{t("common.videosLeft", { count: conta.videos_restantes })}</p>
          </div>
          <div>
            <p className="text-2xs text-muted-foreground">{t("plans.renewal")}</p>
            <p className="text-[15px] font-semibold">{conta.periodo_fim ? formatDate(conta.periodo_fim) : "—"}</p>
          </div>
        </div>
      )}
      <div className="grid gap-3 md:grid-cols-3">
        {planos.map((p) => {
          const active = p.id === current;
          const pending = p.disponivel === false;
          return (
            <article
              key={p.id}
              data-plan={p.id}
              className={cn("flex flex-col rounded-xl border p-4", active ? "border-foreground ring-1 ring-foreground" : "border-border")}
            >
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-[14px] font-semibold">{p.nome}</h3>
                {active ? (
                  <span className="rounded-full bg-foreground px-2 py-0.5 text-2xs font-semibold text-background">{t("plans.active")}</span>
                ) : pending ? (
                  <span className="rounded-full bg-surface-2 px-2 py-0.5 text-2xs font-medium text-muted-foreground">{t("plans.pending")}</span>
                ) : null}
              </div>
              <p className="mt-2">
                <span className="tabular text-[24px] font-semibold tracking-tight">{formatPrice(p.preco)}</span>
                <span className="text-[13px] text-muted-foreground">{t("plans.perMonth")}</span>
              </p>
              <ul className="mt-3 space-y-1.5 text-[13px]">
                {[t("plans.videosMonth", { count: p.videos_mes }), t("plans.duration", { s: p.duracao_s }), p.qualidade, ...p.inclui].map((x) => (
                  <li key={x} className="flex gap-2">
                    <Check className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" aria-hidden />
                    {x}
                  </li>
                ))}
              </ul>
              <Button
                className="mt-4"
                size="sm"
                variant={active || pending ? "outline" : "default"}
                disabled={sub.isPending || pending || active}
                onClick={() => sub.mutate(p.id)}
                data-testid={`subscribe-${p.id}`}
              >
                {sub.isPending && sub.variables === p.id && <Loader2 className="animate-spin" aria-hidden />}
                {active ? t("plans.active") : pending ? t("plans.pendingAction") : t("plans.choose")}
              </Button>
            </article>
          );
        })}
      </div>
      {sub.isError && <p className="mt-3 text-[13px] text-danger">{errorMessage(sub.error, t)}</p>}
      <p className="mt-4 text-xs text-muted-foreground">{t("plans.simNote")}</p>
    </Block>
  );
}

function CreativePreferences() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const prefs = usePreferences();
  const voices = useVoices();
  const account = useAccount();
  const [p, setP] = useState<Preferences>({});
  useEffect(() => {
    if (prefs.data) setP(prefs.data.preferencias);
  }, [prefs.data]);
  const save = useMutation({
    mutationFn: () => api.savePreferences(p),
    onSuccess: (r) => {
      qc.setQueryData(keys.preferences, r);
      toast.success(t("settings.prefsSaved"));
    },
  });
  if (prefs.isError) return <ErrorState error={prefs.error} onRetry={() => void prefs.refetch()} />;
  const langs = account.data?.idiomas ?? ({} as Record<VideoLanguage, string>);
  const NONE = "__nenhuma";
  return (
    <Block title={t("settings.creative")} hint={t("settings.creativeHint")}>
      <div className="divide-y divide-border">
        <Row label={t("create.voice.videoLanguage")}>
          <Select value={p.idioma ?? "pt-BR"} onValueChange={(v) => setP((x) => ({ ...x, idioma: v as VideoLanguage }))}>
            <SelectTrigger className="w-full" aria-label={t("create.voice.videoLanguage")}>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {(Object.keys(langs) as VideoLanguage[]).map((l) => (
                <SelectItem key={l} value={l}>
                  {langs[l]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </Row>
        <Row label={t("settings.defaultVoice")}>
          <Select value={p.voz || NONE} onValueChange={(v) => setP((x) => ({ ...x, voz: v === NONE ? "" : v }))}>
            <SelectTrigger className="w-full" aria-label={t("settings.defaultVoice")}>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={NONE}>{t("settings.noDefault")}</SelectItem>
              {(voices.data?.vozes ?? []).map((v) => (
                <SelectItem key={v.id} value={v.id}>
                  {v.nome} · {v.descricao}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </Row>
        <Row label={t("create.voice.captionStyle")}>
          <Select value={p.estilo_legenda ?? "padrao"} onValueChange={(v) => setP((x) => ({ ...x, estilo_legenda: v as CaptionStyle }))}>
            <SelectTrigger className="w-full" aria-label={t("create.voice.captionStyle")}>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {CAPTION_STYLES.map((s) => (
                <SelectItem key={s} value={s}>
                  {t(`create.captionStyles.${s}`)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </Row>
        <Row label={t("create.voice.narration")} hint={t("settings.narrationHint")}>
          <div className="flex sm:justify-end">
            <Switch checked={p.narracao ?? true} onCheckedChange={(v) => setP((x) => ({ ...x, narracao: v }))} aria-label={t("create.voice.narration")} />
          </div>
        </Row>
        <Row label={t("create.voice.captions")}>
          <div className="flex sm:justify-end">
            <Switch checked={p.legendas ?? true} onCheckedChange={(v) => setP((x) => ({ ...x, legendas: v }))} aria-label={t("create.voice.captions")} />
          </div>
        </Row>
      </div>
      <div className="mt-4 flex items-center justify-end gap-3">
        {save.isError && <span className="text-xs text-danger">{errorMessage(save.error, t)}</span>}
        <Button size="sm" onClick={() => save.mutate()} disabled={save.isPending || prefs.isPending} data-testid="save-preferences">
          {save.isPending && <Loader2 className="animate-spin" aria-hidden />}
          {t("common.save")}
        </Button>
      </div>
    </Block>
  );
}

export default function SettingsPage() {
  const { t, i18n } = useTranslation();
  const { choice, setChoice } = useTheme();
  const account = useAccount();
  const { hash } = useLocation();
  useEffect(() => {
    if (hash && account.data) document.getElementById(hash.slice(1))?.scrollIntoView({ block: "start" });
  }, [hash, account.data]);
  if (account.isPending) return <PageSkeleton />;
  if (account.isError) return <ErrorState error={account.error} onRetry={() => void account.refetch()} />;
  const themes: [ThemeChoice, typeof Sun, string][] = [
    ["light", Sun, t("shell.themeLight")],
    ["dark", Moon, t("shell.themeDark")],
    ["system", Monitor, t("shell.themeSystem")],
  ];
  return (
    <div className="max-w-4xl">
      <PageHeader title={t("settings.title")} subtitle={t("settings.subtitle")} />
      <div className="space-y-5">
        <PlanSection />
        <CreativePreferences />
        <Block title={t("account.appearance")}>
          <div role="radiogroup" aria-label={t("shell.theme")} className="grid grid-cols-3 gap-2 sm:max-w-md">
            {themes.map(([k, Icon, label]) => (
              <button
                key={k}
                role="radio"
                aria-checked={choice === k}
                onClick={() => setChoice(k)}
                data-theme-choice={k}
                className={cn(
                  "flex flex-col items-center gap-2 rounded-xl border p-3 text-[13px] font-medium transition-colors",
                  choice === k ? "border-foreground ring-1 ring-foreground" : "border-border hover:border-border-strong",
                )}
              >
                <Icon className="size-5" aria-hidden />
                {label}
              </button>
            ))}
          </div>
        </Block>
        <Block title={t("account.language")} hint={t("account.languageHint")}>
          <div role="radiogroup" aria-label={t("account.language")} className="inline-flex flex-wrap gap-1 rounded-xl bg-surface-2 p-1">
            {LANGUAGES.map((l) => (
              <button
                key={l.code}
                role="radio"
                aria-checked={i18n.language === l.code}
                onClick={() => void i18n.changeLanguage(l.code)}
                className={cn("h-8 rounded-lg px-3 text-[13px] font-medium text-muted-foreground", i18n.language === l.code && "bg-surface text-foreground shadow-xs")}
              >
                {l.label}
              </button>
            ))}
          </div>
        </Block>
        <Block title={t("account.title")}>
          <p className="font-medium">{account.data.conta.cliente.nome}</p>
          <p className="text-[13px] text-muted-foreground">{t("account.demoNote")}</p>
        </Block>
      </div>
    </div>
  );
}
