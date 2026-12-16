import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { toast } from "sonner";
import { EMPTY_DRAFT, type StartState } from "@/features/create/draft";
import { api } from "@/services/api";
import type { ImportResult, RadarProduct } from "@/types/api";

/** Abrir a criação a partir de um produto (Missão 10). Nada aqui gera vídeo nem usa a franquia.
 *  - Produto de exemplo: a ilustração vira uma foto do cliente (pode trocar ou remover) e o assistente avisa que é de
 *    demonstração; se a cópia falhar, a criação abre sem foto, com aviso.
 *  - Importado por link: os campos chegam preenchidos (editáveis) e o rascunho guarda de onde veio. */
export function useStartFromProduct() {
  const nav = useNavigate();
  const { t } = useTranslation();
  const [busy, setBusy] = useState("");
  const running = useRef(false);

  const fromDemo = async (p: RadarProduct) => {
    if (running.current) return;
    running.current = true;
    setBusy(p.id);
    let foto = "";
    try {
      foto = (await api.radarPhoto(p.id)).url;
    } catch {
      toast.error(t("radar.photoFailed"));
    } finally {
      running.current = false;
      setBusy("");
    }
    const caracteristicas = [p.categoria_nome && t("radar.categoryLine", { name: p.categoria_nome }), p.descricao].filter(Boolean).join("\n");
    void nav("/criar", {
      state: {
        start: { ...EMPTY_DRAFT, nome: p.nome, preco: p.preco, caracteristicas, mode: p.modo_sugerido, foto, foto_demo: foto, origem: "demonstracao", origem_nome: p.fonte },
      } satisfies StartState,
    });
  };

  const fromImport = (r: ImportResult) => {
    // o que não veio (foto recusada, nome não encontrado): o cliente fica sabendo antes de conferir os campos
    for (const aviso of (r.avisos ?? []).slice(0, 3)) toast.warning(aviso);
    void nav("/criar", {
      state: {
        start: { ...EMPTY_DRAFT, nome: r.nome, preco: r.preco, caracteristicas: r.caracteristicas, foto: r.foto, origem: r.origem.url, origem_nome: r.origem.site },
      } satisfies StartState,
    });
  };

  return { busy, fromDemo, fromImport };
}
