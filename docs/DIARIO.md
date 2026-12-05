# Diario de desarrollo

Aquí apuntamos cómo evoluciona el proyecto: qué hicimos, qué problemas tuvimos y qué decidimos.
Añadid una entrada cada vez que terminéis algo importante.

## 30/11/2026 · Arranque del proyecto

- Creamos el repositorio en GitHub y la estructura del proyecto Reflex.
- Base de datos SQLite con las tablas que sugieren las bases: parcelas, sensores, lecturas, alertas y usuarios.
- API REST: recibir lecturas en JSON, histórico, panel resumen y alertas.
- Simulador de sensores con valores realistas según la hora del día.
- Primer panel: tarjetas por sensor, gráfica histórica y lista de alertas. Se refresca cada 5 s y funciona en móvil.
- Pruebas con pytest para la API.
- **Problema:** Reflex no funcionaba con Python 3.10.0 (error `ForwardRef ... is_class`). **Solución:** usar Python 3.12.

### Próximos pasos
- [x] Login de usuarios (agricultor / técnico)
- [x] Gestión de campos desde un mapa
- [ ] Gestión de sensores desde la web
- [ ] Contenido útil para el agricultor (ideas de los compañeros de agraria/forestal)
- [ ] Mejorar el diseño y preparar la presentación (16/12)

## 30/11/2026 · Login y roles (rama `feature/login`)

- Página de login. El panel ya no se ve sin iniciar sesión.
- Contraseñas cifradas con PBKDF2 y dos usuarios de prueba: `agricultor` y `tecnico`.
- El técnico puede cambiar los umbrales de alerta desde el panel. El agricultor no ve esa opción y, aunque lo intentara, el servidor no le deja.
- API: `POST /api/auth/login` devuelve un token. Marcar alertas y cambiar umbrales lo exigen.
- 5 pruebas nuevas: login, cifrado, token manipulado y permisos por rol.
- Es el primer cambio que hacemos con rama + pull request, como piden las bases.

## 30/11/2026 · Mapa interactivo de campos (rama `feature/mapa`)

- Nueva pestaña **Mapa** con vista satélite. Se dibuja el contorno de cada campo y la superficie (ha)
  se calcula sola. También se puede editar la forma, cambiar nombre y cultivo, o borrar el campo.
- Cada campo se colorea según su estado: verde si está bien, rojo si tiene alertas, gris si no tiene sensores.
  Con el mapa alejado se ven como puntos.
- Primer componente de React propio dentro de Reflex (Leaflet + Geoman).
- API: crear, editar y borrar campos (`POST`/`PUT`/`DELETE /api/parcels`).
- La base de datos se actualiza sola al arrancar (columnas `geometry` y `area_ha`).
- 6 pruebas nuevas: cálculo de superficie, polígonos no válidos, crear, editar y borrar, y que no deje
  borrar un campo con sensores.
- **Problema:** al editar contornos, uno de los campos no mostraba sus vértices. Guardábamos el color en
  `layer.feature` y Geoman lo usa para convertir la capa a GeoJSON. **Solución:** guardar el color en
  otra propiedad.

## 01/12/2026 · Datos de sensores creíbles y sin internet (rama `feature/clima-simulado`)

- **Problema:** los datos inventados no tenían sentido. Salían 40 °C en Motril en diciembre.
- Probamos APIs del tiempo (Open-Meteo, RIA y AEMET), pero **decidimos no depender de internet**.
  Además, esas APIs dan el tiempo de fuera, y nuestros sensores están **dentro del invernadero**.
- Hicimos un modelo de clima propio (`scripts/clima.py`):
  - Costa Tropical frente a Vega de Granada.
  - Efecto del plástico: más calor de día, ventilación, calor guardado de noche y antiheladas en
    la Vega.
  - Riego por goteo.
- Los campos de ejemplo pasan a ser dos invernaderos: **Carchuna** (Motril), con tomate cherry, y
  **Chauchina**, con lechuga. Umbrales adaptados a cada cultivo.
- El histórico es ahora de 7 días y la gráfica tiene la opción «7 d».
- Las alertas ya no se repiten: una por episodio. En una semana sale 1 alerta, una noche fría en
  Carchuna, en vez de cientos.
