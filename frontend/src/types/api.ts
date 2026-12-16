// Formas das respostas da área do cliente (/api/c). O FastAPI é a autoridade: franquia, custos, modelo, voz,
// estados e segurança são decididos lá; aqui só se mostra e se pede.

export type ModeKey = "auto" | "pov_unboxing" | "pov_review" | "ugc_review" | "cinematico" | "demonstracao" | "moda";
/** Variações de apresentação do modo Moda (uma pessoa adulta fictícia vestindo a peça). */
export const FASHION_STYLES = ["espelho", "celular", "pose", "apresentacao", "lookbook", "demonstracao"] as const;
export type FashionStyle = (typeof FASHION_STYLES)[number];
export type FashionWearer = "mulher" | "homem";
export const FASHION_TEXT_MAX = 90;
export type VideoLanguage = "pt-BR" | "en" | "es";
export const CAPTION_STYLES = [
  "padrao", "dinamica", "minima", "contraste", "destaque", "palavra", "karaoke", "revelar",
  "editorial", "cinematico", "contorno", "central", "marca", "classico", "impacto",
] as const;
export type CaptionStyle = (typeof CAPTION_STYLES)[number];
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
  resolucao?: string;
  /** false: plano ainda em validação (não pode ser assinado) */
  disponivel?: boolean;
  validacao?: string;
}

export interface AccountSummary {
  /** `ref`: referência pública da conta (hash), só para separar dados locais; o id da sessão nunca vem ao navegador */
  cliente: { ref: string; nome: string; simulado: boolean };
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
  maos: "nenhuma" | "pov" | "lateral" | "automatico" | "pessoa";
}

export interface AccountResponse {
  conta: AccountSummary;
  planos: Plan[];
  demonstracao: boolean;
  formatos: Record<ModeKey, ModeInfo>;
  idiomas: Record<VideoLanguage, string>;
  estilos_legenda: Record<CaptionStyle, string>;
  aviso_conta: string;
  problemas?: Record<string, string>;
}

export interface Voice {
  id: string;
  nome: string;
  descricao: string;
  genero: "feminina" | "masculina" | "neutra";
  estilo: string;
  categorias?: string[];
  previa: string;
  previa_teste: boolean;
  idiomas: VideoLanguage[];
  /** curadoria editorial (vozes principais); não é ranking de qualidade */
  destaque?: boolean;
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
  referencia?: string;
  nome?: string;
  preco?: string;
  caracteristicas?: string;
  info?: string;
  /** só no modo Moda */
  estilo_moda?: FashionStyle;
  pessoa_moda?: FashionWearer;
  texto_tela?: string;
  pessoa?: string;
  autorizacao_pessoa?: boolean;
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
  /** na fila de produção (ainda sem vaga): posição; null quando já está produzindo */
  fila?: { posicao: number } | null;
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
  /** o texto do post foi editado (dá para restaurar a sugestão sem custo) */
  texto_editado?: boolean;
  /** a sugestão original do texto do post (restaurar não custa nada) */
  sugestao?: { legenda: string; hashtags: string[] };
  /** a narração ou o texto na tela chamam para o carrinho: o produto precisa ser adicionado no TikTok */
  chamada_carrinho?: boolean;
  conta?: AccountSummary;
  embalagem?: string | null;
  referencia?: string | null;
  versoes?: { n: number; em: number | null; url: string }[];
  avaliacao?: Rating | null;
}

export interface Rating {
  estrelas: number;
  problemas: string[];
  comentario: string;
  em?: number;
}

export type AdListItem = Pick<Ad, "id" | "nome" | "criado" | "estado" | "capa" | "video" | "foto" | "demonstracao"> &
  Partial<Pick<Ad, "duracao_s" | "modo" | "idioma">>;

/** Rascunho devolvido por "Duplicar": as mesmas escolhas, nada produzido nem cobrado. */
export interface DuplicateDraft {
  foto: string;
  embalagem: string;
  referencia: string;
  formato: ModeKey;
  narracao: boolean;
  voz: string;
  legendas: boolean;
  estilo_legenda: CaptionStyle;
  idioma: VideoLanguage;
  nome: string;
  preco: string;
  info: string;
  estilo_moda?: FashionStyle | "";
  pessoa_moda?: FashionWearer | "";
  texto_tela?: string;
}

export interface Preferences {
  voz?: string;
  estilo_legenda?: CaptionStyle;
  idioma?: VideoLanguage;
  narracao?: boolean;
  legendas?: boolean;
}

export interface SavedProduct {
  id: string;
  foto: string;
  embalagem: string;
  referencia: string;
  nome: string;
  info: string;
  preco: string;
  videos: number;
  ultimo: number | null;
}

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

