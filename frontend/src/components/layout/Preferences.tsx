import { Check, Languages, Monitor, Moon, Sun } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { LANGUAGES } from "@/i18n";
import { useTheme, type ThemeChoice } from "@/hooks/useTheme";
import { cn } from "@/lib/utils";

const THEMES: { id: ThemeChoice; icon: typeof Sun; key: "shell.themeLight" | "shell.themeDark" | "shell.themeSystem" }[] = [
  { id: "light", icon: Sun, key: "shell.themeLight" },
  { id: "dark", icon: Moon, key: "shell.themeDark" },
  { id: "system", icon: Monitor, key: "shell.themeSystem" },
];

export function ThemeMenu() {
  const { t } = useTranslation();
  const { choice, resolved, setChoice } = useTheme();
  const Icon = resolved === "dark" ? Moon : Sun;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon-sm" aria-label={t("shell.theme")} data-testid="theme-menu">
          <Icon />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-40">
        <DropdownMenuLabel className="text-xs text-muted-foreground">{t("shell.theme")}</DropdownMenuLabel>
        {THEMES.map(({ id, icon: I, key }) => (
          <DropdownMenuItem key={id} onSelect={() => setChoice(id)} data-testid={`theme-${id}`}>
            <I /> {t(key)}
            <Check className={cn("ml-auto", choice === id ? "opacity-100" : "opacity-0")} aria-hidden />
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function LanguageMenu() {
  const { t, i18n } = useTranslation();
  const current = LANGUAGES.find((l) => l.code === i18n.language) ?? LANGUAGES[0];
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="sm" className="gap-1.5 px-2" aria-label={t("shell.language")} data-testid="language-menu">
          <Languages aria-hidden />
          <span className="text-xs font-semibold tracking-wide">{current.short}</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-48">
        <DropdownMenuLabel className="text-xs text-muted-foreground">{t("shell.language")}</DropdownMenuLabel>
        {LANGUAGES.map((l) => (
          <DropdownMenuItem key={l.code} onSelect={() => void i18n.changeLanguage(l.code)} data-testid={`lang-${l.code}`}>
            {l.label}
            <Check className={cn("ml-auto", i18n.language === l.code ? "opacity-100" : "opacity-0")} aria-hidden />
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
