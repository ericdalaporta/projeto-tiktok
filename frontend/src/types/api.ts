// Formas das respostas da área do cliente (/api/c). O FastAPI é a autoridade: franquia, custos, modelo, voz,
// estados e segurança são decididos lá; aqui só se mostra e se pede.

export type ModeKey = "auto" | "pov_unboxing" | "pov_review" | "ugc_review" | "cinematico" | "demonstracao";
export type VideoLanguage = "pt-BR" | "en" | "es";
export type CaptionStyle = "padrao" | "dinamica" | "minima" | "contraste" | "destaque";
export type AdState = "rascunho" | "produzindo" | "pronto" | "falhou";
export type StepKey = "analise" | "roteiro" | "narracao" | "quadros" | "cenas" | "legendas" | "montagem";

export interface Plan {
  id: string;
  nome: string;
  preco: string;
  videos_mes: number;
  duracao_s: number;
  min_generativo_s: number;
  qualidade: string;
  descricao: string;
  inclui: string[];
  experimental: boolean;
}

export interface AccountSummary {
  cliente: { id: string; nome: string; simulado: boolean };
  plano: Plan | null;
  videos_total: number;
  videos_usados: number;
  videos_em_producao: number;
  videos_restantes: number;
  periodo_fim: number | null;
  renovacao_paga: boolean;
}

export interface ModeInfo {
  nome: string;
  descricao: string;
  precisa_narracao: boolean;
  maos: "nenhuma" | "pov" | "lateral" | "automatico";
}

export interface AccountResponse {
  conta: AccountSummary;
  planos: Plan[];
  demonstracao: boolean;
  formatos: Record<ModeKey, ModeInfo>;
  idiomas: Record<VideoLanguage, string>;
  estilos_legenda: Record<CaptionStyle, string>;
  aviso_conta: string;
}

export interface Voice {
  id: string;
  nome: string;
  descricao: string;
  genero: "feminina" | "masculina";
  estilo: string;
  previa: string;
  previa_teste: boolean;
  idiomas: VideoLanguage[];
}

export interface Upload {
  url: string;
  [k: string]: unknown;
}

export interface CreateOptions {
  foto: string;
  formato: ModeKey;
  narracao: boolean;
  voz?: string;
  legendas: boolean;
  estilo_legenda: CaptionStyle;
  idioma: VideoLanguage;
  embalagem?: string;
  nome?: string;
  preco?: string;
  caracteristicas?: string;
  info?: string;
}

export interface CreateSummary {
  duracao_s: number;
  min_generativo_s: number;
  qualidade: string;
  plano: string;
  voz: string;
  videos_restantes: number;
  pode_criar: boolean;
  motivo: string;
  avisos: string[];
  demonstracao: boolean;
  formato: string;
  modo: ModeKey;
  idioma: VideoLanguage;
  estilo_legenda: CaptionStyle;
  narracao: boolean;
  legendas: boolean;
}

export interface AdStep {
  id: StepKey;
  texto: string;
  estado: "feito" | "atual" | "pendente";
}

export interface Ad {
  id: string;
  nome: string;
  criado: number | null;
  estado: AdState;
  etapas: AdStep[];
  erro: string;
  foto: string | null;
  video: string | null;
  capa: string | null;
  duracao_s: number | null;
  arquivo: string;
  legenda: string;
  hashtags: string[];
  falas: string[];
  estilo_legenda: CaptionStyle;
  estilos_legenda: Record<CaptionStyle, string>;
  voz: { id: string | null; nome: string };
  formato: string;
  modo: ModeKey;
  modo_pedido: ModeKey;
  idioma: VideoLanguage;
  narracao: boolean;
  legendas: boolean;
  sem_som: boolean;
  avisos: string[];
  aviso_ia: string;
  demonstracao: boolean;
  falas_mudaram: boolean;
  conta?: AccountSummary;
}

export type AdListItem = Pick<Ad, "id" | "nome" | "criado" | "estado" | "capa" | "video" | "foto" | "demonstracao">;

export interface TikTokAccount {
  id: string;
  apelido: string;
  usuario: string;
  simulada: boolean;
  privada: boolean;
  estado: string;
  precisa_reconectar: boolean;
}

export interface TikTokState {
  real: boolean;
  contas: TikTokAccount[];
  declaracao: string;
  declaracao_marca: string;
  aviso: string;
  privacidades: Record<string, string>;
  posts_por_dia: number;
  loja: { disponivel: boolean; simulada: boolean; motivo: string };
}

export interface CreatorInfo {
  creator_nickname: string;
  creator_username: string;
  privacy_level_options: string[];
  privacidades: { id: string; nome: string }[];
  comment_disabled: boolean;
  duet_disabled: boolean;
  stitch_disabled: boolean;
  max_video_post_duration_sec: number;
  pode_publicar: boolean;
}

export type PublicationState =
  | "agendada"
  | "enviando"
  | "processando"
  | "publicada"
  | "falhou"
  | "cancelada"
  | "incerta"
  | "reautorizar"
  | "consentimento";

export interface Publication {
  id: string;
  conta: string;
  video: string;
  estado: PublicationState;
  estado_nome: string;
  agendado: string | null;
  criado: string | null;
  publicado_em: string | null;
  erro: string;
  tentativas: number;
  legenda: string;
  hashtags: string[];
  privacidade: string;
  privacidade_nome: string;
  comercial: { ativo: boolean; sua_marca: boolean; conteudo_de_marca: boolean };
  ia: boolean;
  produto: { id: string; nome: string } | null;
  cancelavel: boolean;
  simulada: boolean;
}

export interface PublishRequest {
  chave: string;
  conta: string;
  privacidade: string;
  legenda: string;
  hashtags: string[];
  comentarios: boolean;
  dueto: boolean;
  stitch: boolean;
  comercial: { ativo: boolean; sua_marca: boolean; conteudo_de_marca: boolean };
  quando: string;
  consentimento: boolean;
}
