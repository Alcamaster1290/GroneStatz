import { formHref, sameViewHref } from "./formHref";

describe("formHref", () => {
  it("arma la URL con los campos que tienen valor y omite los vacíos", () => {
    expect(
      formHref("/partidos", [
        ["season", "2026"],
        ["q", ""],
        ["torneo", "Clausura"],
      ]),
    ).toBe("/partidos?season=2026&torneo=Clausura");
  });
  it("devuelve la ruta sola, sin «?», cuando no queda ningún campo", () => {
    expect(formHref("/partidos", [["q", ""]])).toBe("/partidos");
    expect(formHref("/partidos", [])).toBe("/partidos");
  });
  it("conserva los campos repetidos (casillas con el mismo nombre) en su orden", () => {
    expect(
      formHref("/equipos/1-x", [
        ["objetivo", "2026"],
        ["referencia", "2025"],
        ["referencia", "2024"],
      ]),
    ).toBe("/equipos/1-x?objetivo=2026&referencia=2025&referencia=2024");
  });
  it("codifica nombres y valores como el resto de enlaces de la app", () => {
    expect(formHref("/x", [["q", "Sporting Cristal & Cía"]])).toBe("/x?q=Sporting%20Cristal%20%26%20C%C3%ADa");
  });
  it("descarta lo que no es texto (archivos) y conserva el «0»", () => {
    expect(
      formHref("/x", [
        ["foto", new Blob(["a"])],
        ["min", "0"],
      ]),
    ).toBe("/x?min=0");
  });
});

describe("sameViewHref", () => {
  const page = "http://localhost:3000/partidos?season=2026&q=gol";

  it("un formulario que envía a la página actual es un control de la vista: devuelve la URL nueva", () => {
    expect(sameViewHref("/partidos", page, [["season", "2025"]])).toBe("/partidos?season=2025");
  });
  it("acepta la acción absoluta del mismo origen (es lo que da `form.action`)", () => {
    expect(sameViewHref("http://localhost:3000/partidos", page, [["season", "2025"]])).toBe("/partidos?season=2025");
  });
  it("sin acción, o con una acción relativa a la página, se resuelve contra la página actual", () => {
    expect(sameViewHref("", page, [["q", "x"]])).toBe("/partidos?q=x");
    expect(sameViewHref("?otro=1", page, [["q", "x"]])).toBe("/partidos?q=x");
  });
  it("la consulta de la acción se descarta, como hace el navegador en un formulario GET", () => {
    expect(sameViewHref("/partidos?season=2026", page, [["q", "x"]])).toBe("/partidos?q=x");
  });
  it("si envía a otra página es navegación, no un control: null (el navegador la lleva arriba)", () => {
    expect(sameViewHref("/jugadores", page, [["q", "x"]])).toBeNull();
  });
  it("si envía a otro origen: null", () => {
    expect(sameViewHref("https://ejemplo.com/partidos", page, [["q", "x"]])).toBeNull();
  });
  it("una acción que no se puede interpretar: null", () => {
    expect(sameViewHref("http://", page, [])).toBeNull();
  });
});