- 11 pruebas nuevas de realismo del clima.

## 03/12/2026 · Rediseño, alertas de muestra y usuarios (rama `feature/rediseno`)

- **Rediseño completo**: el panel se veía muy básico. Ahora es un dashboard profesional claro:
  barra lateral, tarjetas con tendencia y minigráfica, gráfica grande, alertas con consejos y un
  resumen de 24 h. Probamos antes un dibujo del invernadero, pero se veía infantil y lo descartamos.
- **Logo del equipo** en la barra lateral, en el login y en el icono de la pestaña. Los colores de la
  marca salen del logo.
- **Alertas de muestra** creíbles, generadas a partir de incidencias en los datos: fallo de la
  calefacción antiheladas, ventanas atascadas, gotero obstruido y condensación nocturna. Cada alerta
  lleva su causa y un consejo de qué hacer.
- **Rol administrador**, **gestor de usuarios** (crear, rol, contraseña, borrar) y **ajustes** de cada
  usuario (nombre visible y contraseña).
- 5 pruebas nuevas de usuarios. Además, probamos los flujos completos en el navegador con Playwright.
- **Foto de perfil** en Ajustes: se recorta en cuadrado, se reduce a 256 px y se le quitan los
  metadatos. Aparece en el menú y en la lista de usuarios.
- **Modo oscuro** con su propia paleta y un botón para cambiar de modo. En oscuro se usa la versión
  del logo con el texto blanco. El indicador de arriba ahora dice «Última actualización».

## 03/12/2026 · Catálogo de cultivos y tipos de campo (rama `feature/cultivos`)

- Catálogo de **194 cultivos** con foto, buscador y categorías. Se pueden **crear cultivos** nuevos con
  foto propia.
- Cada campo tiene su lista de **cultivos plantados**, con fecha de siembra y variedad.
- **Tipo de campo** (invernadero, túnel, malla, aire libre de regadío o de secano, vivero), que también
  cambia los datos simulados.
- **Problema:** las fotos de Wikipedia. Wikimedia rechazaba la descarga sin un contacto, y el
  artículo «Clementino» resultó ser de un rapero. **Solución:** usamos la dirección del repositorio como
  contacto, comprobamos que el artículo habla de una planta y preferimos el artículo en inglés, que
  tiene fotos reales y no láminas antiguas. Revisamos las 190 fotos a mano y descartamos 5.
- 7 pruebas nuevas (catálogo, búsqueda sin tildes, crear cultivo, plantar y quitar, fecha futura y tipo
  de campo) y 1 del modelo de clima según el tipo de campo.

## 03/12/2026 · Usuarios y Ajustes más cuidados (rama `feature/estetica-usuarios`)

- **Ajustes**:
  - Cabecera de perfil con la franja de colores del logo y la foto grande, con un botón de cámara encima.
  - Pestañas Perfil, Seguridad y Apariencia.
  - Al escribir la contraseña nueva se ve un medidor de fortaleza, y hay un botón para mostrarla u ocultarla.
  - En Apariencia, tarjetas con una miniatura para elegir el modo claro, el oscuro o el del sistema.
- **Usuarios**:
  - Resumen con el número de personas, administradores, técnicos y agricultores.
  - Buscador y filtro por rol.
  - Una tarjeta por persona, con su color de rol y un menú «⋯» con las acciones.
- En el móvil, la barra superior solo muestra el emblema del logo para que quepan todos los botones.

## 03/12/2026 · Usuarios y Ajustes más sencillos, y arranque con un clic (rama `feature/usuarios-sencillo`)

- Usuarios y Ajustes estaban demasiado recargados. Los dejamos en un término medio: una tabla clara de
  usuarios con botones de icono, y Ajustes en bloques (perfil con foto, datos, contraseña y sesión).
- Nuevo **`iniciar.bat`** / **`iniciar.sh`** / **`iniciar.py`**: con un doble clic se crea el entorno,
  se prepara la base de datos y arrancan la web y el simulador. Ctrl+C lo para todo.
- Subimos **`agronova.db`** con los datos de ejemplo para que la web funcione nada más clonar el
  repositorio. Los cambios que hace la app al usarla no se suben (ver `CONTRIBUTING.md`).