/** Análise do perfil (Missão 7): só demonstração até a conexão oficial com o TikTok existir. */
export interface ProfileGroup {
  videos: number;
  mediana_views: number;
  engajamento_mediano_pct: number;
  suficiente: boolean;
}
export interface ProfileRecommendation {
  titulo: string;
  porque: string;
  confianca: "baixa" | "média" | "—";
}
export interface ProfileAnalysis {
  suficiente: boolean;
  motivo?: string;
  videos?: number;
  periodo_dias?: number;
  mediana_views?: number;
  engajamento_mediano_pct?: number;
  por_semana?: number;
  por_horario?: Record<string, ProfileGroup>;
  /** soma do último mês e a variação das visualizações contra o mês anterior (null sem mês anterior) */
  ultimos_30_dias?: { views: number; likes: number; comments: number; shares: number; videos: number; variacao_views_pct: number | null };
  destaques?: { id: string; titulo: string; views: number; vezes_a_mediana: number }[];
  recomendacoes?: ProfileRecommendation[];
  metodo?: string;
}
export interface ProfileResponse {
  disponivel: boolean;
  demonstracao: boolean;
  aviso?: string;
  motivo?: string;
  seguidores?: number;
  analise?: ProfileAnalysis;
}

/** Produtos em alta (Missão 10): só demonstração, sem métrica inventada, até haver fonte licenciada. */
export interface RadarProduct {
  id: string;
  nome: string;
  categoria: string;
  categoria_nome: string;
  preco: string;
  preco_num: number;
  /** o preço é um exemplo, não de uma loja */
  preco_exemplo: boolean;
  descricao: string;
  /** ilustração feita pelo código (direitos próprios), nunca foto de terceiros */
  imagem: string;
  imagem_ilustracao: boolean;
  fonte: string;
  atualizado: string;
  demonstracao: boolean;
  modo_sugerido: ModeKey;
}
export interface RadarDetail extends RadarProduct {
  ideias: string[];
}
/** Importar por link: só preenche campos editáveis (dados não confiáveis, já limpos no servidor). */
export interface ImportResult {
  nome: string;
  preco: string;
  caracteristicas: string;
  foto: string;
  origem: { url: string; site: string };
  avisos: string[];
  demonstracao: boolean;
}
export interface RadarSource {
  id: string;
  nome: string;
  disponivel: boolean;
  motivo: string;
}
export interface RadarResponse {
  disponivel: boolean;
  demonstracao: boolean;
  aviso?: string;
  motivo?: string;
  fontes: RadarSource[];
  categorias?: Record<string, string>;
  ordens?: Record<string, string>;
  produtos?: RadarProduct[];
}

/** Rascunho da criação guardado no servidor (Meus vídeos → Rascunhos). Não é pedido de produção. */
export interface SavedDraft {
  id: string;
  etapa: number;
  modo: ModeKey | "";
  foto: string;
  nome: string;
  /** o nome dado em Renomear ("" = usa o nome do produto) */
  titulo: string;
  criado: number;
  atualizado: number;
  dados?: Record<string, unknown>;
}

/** Envio como rascunho para a caixa de entrada do TikTok. Rascunho enviado nunca é "publicado". */
export type DraftUploadState =
  | "preparado"
  | "upload_iniciado"
  | "enviado"
  | "aguardando_cliente"
  | "publicado_verificado"
  | "falhou"
  | "desconhecido";

export interface DraftUpload {
  id: string;
  conta: string;
  video: string;
  estado: DraftUploadState;
  estado_nome: string;
  simulado: boolean;
  erro: string;
  criado: number;
  atualizado: number;
  legenda_transferida: boolean;
  ancora_produto: boolean;
}

/** Publicação PLANEJADA (Missão 10): um vídeo pronto, um dia e hora, e o texto daquela publicação. Não é envio:
 *  chegar a hora deixa "pronto para compartilhar"; quem publica é o cliente, no app do TikTok. */
export type PlanState = "planejado" | "pronto" | "aguardando_tiktok" | "informado" | "confirmado" | "falhou" | "cancelado";
export const ACTIVE_PLAN_STATES: readonly PlanState[] = ["planejado", "pronto", "aguardando_tiktok"];
export interface PlanVideoInfo {
  existe: boolean;
  pronto: boolean;
  nome?: string;
  capa?: string | null;
  foto?: string | null;
  video?: string | null;
  arquivo?: string;
  duracao_s?: number | null;
  modo?: ModeKey;
  pessoa_real?: boolean;
  /** vídeo antigo cuja narração convida para o carrinho (limite comunicado ao compartilhar) */
  chamada_carrinho?: boolean;
}
export interface PublicationPlan {
  id: string;
  video: string;
  estado: PlanState;
  estado_nome: string;
  /** ISO 8601 em UTC; a tela mostra no fuso do navegador */
  quando: string;
  fuso: string;
  legenda: string;
  hashtags: string[];
  texto_editado: boolean;
  editavel: boolean;
  proximos: PlanState[];
  motivo: string;
  criado: number;
  atualizado: number;
  video_info: PlanVideoInfo;
}
export interface PlanInput {
  video: string;
  quando: string;
  fuso: string;
  legenda: string;
  hashtags: string[];
}
