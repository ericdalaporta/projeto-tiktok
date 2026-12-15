import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./locales/en";
import es from "./locales/es";
import ptBR, { type Dictionary } from "./locales/pt-BR";

export const LANGUAGES = [
  { code: "pt-BR", label: "Português (Brasil)", short: "PT" },
  { code: "en", label: "English", short: "EN" },
  { code: "es", label: "Español", short: "ES" },
] as const;
export type AppLanguage = (typeof LANGUAGES)[number]["code"];
export const STORAGE_LANGUAGE = "cenara.idioma";

function initial(): AppLanguage {
  try {
    const saved = localStorage.getItem(STORAGE_LANGUAGE);
    if (saved && LANGUAGES.some((l) => l.code === saved)) return saved as AppLanguage;
  } catch {
    /* sem armazenamento: segue o navegador */
  }
  const nav = (globalThis.navigator?.language ?? "pt-BR").toLowerCase();
  if (nav.startsWith("en")) return "en";
  if (nav.startsWith("es")) return "es";
  return "pt-BR";
}

void i18n.use(initReactI18next).init({
  resources: { "pt-BR": { translation: ptBR }, en: { translation: en }, es: { translation: es } },
  lng: initial(),
  fallbackLng: "pt-BR",
  interpolation: { escapeValue: false },
  returnNull: false,
});

i18n.on("languageChanged", (lng) => {
  document.documentElement.lang = lng;
  try {
    localStorage.setItem(STORAGE_LANGUAGE, lng);
  } catch {
    /* ignora */
  }
});
document.documentElement.lang = i18n.language;

declare module "i18next" {
  interface CustomTypeOptions {
    resources: { translation: Dictionary };
    returnNull: false;
  }
}

export default i18n;
