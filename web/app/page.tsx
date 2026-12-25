import { redirect } from "next/navigation";
import { getJson } from "@/lib/api";
import { defaultLigaHref } from "@/lib/nav";
import type { SeasonInfo } from "@/lib/types";

/** La portada es la Liga 1 de la temporada por defecto: 2027 (por empezar) mientras la API no la liste; después, la última, en su torneo más reciente. */
export default async function Home() {
  const { seasons } = await getJson<{ seasons: SeasonInfo[] }>("/v1/seasons");
  redirect(defaultLigaHref(seasons));
}
