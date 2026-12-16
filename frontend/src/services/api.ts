import type {
  AccountResponse,
  AccountSummary,
  Ad,
  AdListItem,
  CreateOptions,
  CreateSummary,
  CreatorInfo,
  DraftUpload,
  PlanInput,
  PlanState,
  PublicationPlan,
  DuplicateDraft,
  Preferences,
  ProfileResponse,
  Publication,
  PublishRequest,
  RadarDetail,
  RadarResponse,
  ImportResult,
  TikTokAccount,
  TikTokState,
  SavedDraft,
  SavedProduct,
  Upload,
  Voice,
} from "@/types/api";

/** Erro com a frase simples que o servidor escolheu para o cliente ({"error": {"message": ...}}). */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const BASE = "/api/c";

async function request<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path, {
      method,
      credentials: "same-origin",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError("", 0);
  }
  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }
  if (!res.ok) {
    const msg = (data as { error?: { message?: string } } | null)?.error?.message ?? "";
    throw new ApiError(msg, res.status);
  }
  return data as T;
}

/** Envio com progresso (fetch não informa o progresso do upload). */
export function uploadImage(file: File, onProgress?: (fraction: number) => void): Promise<Upload> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", BASE + "/envio");
    xhr.withCredentials = true;
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress?.(e.loaded / e.total);
    };
    xhr.onload = () => {
      let data: unknown = null;
      try {
        data = JSON.parse(xhr.responseText);
      } catch {
        data = null;
      }
      if (xhr.status >= 200 && xhr.status < 300 && data && typeof (data as Upload).url === "string") {
        resolve(data as Upload);
      } else {
        reject(new ApiError((data as { error?: { message?: string } } | null)?.error?.message ?? "", xhr.status));
      }
    };
    xhr.onerror = () => reject(new ApiError("", 0));
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}

