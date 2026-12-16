import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/services/api";

export const keys = {
  account: ["conta"] as const,
  voices: ["vozes"] as const,
  ads: ["anuncios"] as const,
  drafts: ["rascunhos"] as const,
  plans: ["planos"] as const,
  ad: (id: string) => ["anuncio", id] as const,
  tiktok: ["tiktok"] as const,
  publications: ["publicacoes"] as const,
  adPublications: (id: string) => ["publicacoes", id] as const,
  draftUploads: (id: string) => ["rascunho-tiktok", id] as const,
  creator: (id: string) => ["criador", id] as const,
  preferences: ["preferencias"] as const,
  products: ["produtos"] as const,
  profile: ["perfil"] as const,
  radar: (p: Record<string, string>) => ["radar", p] as const,
};

export function useProfile() {
  return useQuery({ queryKey: keys.profile, queryFn: api.profile, staleTime: 5 * 60_000 });
}

export function useRadar(p: { q: string; categoria: string; ordem: string }) {
  return useQuery({ queryKey: keys.radar(p), queryFn: () => api.radar(p), staleTime: 60_000, placeholderData: (x) => x });
}

export function usePreferences() {
  return useQuery({ queryKey: keys.preferences, queryFn: api.preferences, staleTime: 60_000 });
}

export function useProducts(enabled = true) {
  return useQuery({ queryKey: keys.products, queryFn: api.products, enabled, staleTime: 30_000 });
}

export function usePlans(enabled = true) {
  return useQuery({ queryKey: keys.plans, queryFn: api.plans, enabled, staleTime: 15_000 });
}

export function useDrafts() {
  return useQuery({ queryKey: keys.drafts, queryFn: api.drafts, staleTime: 10_000 });
}

export function useAccount() {
  return useQuery({ queryKey: keys.account, queryFn: api.account, staleTime: 15_000 });
}

export function useVoices(enabled = true) {
  return useQuery({ queryKey: keys.voices, queryFn: api.voices, enabled, staleTime: 60_000 });
}

export function useAds() {
  return useQuery({
    queryKey: keys.ads,
    queryFn: api.ads,
    refetchInterval: (q) => (q.state.data?.anuncios.some((a) => a.estado === "produzindo") ? 3000 : false),
  });
}

export function useAd(id: string, enabled = true) {
  return useQuery({
    queryKey: keys.ad(id),
    queryFn: () => api.ad(id),
    enabled: enabled && !!id,
    refetchInterval: (q) => (q.state.data?.estado === "produzindo" ? 2000 : false),
  });
}

export function useTikTok() {
  return useQuery({ queryKey: keys.tiktok, queryFn: api.tiktok, staleTime: 10_000 });
}

export function usePublications() {
  return useQuery({
    queryKey: keys.publications,
    queryFn: api.publications,
    refetchInterval: (q) =>
      q.state.data?.publicacoes.some((p) => ["enviando", "processando", "agendada"].includes(p.estado)) ? 4000 : false,
  });
}

export function useAdPublications(id: string, enabled = true) {
  return useQuery({
    queryKey: keys.adPublications(id),
    queryFn: () => api.adPublications(id),
    enabled,
    refetchInterval: (q) =>
      q.state.data?.publicacoes.some((p) => ["enviando", "processando", "agendada"].includes(p.estado)) ? 4000 : false,
  });
}

export function useDraftUploads(id: string, enabled = true) {
  return useQuery({
    queryKey: keys.draftUploads(id),
    queryFn: () => api.draftUploads(id),
    enabled,
    refetchInterval: (q) => (q.state.data?.envios.some((e) => ["preparado", "upload_iniciado", "enviado"].includes(e.estado)) ? 3000 : false),
  });
}

export function useCreator(id: string) {
  return useQuery({ queryKey: keys.creator(id), queryFn: () => api.creator(id), enabled: !!id });
}

export function useConnectDemo() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (apelido: string) => api.connectDemo(apelido),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: keys.tiktok });
      void qc.invalidateQueries({ queryKey: keys.publications });
    },
  });
}

export function useDisconnect() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.disconnect(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: keys.tiktok });
      void qc.invalidateQueries({ queryKey: keys.publications });
    },
  });
}
