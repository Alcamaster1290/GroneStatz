import { renderToStaticMarkup } from "react-dom/server";
import PlayerAvatar from "./PlayerAvatar";
import { asset } from "@/lib/api";

/* El avatar con y sin foto. La ruta de la foto la manda la API (`/assets/players/<id>.<ext>`); la URL pública la arma `asset`, como en los escudos y en las fotos de Liga 1. */
const PHOTO = "/assets/players/123456.jpg";
const club = { color: "#b91c1c" };

const avatar = (props: Partial<Parameters<typeof PlayerAvatar>[0]> = {}) => renderToStaticMarkup(<PlayerAvatar name="Catashunga Junior" shirt={null} club={club} {...props} />);

describe("PlayerAvatar con foto", () => {
  it("una imagen redonda con la URL pública, carga diferida, alt vacío y tamaño fijo", () => {
    const html = avatar({ photo: PHOTO, size: 26 });
    expect(asset(PHOTO)).toMatch(/\/assets\/players\/123456\.jpg$/);
    expect(html).toContain(`src="${asset(PHOTO)}"`);
    expect(html).toContain('alt=""');
    expect(html).toContain('loading="lazy"');
    expect(html).toContain('width="26"');
    expect(html).toContain('height="26"');
    expect(html).toContain("width:26px;height:26px");
    expect(html.match(/<img/g)).toHaveLength(1);
  });
  it("recortada hacia arriba (se ve la cara), redonda y con fondo neutro mientras carga", () => {
    const html = avatar({ photo: PHOTO });
    expect(html).toMatch(/<img[^>]*class="[^"]*\bobject-cover\b[^"]*"/);
    expect(html).toMatch(/<img[^>]*class="[^"]*\bobject-top\b[^"]*"/);
    expect(html).toMatch(/<img[^>]*class="[^"]*\brounded-full\b[^"]*"/);
    expect(html).toMatch(/<img[^>]*class="[^"]*\bbg-wash\b[^"]*"/);
  });
  it("no pinta el dorsal ni las iniciales, pero conserva el dorsal en texto oculto", () => {
    const html = avatar({ photo: PHOTO, shirt: 9 });
    expect(html).not.toContain("aria-hidden");
    expect(html).not.toMatch(/>9</);
    expect(html).not.toContain("CJ");
    expect(html).toContain('<span class="sr-only">dorsal 9</span>');
    expect(avatar({ photo: PHOTO })).not.toContain("dorsal");
  });
  it("una ruta vacía no es una foto: vale el avatar de siempre", () => {
    expect(avatar({ photo: "" })).toBe(avatar());
  });
});

describe("PlayerAvatar sin foto", () => {
  it("sin foto, con null o con undefined es el mismo avatar: dorsal o iniciales sobre el color del club", () => {
    const base = avatar({ shirt: 9 });
    expect(avatar({ shirt: 9, photo: null })).toBe(base);
    expect(avatar({ shirt: 9, photo: undefined })).toBe(base);
    expect(base).not.toContain("<img");
    expect(base).toContain("background:#b91c1c;color:#ffffff");
    expect(base).toMatch(/aria-hidden="true"[^>]*>9<\/span>/);
    expect(base).toContain('<span class="sr-only">dorsal 9</span>');
    const initialsOnly = avatar({ club: { color: null } });
    expect(initialsOnly).toMatch(/bg-wash text-ink[^>]*>CJ</);
    expect(initialsOnly).not.toContain("dorsal");
  });
});

describe("PlayerAvatar no nombra las fuentes", () => {
  it("ni en el alt ni en ningún atributo", () => {
    expect([avatar({ photo: PHOTO, shirt: 9 }), avatar({ shirt: 9 })].join("\n")).not.toMatch(/sofascore|dechalaca|transfermarkt/i);
  });
});
