/** The 24 chapters of the coalition agreement (`COALITION_CHAPTERS`, app/methodo/onh_pipeline.py). */
export const CHAPTER_NAMES = [
  "Logement",
  "État moderne",
  "Politique européenne et étrangère",
  "Coopération au développement",
  "Défense",
  "Finances publiques et fiscalité",
  "Environnement, biodiversité, climat et énergies renouvelables",
  "Famille et solidarité",
  "Santé",
  "Sécurité sociale",
  "Justice",
  "Sécurité intérieure",
  "Education, enfance et jeunesse, enseignement supérieur et recherche",
  "Agriculture et viticulture",
  "Économie",
  "Énergie",
  "Tourisme",
  "Travail",
  "Culture",
  "Migration",
  "Vivre-ensemble interculturel",
  "Égalité des chances",
  "Planification du développement du territoire",
  "Sports",
];

export const LOGEMENT_MINISTER = "Ministre du Logement et de l’Aménagement du territoire";
export const UPDATED_AT = "15 décembre 2026";

export function slugify(name: string): string {
  return name
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}
