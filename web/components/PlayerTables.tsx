import PlayerTablesBody from "@/components/PlayerTablesBody";
import { asset } from "@/lib/api";
import { type PlayerTablesData, playerTablesView } from "@/lib/playerTables";

/**
 * La sección «Jugadores» de Estadísticas de Torneo (Liga 1, 2 y 3). Este componente es del servidor y solo ARMA los datos: `playerTablesView` ordena, formatea y limpia el texto, y los escudos se resuelven aquí
 * con `asset` (el servidor conoce la dirección pública de la API; el navegador no). Lo que se pinta es `PlayerTablesBody`, de cliente, que recibe esos datos y nada más: ningún elemento ya pintado como `children`.
 * Con ese reparto la página pesa mucho menos: los elementos que pinta el servidor viajan dos veces (en el HTML y en los datos de la página), los datos de un componente de cliente, una, y su HTML solo lleva las
 * 10 primeras filas de cada tabla. Sin tablas ni nada que decir, no pinta nada.
 */
export default function PlayerTables({ data, subtitle }: { data: PlayerTablesData | null | undefined; subtitle?: string }) {
  const view = playerTablesView(data, asset);
  return view ? <PlayerTablesBody view={view} subtitle={subtitle} /> : null;
}