## 04/12/2026 · Gestión de sensores desde la web (rama `feature/sensores`)

- **Problema:** un campo nuevo dibujado en el mapa no podía tener sensores.
- El técnico o el administrador tiene un botón **«Sensores»** en el panel para ver, añadir y borrar
  los sensores del invernadero. Al añadir un sensor se elige el tipo y, si se quiere, un nombre. El
  identificador (t003, hs003...) y los límites típicos se ponen solos.
- Si un campo no tiene sensores, el panel lo dice y muestra el botón «Añadir sensor».
- API: alta, cambio de nombre y baja de sensores (solo técnico o administrador).
- El simulador vuelve a pedir la lista de sensores cada minuto, así que los nuevos reciben datos sin
  reiniciarlo, con el clima que toca según el tipo de campo.

## 04/12/2026 · Más cultivos y todas las fotos (rama `feature/mas-cultivos`)

- **Problema:** 9 cultivos salían sin foto, solo con el emoji. Unos no tenían foto libre en su
  artículo de Wikipedia; otros los habíamos descartado porque salía un mapa o la misma foto repetida.
- El script de fotos ahora busca directamente en Wikimedia Commons cuando Wikipedia no tiene una foto
  libre. Las que elegimos a mano quedan fijadas en `ARCHIVOS_ELEGIDOS`.
- **79 cultivos más** (de 194 a 273). Hay más subtropicales de la costa (café, atemoya, babaco,
  mangostán...), plantas de aquí como las collejas, las tagarninas, el esparto y el acebuche, flor
  cortada (lisianthus, paniculata, alstroemeria), aromáticas y setas.
- Revisamos todas las fotos nuevas a ojo y cambiamos las 10 que no valían.
- Las categorías del catálogo estaban muy pegadas: ahora tienen más separación, y en el móvil son
  algo más pequeñas para que no ocupen media pantalla.

## 04/12/2026 · Límites según el cultivo, riesgo de enfermedades y sin internet (rama `feature/riesgo-y-limites`)

- **Límites según el cultivo**: el panel propone los límites de alerta que convienen a lo plantado.
  Si hay varios cultivos (tomate cherry y albahaca en Carchuna), usa la parte en la que coinciden.
  El técnico los aplica a los sensores con un botón.
- **Riesgo de enfermedades**: nueva tarjeta con el riesgo de botritis, mildiu y oídio según las
  horas de humedad y temperatura de las últimas 24 h, con consejo y cultivos afectados.
- **Sin internet**: la tipografía ya va dentro del proyecto. Si no carga el satélite, el mapa
  muestra una cuadrícula y un aviso, y los campos siguen funcionando. Para la final es importante:
  no sabemos qué wifi habrá en la cooperativa.
- **Problema:** la gráfica de 24 h solo enseñaba los últimos 17 minutos, porque el simulador manda
  un dato cada 5 s y se pedían las 200 últimas lecturas. **Solución:** la base de datos agrupa las
  lecturas en tramos de 15 min.
- **Problema:** si el portátil estaba apagado, la gráfica tenía un hueco. **Solución:** el
  simulador rellena el tiempo que ha estado parado al arrancar.
- **Problema:** con `iniciar.bat`, el simulador se caía con la primera alerta, porque escribía «⚠»
  en un archivo con la codificación de Windows. **Solución:** el simulador escribe en UTF-8.
- Los valores agronómicos son orientativos: **pendiente que los revisen los compañeros de agraria**
  (`agronova/agronomia.py`).
- 12 pruebas nuevas (60 en total).


## 04/12/2026 · Alertas arriba y gráfica a todo el ancho (rama `feature/alertas-panel`)

- **Problema:** la gráfica compartía fila con las alertas y se estiraba hasta su altura, así que quedaba
  medio vacía. Además la franja verde casi no se veía, porque los límites caían fuera del eje.
- Las alertas pasan arriba del panel, a todo el ancho y en tarjetas una al lado de otra: es lo primero
  que hay que mirar. Si no hay ninguna, queda una franja fina de «Todo en orden». Las revisadas van en
  una línea pequeña.
