import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, Info, Loader2, Lock, ShoppingBag } from "lucide-react";
import { useTranslation } from "react-i18next";
import { errorMessage } from "@/components/layout/States";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { keys, useAdPublications, useConnectDemo, useCreator, useTikTok } from "@/hooks/queries";
import { api, newKey } from "@/services/api";
import type { Ad, Publication } from "@/types/api";
import { formatDate, localInputToUtc, localInputValue, timeZone } from "@/lib/format";
import { cn } from "@/lib/utils";

export function PublicationRow({ p, onCancel, busy }: { p: Publication; onCancel?: () => void; busy?: boolean }) {
  const { t } = useTranslation();
  const tone =
    p.estado === "publicada"
      ? "bg-success-soft text-success"
      : p.estado === "falhou" || p.estado === "reautorizar" || p.estado === "consentimento"
        ? "bg-danger-soft text-danger"
        : p.estado === "cancelada"
          ? "bg-surface-2 text-muted-foreground"
          : "bg-info-soft text-info";
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3 text-[13px]" data-testid="publication" data-state={p.estado}>
      <span className={cn("rounded-full px-2 py-0.5 text-2xs font-semibold", tone)}>{t(`publishing.states.${p.estado}`)}</span>
      <span className="tabular text-muted-foreground">{formatDate(p.publicado_em || p.agendado, true)}</span>
      <span className="text-muted-foreground">· {p.privacidade_nome}</span>
      {p.erro && p.estado !== "cancelada" && <span className="w-full text-xs text-danger">{p.erro}</span>}
      {p.cancelavel && onCancel && (
        <Button variant="ghost" size="xs" className="ml-auto" onClick={onCancel} disabled={busy}>
          {t("publishing.cancel")}
        </Button>
      )}
    </li>
  );
}

/** Publicar ou agendar (SIMULAÇÃO). Segue as diretrizes de UX do TikTok: apelido visível, privacidade sem valor
 *  padrão, interações desmarcadas, divulgação comercial desligada, declaração e consentimento explícito. */
