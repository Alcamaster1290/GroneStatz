# Borrador: solicitud de permiso a Transfermarkt (SIN ENVIAR)

> Estado: **borrador. No se ha enviado nada a nadie.** Lo prepara el agente de T6 (`2026-12-22-edad-nacionalidad-liga2-3.md`) para que Alvaro decida si lo envía, lo edita o lo descarta. Hasta que haya una respuesta escrita **no se publica ni se nombra nada de Transfermarkt** y no se descarga nada del sitio (el plan `2026-12-21-transfermarkt-referencia-privada.md` sigue vigente: solo referencia privada).

## Qué decide Alvaro antes de enviarlo

- [ ] **Si se envía.** El permiso no está garantizado; los términos del sitio (según fuentes secundarias, no leídas en directo) prohíben bots, scraping y la reutilización de su base; lo normal es que la respuesta sea una licencia de pago o un no.
- [ ] **Dirección de destino.** No se verificó: la herramienta de la sesión no abre transfermarkt.* y en esta sesión no se buscó el contacto. Alvaro debe leer el apartado de contacto/aviso legal (Impressum) del sitio y usar el canal que indiquen para licencias de datos o colaboraciones; no se debe usar un correo de soporte genérico sin comprobarlo.
- [ ] **Naturaleza del proyecto** (sin ánimo de lucro o con ingresos; a título personal o de una empresa), que cambia lo que se puede pedir y el precio.
- [ ] **Datos de contacto y URL pública** del proyecto (hoy GroneStatz aún no está desplegado: indicar la dirección cuando exista o decir «en desarrollo»).

## Texto propuesto (español)

**Asunto:** Solicitud de permiso para mostrar fecha de nacimiento (año) y nacionalidad de jugadores de Liga 2 y Liga 3 de Perú

Hola:

Soy Alvaro Cáceres Chávez, desarrollador de **GroneStatz**, una web de análisis estadístico del fútbol peruano (Liga 1, Liga 2 y Liga 3) [sin ánimo de lucro / con publicidad: completar]. Les escribo para preguntar si es posible obtener un permiso o una licencia para un uso muy concreto.

**Qué necesitamos.** Para los jugadores de la Liga 2 y la Liga 3 de Perú (unos 1.600 por temporada), solo el **año de nacimiento** y la **nacionalidad**. No necesitamos valores de mercado, traspasos, fotos, ni su texto o imágenes.

**Para qué.** Mostrar en nuestra web si cada club cumple las reglas de la temporada 2027 de la Federación Peruana de Fútbol (cupos de extranjeros y de jugadores Sub-23, Sub-21, Sub-20 y Sub-17), que se definen por año de nacimiento y nacionalidad, y la edad en las tablas de jugadores. Hoy no existe una fuente pública con ese dato para esas dos categorías.

**Qué ofrecemos.** Atribución visible a Transfermarkt con enlace a la ficha de cada jugador o club, sin copiar nada más; que el dato se muestre solo en la forma indicada (año de nacimiento y nacionalidad); y cumplir las condiciones de actualización, retirada o pago que ustedes indiquen.

**Qué preguntamos.**
1. ¿Es posible conceder un permiso, o ofrecen una licencia de datos para este uso? ¿Con qué condiciones y coste?
2. Si no es posible, ¿nos confirman por escrito qué usos del sitio están permitidos para un proyecto como el nuestro?
3. ¿Existe algún canal oficial (API o archivo) para pedir estos datos?

**Lo que ya hacemos con respeto a sus términos.** No rastreamos ni automatizamos el sitio; no publicamos datos de Transfermarkt; no los usamos para entrenar modelos. Si no recibimos respuesta o la respuesta es negativa, seguiremos como hasta ahora.

Quedo atento a su respuesta. Muchas gracias.

Alvaro Cáceres Chávez
[correo, URL del proyecto]

## Proposed text (English, same content)

**Subject:** Permission request to display birth year and nationality of Peruvian Liga 2 and Liga 3 players

Hello,

I am Alvaro Cáceres Chávez, developer of **GroneStatz**, a statistical analysis website about Peruvian football (Liga 1, Liga 2 and Liga 3) [non-profit / ad-supported: fill in]. I would like to ask whether you can grant a permission or a licence for one specific use.

**What we need.** For Peruvian Liga 2 and Liga 3 players (about 1,600 per season), only the **year of birth** and the **nationality**. We do not need market values, transfers, photos, or your text or images.

**What for.** To show on our website whether each club meets the Peruvian Football Federation's 2027 rules (foreign-player limits and Under-23, Under-21, Under-20 and Under-17 requirements), which are defined by birth year and nationality, and to show age in player tables. There is currently no public source for this data in those two divisions.

**What we offer.** Visible credit to Transfermarkt with a link to the relevant player or club page, nothing else copied; display limited to birth year and nationality; and compliance with whatever update, removal or payment conditions you set.

**Our questions.**
1. Can you grant permission, or do you offer a data licence for this use? On what terms and at what cost?
2. If not, can you confirm in writing which uses of the site are allowed for a project like ours?
3. Is there an official channel (API or file) to request this data?

**What we already do to respect your terms.** We do not crawl or automate the site; we publish no Transfermarkt data; we do not use it to train models. If we get no reply, or a negative one, we will carry on as we do now.

Thank you,
Alvaro Cáceres Chávez
[email, project URL]

## Notas para quien lo revise

- La cifra «unos 1.600 por temporada» sale de nuestro paquete de competiciones (1.614 jugadores distintos de Liga 2 y 3 en 2026); es una cifra propia, no de Transfermarkt.
- No se adjunta ni se cita ningún dato de la muestra privada.
- «No usamos los datos para entrenar modelos» es verdad hoy (la muestra solo sirvió para medir el acierto de otras fuentes y calibrar constantes propias); si el plan de calibración del XI estimado (T5) usa datos de Transfermarkt, revisar esa frase antes de enviar.
- Si la respuesta fuese afirmativa, T6 pasa a un plan de ingesta con esa licencia: tabla `player_bio` (año y nacionalidad) sin cambiar el esquema propuesto, y la atribución que ellos pidan en lugar del pie de Wikipedia.
