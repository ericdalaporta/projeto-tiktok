import { useId } from "react";
import { ShieldCheck } from "lucide-react";
import { useTranslation } from "react-i18next";
import { UploadZone } from "@/components/creation/UploadZone";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { FASHION_STYLES, FASHION_TEXT_MAX, type FashionStyle, type FashionWearer } from "@/types/api";
import { cn } from "@/lib/utils";

const WEARERS: FashionWearer[] = ["mulher", "homem"];

export interface FashionValue {
  estilo_moda: FashionStyle;
  pessoa_moda: FashionWearer | "";
  texto_tela: string;
  pessoa: string;
  autorizacao_pessoa: boolean;
}

/** Opções do modo Moda: estilo de apresentação, quem veste, texto na tela e a foto opcional de uma pessoa adulta,
 *  que só vale com a autorização marcada (o servidor recusa sem ela). Sem voz: o vídeo da Moda é mudo. */
export function FashionOptions({ value, onChange }: { value: FashionValue; onChange: (patch: Partial<FashionValue>) => void }) {
  const { t } = useTranslation();
  const id = useId();
  const needsAuth = !!value.pessoa && !value.autorizacao_pessoa;
  return (
    <div className="space-y-5" data-testid="fashion-options">
      {!value.pessoa && (
        <div className="space-y-2">
          <p className="text-[13px] font-medium" id={`${id}-wearer`}>
            {t("create.fashion.wearer")} <span className="text-destructive" aria-hidden>*</span>
          </p>
          <p className="text-xs text-muted-foreground">{t("create.fashion.wearerHint")}</p>
          <div
            role="radiogroup"
            aria-labelledby={`${id}-wearer`}
            aria-required
            aria-invalid={!value.pessoa_moda}
            data-testid="fashion-wearer"
            className={cn("inline-flex gap-1 rounded-xl bg-surface-2 p-1", !value.pessoa_moda && "ring-1 ring-warning/60")}
          >
            {WEARERS.map((w) => (
              <button
                key={w}
                type="button"
                role="radio"
                aria-checked={value.pessoa_moda === w}
                data-wearer={w}
                onClick={() => onChange({ pessoa_moda: w })}
                className={cn(
                  "h-10 min-w-24 rounded-lg px-4 text-[13px] font-medium text-muted-foreground transition-colors",
                  value.pessoa_moda === w && "bg-surface text-foreground shadow-xs",
                )}
              >
                {t(`create.fashion.wearers.${w}`)}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="space-y-2">
        <p className="text-[13px] font-medium" id={`${id}-style`}>
          {t("create.fashion.style")}
        </p>
        <div role="radiogroup" aria-labelledby={`${id}-style`} className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {FASHION_STYLES.map((s) => {
            const on = value.estilo_moda === s;
            return (
              <button
                key={s}
                type="button"
                role="radio"
                aria-checked={on}
                data-style={s}
                onClick={() => onChange({ estilo_moda: s })}
                className={cn(
                  "rounded-xl border px-3 py-2.5 text-left transition-colors",
                  on ? "border-foreground/70 bg-surface-2" : "border-border hover:border-border-strong",
                )}
              >
                <span className="block text-[13.5px] font-medium">{t(`create.fashion.styles.${s}.name`)}</span>
                <span className="block text-xs text-muted-foreground">{t(`create.fashion.styles.${s}.hint`)}</span>
              </button>
            );
          })}
        </div>
      </div>

      <div className="space-y-1.5">
        <div className="flex items-baseline justify-between gap-2">
          <Label htmlFor={`${id}-text`}>{t("create.fashion.text")}</Label>
          <span className="text-2xs tabular text-subtle-foreground">
            {t("create.fashion.textCount", { n: value.texto_tela.length, max: FASHION_TEXT_MAX })}
          </span>
        </div>
        <Input
          id={`${id}-text`}
          value={value.texto_tela}
          maxLength={FASHION_TEXT_MAX}
          placeholder={t("create.fashion.textPh")}
          onChange={(e) => onChange({ texto_tela: e.target.value })}
          data-testid="fashion-text"
        />
        <p className="text-xs text-muted-foreground">{t("create.fashion.textHint")}</p>
      </div>

      <div className="space-y-3 border-t border-border pt-4">
        <UploadZone
          label={t("create.fashion.person")}
          hint={t("create.fashion.personHint")}
          value={value.pessoa}
          onChange={(u) => onChange({ pessoa: u, autorizacao_pessoa: false })}
          size="sm"
          badge={t("common.optional")}
          testId="upload-person"
        />
        {value.pessoa && (
          <label
            className={cn(
              "flex cursor-pointer items-start gap-3 rounded-xl border p-3 text-[13px]",
              needsAuth ? "border-warning/50 bg-warning-soft" : "border-border bg-surface-2",
            )}
          >
            <input
              type="checkbox"
              className="mt-0.5 size-4 shrink-0 accent-foreground"
              checked={value.autorizacao_pessoa}
              onChange={(e) => onChange({ autorizacao_pessoa: e.target.checked })}
              data-testid="person-authorization"
            />
            <span className="space-y-1">
              <span className="flex items-center gap-1.5 font-medium">
                <ShieldCheck className="size-4" aria-hidden /> {t("create.fashion.authorization")}
              </span>
              {needsAuth && <span className="block text-warning">{t("create.fashion.authorizationRequired")}</span>}
            </span>
          </label>
        )}
      </div>

      <p className="rounded-xl bg-surface-2 p-3 text-xs text-muted-foreground" data-testid="fashion-note">
        {t("create.fashion.silentNote")}
      </p>
    </div>
  );
}
