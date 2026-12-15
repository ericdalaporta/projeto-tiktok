import { Check, Monitor, Moon, Sun, UserRound } from "lucide-react";
import { useTranslation } from "react-i18next";
import { PageHeader } from "@/components/layout/States";
import { useAccount } from "@/hooks/queries";
import { useTheme, type ThemeChoice } from "@/hooks/useTheme";
import { LANGUAGES } from "@/i18n";
import { cn } from "@/lib/utils";

export default function AccountPage() {
  const { t, i18n } = useTranslation();
  const { choice, setChoice } = useTheme();
  const { data } = useAccount();
  const themes: [ThemeChoice, typeof Sun, string][] = [
    ["light", Sun, t("shell.themeLight")],
    ["dark", Moon, t("shell.themeDark")],
    ["system", Monitor, t("shell.themeSystem")],
  ];
  return (
    <div className="max-w-2xl">
      <PageHeader title={t("account.title")} subtitle={t("account.subtitle")} />
      <div className="space-y-6">
        <section className="flex items-center gap-4 rounded-2xl border border-border bg-surface p-5">
          <span className="grid size-11 place-items-center rounded-full bg-surface-3">
            <UserRound className="size-5" aria-hidden />
          </span>
          <div>
            <p className="font-semibold">{data?.conta.cliente.nome ?? "—"}</p>
            <p className="text-[13px] text-muted-foreground">{t("account.demoNote")}</p>
          </div>
        </section>
        <section className="space-y-3 rounded-2xl border border-border bg-surface p-5">
          <h2 className="text-[14px] font-semibold">{t("account.appearance")}</h2>
          <div role="radiogroup" aria-label={t("shell.theme")} className="grid grid-cols-3 gap-2">
            {themes.map(([k, Icon, label]) => (
              <button
                key={k}
                role="radio"
                aria-checked={choice === k}
                onClick={() => setChoice(k)}
                data-theme-choice={k}
                className={cn(
                  "flex flex-col items-center gap-2 rounded-xl border p-3 text-[13px] font-medium transition-colors",
                  choice === k ? "border-brand ring-1 ring-brand" : "border-border hover:border-border-strong",
                )}
              >
                <Icon className="size-5" aria-hidden />
                {label}
              </button>
            ))}
          </div>
        </section>
        <section className="space-y-3 rounded-2xl border border-border bg-surface p-5">
          <div>
            <h2 className="text-[14px] font-semibold">{t("account.language")}</h2>
            <p className="text-[13px] text-muted-foreground">{t("account.languageHint")}</p>
          </div>
          <ul className="divide-y divide-border">
            {LANGUAGES.map((l) => (
              <li key={l.code}>
                <button
                  onClick={() => void i18n.changeLanguage(l.code)}
                  aria-pressed={i18n.language === l.code}
                  className="flex w-full items-center justify-between py-2.5 text-left text-[13.5px]"
                >
                  {l.label}
                  {i18n.language === l.code && <Check className="size-4 text-brand-ink" aria-hidden />}
                </button>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
