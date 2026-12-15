// Marca provisória (docs/DESIGN_SYSTEM.md, "Marca"). Trocar o nome não exige mexer em componente nenhum:
// defina VITE_BRAND_NAME no build (ou edite aqui). O logotipo desenhado é o da Cenara; com outro nome,
// a interface usa o símbolo + o nome em texto.
export const BRAND = {
  name: (import.meta.env.VITE_BRAND_NAME as string | undefined)?.trim() || "Cenara",
  get custom() {
    return this.name !== "Cenara";
  },
} as const;
