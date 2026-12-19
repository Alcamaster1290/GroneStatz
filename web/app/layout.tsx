import type { Metadata } from "next";
import { IBM_Plex_Sans } from "next/font/google";
import Link from "next/link";
import "./globals.css";
import Header from "@/components/Header";
import KeepScrollForms from "@/components/KeepScrollForms";
import FooterNote from "@/components/competitions/FooterNote";
import { getJson } from "@/lib/api";
import type { CompetitionsIndex } from "@/lib/competitionTypes";
import { getOptional } from "@/lib/competitions";
import { formatDate } from "@/lib/format";
import { defaultLigaHref } from "@/lib/nav";
import type { ReleaseInfo, SeasonInfo } from "@/lib/types";

export const dynamic = "force-dynamic";

const sans = IBM_Plex_Sans({ subsets: ["latin"], weight: ["400", "500", "600"], display: "swap", variable: "--font-sans" });

export const metadata: Metadata = {
  title: { default: "GroneStats", template: "%s · GroneStats" },
  description: "Análisis de la Liga 1 del Perú: tabla, probabilidad de título, xG, formaciones y jugadores.",
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const [release, { seasons }, competitions] = await Promise.all([getJson<ReleaseInfo>("/v1/release"), getJson<{ seasons: SeasonInfo[] }>("/v1/seasons"), getOptional<CompetitionsIndex>("/v1/competiciones")]); // sin competiciones, Liga 1 sigue igual
  const ligaHref = defaultLigaHref(seasons); // la portada es esta misma página: 2027 mientras la API no lo liste, después la última temporada
  return (
    <html lang="es" className={sans.variable}>
      <body className="min-h-screen bg-bg font-sans text-ink antialiased">
        <Header seasons={seasons.map((item) => ({ season: item.season, tournaments: item.tournaments }))} ligaHref={ligaHref} competitions={competitions ? { ligas: competitions.ligas.map((item) => ({ liga: item.liga, nombre: item.nombre, temporadas: item.temporadas.map((s) => ({ season: s.season })) })) } : null} />
        <KeepScrollForms />
        <main className="mx-auto w-full max-w-7xl px-4 py-6">{children}</main>
        <footer className="mx-auto w-full max-w-7xl px-4 pb-10 pt-4 text-xs text-muted">
          <FooterNote
            competitions={competitions ? { release_id: competitions.release_id, data_as_of: competitions.data_as_of, draft: competitions.draft } : null}
            liga1={
              <p>
                Datos hasta el {formatDate(release.data_as_of)} (hora de Lima) · release <span className="num">{release.release_id}</span> ·{" "}
                <Link href="/estado" className="underline">
                  estado de los datos
                </Link>
              </p>
            }
          />
        </footer>
      </body>
    </html>
  );
}