- La gráfica ocupa toda la fila. El eje siempre incluye el mínimo y el máximo del sensor, que se marcan
  con una línea discontinua.

## 04/12/2026 · Más sensores (rama `feature/presentacion-v2`)

- Cinco tipos de sensor nuevos, que se pueden dar de alta desde el botón «Sensores»:
  - **CO₂** (ppm): en invierno, con el invernadero cerrado, baja de día y la planta crece menos.
  - **Temperatura del suelo**: el tomate quiere las raíces por encima de ~12 ºC.
  - **Conductividad eléctrica (CE)**: las sales del abonado. Sube cuando se seca el suelo, así
    que también avisa de un fallo de riego.
  - **Mojado de hoja**: no da alertas; hace más fino el riesgo de botritis y mildiu.
  - **Viento** en una estación exterior: con más de 45 km/h peligra el plástico.
- Los dos invernaderos de ejemplo los traen. Una base de datos antigua los recibe al arrancar,
  con su histórico, sin perder nada.
- El panel ordena las tarjetas (primero aire, suelo y luz) y caben 5 por fila en el ordenador.
- **Problema:** las alertas decían «Viento alta». **Solución:** cada tipo sabe si su nombre es
  masculino o femenino.
- Los límites de los sensores nuevos son orientativos: **pendiente de revisar con agraria**.
- 10 pruebas nuevas (70 en total).


## 04/12/2026 · Alertas más claras (rama `feature/alertas-esteticas`)

- Cada alerta enseña el valor en grande, con el mínimo o el máximo al lado y cuánto se pasa
  («49,2 % · Mínimo 50 % · 0,8 % por debajo»), y hace cuánto saltó («hace 9 h»).
- El consejo va en un bloque «Qué hacer» y el botón de revisada abajo, separado.
- Las alertas revisadas ya no ocupan media pantalla en el móvil: están en un botón «4 revisadas»
  que abre la lista.
- **Problema:** los mensajes guardados usan punto decimal («49.2 %»). **Solución:** el panel separa
  el mensaje en sus partes y las escribe con coma, sin tocar lo que ya hay en la base de datos.
- 5 pruebas nuevas (75 en total). Capturas de la presentación actualizadas (diapositivas 1, 6 y 10).

## 04/12/2026 · Histórico entre fechas y descarga en CSV (rama `feature/historico-fechas`)

- Era lo único de las sugerencias de las bases que no se podía hacer desde la web: la API ya
  aceptaba `?from=&to=`, pero el panel solo tenía 6 h, 24 h, 48 h y 7 días.
- Nueva opción **«Fechas»** en la gráfica, con «Desde» y «Hasta». Si están al revés, avisa.
- Botón **CSV**: descarga las lecturas de todos los sensores del campo en el periodo que se ve.
  También en la API: `GET /api/parcels/{id}/data.csv?from=&to=`.
- **Problema:** el periodo de un día incluía la lectura de las 00:00 del día siguiente. **Solución:**
  el periodo acaba a las 23:59:59.
- **Problema:** en el móvil no cabían los cinco botones del periodo. **Solución:** en pantallas
  pequeñas van en su propia fila y en tamaño pequeño.
- 7 pruebas nuevas (82 en total).

## 05/12/2026 · Cada usuario elige cuánto dura su sesión (rama `feature/duracion-sesion`)

- En **Ajustes** hay una tarjeta nueva, «Sesión», con la duración: 1 hora, 4 horas, 8 horas,
  12 horas, 1 día, 7 días o 30 días. Se guarda en el usuario (columna nueva `session_hours`, que
  se añade sola a las bases de datos antiguas) y dice cuándo caduca la sesión abierta.
- Vale para la web y para la API: el token de `POST /api/auth/login` dura lo elegido y hay una
  ruta nueva, `PUT /api/auth/session`, para cambiarlo.
- **Problema:** las 12 horas solo se aplicaban a los tokens de la API; en la web la sesión no
  caducaba nunca. **Solución:** al entrar se guarda la hora de caducidad y cada página y cada
  acción la comprueban. Si ha caducado, se cierra la sesión y la página de entrar lo avisa.
- 5 pruebas nuevas (87 en total).