export function PublishPanel({ ad }: { ad: Ad }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const tiktok = useTikTok();
  const connect = useConnectDemo();
  const pubs = useAdPublications(ad.id);
  const accounts = tiktok.data?.contas ?? [];
  const [conta, setConta] = useState("");
  useEffect(() => {
    if (!conta && accounts[0]) setConta(accounts[0].id);
  }, [accounts, conta]);
  const creator = useCreator(conta);

  const [privacidade, setPrivacidade] = useState("");
  const [comentarios, setComentarios] = useState(false);
  const [dueto, setDueto] = useState(false);
  const [stitch, setStitch] = useState(false);
  const [comercial, setComercial] = useState(false);
  const [suaMarca, setSuaMarca] = useState(false);
  const [deMarca, setDeMarca] = useState(false);
  const [agendar, setAgendar] = useState(false);
  const [quando, setQuando] = useState(() => localInputValue(new Date(Date.now() + 60 * 60 * 1000)));
  const [consent, setConsent] = useState(false);
  const key = useRef(newKey("pub"));

  useEffect(() => {
    if (deMarca && privacidade === "SELF_ONLY") setPrivacidade("");
  }, [deMarca, privacidade]);

  const info = creator.data;
  const commercialOk = !comercial || suaMarca || deMarca;
  const ready = !!conta && !!privacidade && consent && commercialOk && (!agendar || !!localInputToUtc(quando)) && info?.pode_publicar !== false;

  const publish = useMutation({
    mutationFn: () =>
      api.publish(ad.id, {
        chave: key.current,
        conta,
        privacidade,
        legenda: ad.legenda,
        hashtags: ad.hashtags,
        comentarios,
        dueto,
        stitch,
        comercial: { ativo: comercial, sua_marca: comercial && suaMarca, conteudo_de_marca: comercial && deMarca },
        quando: agendar ? localInputToUtc(quando) : "agora",
        consentimento: true,
      }),
    onSuccess: () => {
      key.current = newKey("pub");
      setConsent(false);
      void qc.invalidateQueries({ queryKey: keys.adPublications(ad.id) });
      void qc.invalidateQueries({ queryKey: keys.publications });
    },
  });
  const cancel = useMutation({
    mutationFn: (id: string) => api.cancelPublication(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: keys.adPublications(ad.id) });
      void qc.invalidateQueries({ queryKey: keys.publications });
    },
  });

  const privacies = useMemo(() => info?.privacidades ?? [], [info]);
  const tz = timeZone();

  return (
    <section className="space-y-4 rounded-2xl border border-border bg-surface p-5" aria-labelledby="pub-title" data-testid="publish-panel">
      <div className="flex items-start justify-between gap-3">
        <h2 id="pub-title" className="text-[15px] font-semibold">
          {t("publishing.form.title")}
        </h2>
        <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-warning-soft px-2 py-0.5 text-2xs font-semibold text-warning">
          <FlaskConical className="size-3" aria-hidden /> {t("publishing.kinds.simulated")}
        </span>
      </div>
      <p className="text-[13px] text-muted-foreground">{t("publishing.simBanner")}</p>

      {tiktok.isPending ? (
        <div className="h-24 animate-pulse rounded-xl bg-surface-2" />
      ) : accounts.length === 0 ? (
        <div className="space-y-3 rounded-xl bg-surface-2 p-4">
          <p className="text-[13px] text-muted-foreground">{t("publishing.form.needsAccount")}</p>
          <Button variant="outline" size="sm" onClick={() => connect.mutate(t("publishing.demoName"))} disabled={connect.isPending} data-testid="connect-demo">
            {t("publishing.connectDemo")}
          </Button>
        </div>
      ) : (
        <form
          className="space-y-5"
          onSubmit={(e) => {
            e.preventDefault();
            if (ready && !publish.isPending) publish.mutate();
          }}
        >
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="min-w-0 space-y-1.5">
              <Label htmlFor="pub-conta">{t("publishing.form.account")}</Label>
              <Select value={conta} onValueChange={setConta}>
                <SelectTrigger id="pub-conta" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {accounts.map((a) => (
                    <SelectItem key={a.id} value={a.id}>
                      {a.apelido} · {t("publishing.demoAccount")}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              {info && <p className="text-xs text-muted-foreground">@{info.creator_username}</p>}
            </div>
            <div className="min-w-0 space-y-1.5">
              <Label htmlFor="pub-privacidade">{t("publishing.form.privacy")}</Label>
              <Select value={privacidade} onValueChange={setPrivacidade}>
                <SelectTrigger id="pub-privacidade" className="w-full" data-testid="privacy">
                  <SelectValue placeholder={t("publishing.form.privacyPh")} />
                </SelectTrigger>
                <SelectContent>
                  {privacies.map((p) => (
                    <SelectItem key={p.id} value={p.id} disabled={deMarca && p.id === "SELF_ONLY"}>
                      {p.nome}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          <fieldset className="space-y-2">
            <legend className="mb-1 text-[13px] font-medium">{t("publishing.form.interactions")}</legend>
            {(
              [
                ["comments", comentarios, setComentarios, info?.comment_disabled],
                ["duet", dueto, setDueto, info?.duet_disabled],
                ["stitch", stitch, setStitch, info?.stitch_disabled],
              ] as const
            ).map(([k, v, setV, off]) => (
              <label key={k} className="flex items-center justify-between gap-3 text-[13px]">
                <span className={cn(off && "text-muted-foreground")}>
                  {t(`publishing.form.${k}`)}
                  {off && <span className="block text-2xs">{t("publishing.form.disabledByAccount")}</span>}
                </span>
                <Switch checked={v && !off} onCheckedChange={setV} disabled={!!off} />
              </label>
            ))}
          </fieldset>

          <div className="space-y-3 rounded-xl border border-border p-3">
            <label className="flex items-center justify-between gap-3 text-[13px] font-medium">
              {t("publishing.form.commercial")}
              <Switch checked={comercial} onCheckedChange={setComercial} data-testid="commercial" />
            </label>
            {comercial && (
              <div className="space-y-2 pl-1">
                {(
                  [
                    ["yourBrand", suaMarca, setSuaMarca],
                    ["branded", deMarca, setDeMarca],
                  ] as const
                ).map(([k, v, setV]) => (
                  <label key={k} className="flex items-start gap-2.5 text-[13px]">
                    <input type="checkbox" className="mt-0.5 size-4 accent-[var(--brand)]" checked={v} onChange={(e) => setV(e.target.checked)} />
                    <span>
                      {t(`publishing.form.${k}`)}
                      <span className="block text-2xs text-muted-foreground">{t(`publishing.form.${k}Hint`)}</span>
                    </span>
                  </label>
                ))}
                {!commercialOk && <p className="text-xs text-danger">{t("publishing.form.commercialRequired")}</p>}
              </div>
            )}
          </div>

          <div className="flex items-start gap-2.5 rounded-xl bg-surface-2 p-3 text-[13px] text-muted-foreground">
            <ShoppingBag className="mt-0.5 size-4 shrink-0" aria-hidden />
            <span>
              <span className="font-medium text-foreground">{t("publishing.form.product")}</span> — {t("publishing.form.productUnavailable")}
            </span>
            <Lock className="ml-auto size-3.5 shrink-0" aria-hidden />
          </div>

          <fieldset className="space-y-2">
            <legend className="mb-1 text-[13px] font-medium">{t("publishing.form.when")}</legend>
            <div className="inline-flex rounded-lg bg-surface-2 p-0.5">
              {[false, true].map((s) => (
                <button
                  key={String(s)}
                  type="button"
                  onClick={() => setAgendar(s)}
                  aria-pressed={agendar === s}
                  className={cn("h-7 rounded-md px-3 text-xs font-medium text-muted-foreground", agendar === s && "bg-surface text-foreground shadow-xs")}
                >
                  {s ? t("publishing.form.schedule") : t("publishing.form.now")}
                </button>
              ))}
            </div>
            {agendar && (
              <div className="space-y-1">
                <input
                  type="datetime-local"
                  value={quando}
                  min={localInputValue(new Date())}
                  max={localInputValue(new Date(Date.now() + 30 * 86400_000))}
                  onChange={(e) => setQuando(e.target.value)}
                  className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-[13px] sm:w-64"
                  aria-label={t("publishing.form.schedule")}
                />
                <p className="text-2xs text-muted-foreground">{t("publishing.form.scheduleHint", { tz })}</p>
              </div>
            )}
          </fieldset>

          <p className="flex items-start gap-2 text-xs text-muted-foreground">
            <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden /> {t("publishing.form.aiLabel")}
          </p>
          <label className="flex items-start gap-2.5 text-[13px]">
            <input type="checkbox" className="mt-0.5 size-4 accent-[var(--brand)]" checked={consent} onChange={(e) => setConsent(e.target.checked)} data-testid="consent" />
            <span>
              {t("publishing.form.consent")}
              <span className="mt-1 block text-2xs text-muted-foreground">
                {comercial && deMarca ? t("publishing.form.declarationBrand") : t("publishing.form.declaration")}{" "}
                {t("publishing.form.processingNote")}
              </span>
            </span>
          </label>
          {info && !info.pode_publicar && <p className="text-xs text-danger">{t("publishing.form.limitReached")}</p>}
          {publish.isError && (
            <p role="alert" className="text-[13px] text-danger">
              {errorMessage(publish.error, t)}
            </p>
          )}
          <Button type="submit" className="w-full" disabled={!ready || publish.isPending} data-testid="publish-submit">
            {publish.isPending && <Loader2 className="animate-spin" aria-hidden />}
            {publish.isPending ? t("publishing.form.sending") : agendar ? t("publishing.form.submitSchedule") : t("publishing.form.submit")}
          </Button>
        </form>
      )}

      {(pubs.data?.publicacoes.length ?? 0) > 0 && (
        <ul className="-mx-5 divide-y divide-border border-t border-border">
          {pubs.data!.publicacoes.map((p) => (
            <PublicationRow key={p.id} p={p} onCancel={() => cancel.mutate(p.id)} busy={cancel.isPending} />
          ))}
        </ul>
      )}
    </section>
  );
}