export const api = {
  account: () => request<AccountResponse>("GET", "/conta"),
  subscribe: (plano: string, chave: string) =>
    request<{ ok: boolean; repetido: boolean; conta: AccountSummary }>("POST", "/assinatura", { plano, chave }),
  voices: () => request<{ vozes: Voice[]; frase: string }>("GET", "/vozes"),
  summary: (o: Partial<CreateOptions>) => request<CreateSummary>("POST", "/anuncios/resumo", o),
  create: (o: CreateOptions & { chave: string; confirmado: true }) => request<Ad>("POST", "/anuncios", o),
  ads: () => request<{ anuncios: AdListItem[]; conta: AccountSummary }>("GET", "/anuncios"),
  ad: (id: string) => request<Ad>("GET", `/anuncios/${encodeURIComponent(id)}`),
  editAd: (id: string, body: { legenda?: string; hashtags?: string[]; estilo_legenda?: string; nome?: string; restaurar_texto?: boolean }) =>
    request<Ad>("PATCH", `/anuncios/${encodeURIComponent(id)}`, body),
  retry: (id: string, chave: string) =>
    request<Ad>("POST", `/anuncios/${encodeURIComponent(id)}/tentar`, { chave, confirmado: true }),
  deleteAd: (id: string) => request<{ ok: boolean }>("DELETE", `/anuncios/${encodeURIComponent(id)}`),
  duplicate: (id: string) => request<{ rascunho: DuplicateDraft }>("POST", `/anuncios/${encodeURIComponent(id)}/duplicar`),
  rate: (id: string, body: { estrelas: number; problemas: string[]; comentario: string }) =>
    request<Ad>("POST", `/anuncios/${encodeURIComponent(id)}/avaliacao`, body),
  products: () => request<{ produtos: SavedProduct[] }>("GET", "/produtos"),
  drafts: () => request<{ rascunhos: SavedDraft[] }>("GET", "/rascunhos"),
  draft: (id: string) => request<SavedDraft>("GET", `/rascunhos/${encodeURIComponent(id)}`),
  saveDraft: (dados: object, etapa: number, id?: string) =>
    id
      ? request<SavedDraft>("PUT", `/rascunhos/${encodeURIComponent(id)}`, { dados, etapa })
      : request<SavedDraft>("POST", "/rascunhos", { dados, etapa }),
  deleteDraft: (id: string) => request<{ ok: boolean }>("DELETE", `/rascunhos/${encodeURIComponent(id)}`),
  plans: () => request<{ planos: PublicationPlan[]; real: boolean }>("GET", "/planos-publicacao"),
  createPlan: (body: PlanInput & { chave: string }) => request<PublicationPlan>("POST", "/planos-publicacao", body),
  editPlan: (id: string, body: Partial<PlanInput> & { restaurar_texto?: boolean }) =>
    request<PublicationPlan>("PATCH", `/planos-publicacao/${encodeURIComponent(id)}`, body),
  setPlanState: (id: string, estado: PlanState) => request<PublicationPlan>("POST", `/planos-publicacao/${encodeURIComponent(id)}/estado`, { estado }),
  cancelPlan: (id: string) => request<PublicationPlan>("POST", `/planos-publicacao/${encodeURIComponent(id)}/cancelar`),
  renameDraft: (id: string, titulo: string) => request<SavedDraft>("PATCH", `/rascunhos/${encodeURIComponent(id)}`, { titulo }),
  duplicateDraft: (id: string) => request<SavedDraft>("POST", `/rascunhos/${encodeURIComponent(id)}/duplicar`),
  profile: () => request<ProfileResponse>("GET", "/perfil/analise"),
  radar: (p: { q?: string; categoria?: string; ordem?: string }) => {
    const qs = new URLSearchParams(Object.entries(p).filter(([, v]) => !!v) as [string, string][]).toString();
    return request<RadarResponse>("GET", qs ? `/radar?${qs}` : "/radar");
  },
  radarPhoto: (id: string) => request<{ url: string; demonstracao: boolean }>("POST", `/radar/${encodeURIComponent(id)}/foto`),
  importProduct: (url: string) => request<ImportResult>("POST", "/importar", { url }),
  radarProduct: (id: string) =>
    request<{ disponivel: boolean; demonstracao: boolean; aviso?: string; produto: RadarDetail }>("GET", `/radar/${encodeURIComponent(id)}`),
  preferences: () => request<{ preferencias: Preferences }>("GET", "/preferencias"),
  savePreferences: (p: Preferences) => request<{ preferencias: Preferences }>("PUT", "/preferencias", p),

  tiktok: () => request<TikTokState>("GET", "/tiktok"),
  connectDemo: (apelido: string) => request<TikTokAccount>("POST", "/tiktok/contas", { apelido, simulada: true }),
  disconnect: (id: string) => request<{ ok: boolean }>("DELETE", `/tiktok/contas/${encodeURIComponent(id)}`),
  creator: (id: string) => request<CreatorInfo>("GET", `/tiktok/contas/${encodeURIComponent(id)}/criador`),
  publications: () =>
    request<{ publicacoes: Publication[]; contas: TikTokAccount[]; real: boolean }>("GET", "/publicacoes"),
  adPublications: (id: string) =>
    request<{ publicacoes: Publication[] }>("GET", `/anuncios/${encodeURIComponent(id)}/publicacoes`),
  publish: (id: string, body: PublishRequest) =>
    request<Publication>("POST", `/anuncios/${encodeURIComponent(id)}/publicacoes`, body),
  cancelPublication: (id: string) => request<Publication>("POST", `/publicacoes/${encodeURIComponent(id)}/cancelar`),
  draftUploads: (id: string) =>
    request<{ envios: DraftUpload[]; real: boolean; pessoa_real: boolean }>("GET", `/anuncios/${encodeURIComponent(id)}/rascunho-tiktok`),
  sendDraft: (id: string, body: { conta: string; chave: string }) =>
    request<DraftUpload>("POST", `/anuncios/${encodeURIComponent(id)}/rascunho-tiktok`, body),
};

/** Uma chave por clique: o mesmo clique repetido nunca cria dois pedidos (o servidor deduplica pela chave). */
export function newKey(prefix: string): string {
  const rnd = globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`;
  return `${prefix}-${rnd}`.replace(/[^\w-]/g, "").slice(0, 80);
}
