# Arquitectura y decisiones técnicas

## Visión general

```
 Sensores reales / simulador.py
            │  POST /api/sensors/{id}/data  (JSON)
            ▼
 ┌──────────────────── Backend Reflex (puerto 8000) ────────────────────┐
 │  api.py (FastAPI)  ──►  services.py  ──►  SQLite (agronova.db)       │
 │                              ▲                                       │
 │  state.py (estado Reflex) ───┘   lee cada 5 s                        │
 └──────────────────────────────┬───────────────────────────────────────┘
                                │ WebSocket (Reflex)
                                ▼
                 Navegador (puerto 3000): panel responsivo
```

Hay **un solo proceso** (`reflex run`): el backend de Reflex sirve tanto el estado
de la interfaz como la API REST. La API se monta con `rx.App(api_transformer=api)`.

## Capas

| Fichero | Responsabilidad |
|---|---|
| `models.py` | Tablas: `users`, `parcels`, `sensors`, `sensor_data`, `alerts` (el esquema que sugieren las bases del reto, con un campo `crop` añadido en parcelas). |
| `db.py` | Motores de base de datos: uno asíncrono para la app y uno síncrono para los scripts. |
| `services.py` | Toda la lógica que lee o escribe datos: guardar lecturas, comprobar umbrales, histórico, último valor, alertas. |
| `auth.py` | Contraseñas cifradas, comprobación de usuario y tokens firmados para la API. |
| `api.py` | Endpoints REST. Son finos: validan el JSON y llaman a `services`. |
| `state.py` | Estado de la interfaz. También llama a `services`, nunca hace SQL directamente. |
| `agronova.py` | Componentes visuales: tarjetas, gráfica, alertas. |
| `pages/mapa.py` | Página del mapa: lista de campos y diálogos de crear, editar y borrar. |
| `components/mapa_parcelas.jsx` + `mapa.py` | Mapa en React. El `.py` lo envuelve para usarlo desde Python. |
| `geo.py` | Validación de polígonos GeoJSON y cálculo de superficie, sin librerías externas. |
| `agronomia.py` | Conocimiento agronómico: límites recomendados de cada cultivo y reglas de riesgo de enfermedades. No toca la base de datos. |

**Por qué así:** la API y la interfaz comparten `services.py`, así que la lógica
(por ejemplo, cuándo salta una alerta) está en un solo sitio. Además, el trabajo se
puede repartir en el equipo sin pisarse: una persona en `api.py`, otra en
`agronova.py` y `state.py`.

## Decisiones

- **SQLite**: un solo fichero, sin servidor que instalar. Es lo que recomienda el profesor y suficiente para el volumen de una demo. Si hiciera falta escalar, se cambiaría `db_url` en `rxconfig.py` (las bases permiten PostgreSQL o MySQL).
- **SQLAlchemy 2.0 asíncrono**: Reflex marca `rx.Model` y `rx.session()` como obsoletos desde la versión 0.9.2 y recomienda SQLAlchemy con `async_sessionmaker`. Las consultas asíncronas no bloquean la app mientras se lee la base de datos.
- **FastAPI dentro de Reflex**: no hace falta un segundo servidor. Además genera documentación automática en `/docs`.
- **Fechas en UTC**: se guardan en UTC sin zona horaria y se muestran en hora peninsular.
- **Alertas al recibir el dato**: al guardar cada lectura se comparan sus umbrales. Si se sale del rango, se crea la alerta en ese momento, venga el dato de la API o del simulador.
- **Tiempo real por sondeo**: la interfaz relee los datos cada 5 s (`rx.moment` con `interval`). Es simple y fiable. Un WebSocket propio (`/ws/parcels/{id}`, opcional en las bases) sería una mejora futura.
- **Formato JSON del reto**: el POST acepta exactamente el JSON de ejemplo de las bases (`sensor_id`, `timestamp`, `type`, `value`, `unit`). Solo `value` es obligatorio.

## Mapa de campos

- **Leaflet + Geoman** (software libre) en un componente React propio (`mapa_parcelas.jsx`). Reflex lo
  integra con `rx.NoSSRComponent`, porque Leaflet necesita el navegador, y con `rx.asset(..., shared=True)`.
  Las dependencias de npm se declaran en `lib_dependencies` y Reflex las instala solo.
- **Flujo**: el usuario dibuja → el mapa lanza `on_create(geometry)` → `MapState.on_draw` valida el polígono y
  abre el diálogo → `services.create_parcel` lo guarda. Editar vértices lanza `on_edit({id, geometry})`.
- **Formato**: cada contorno se guarda como **GeoJSON** (`parcels.geometry`), el estándar que usan todos los
  SIG (QGIS, Google Earth, SIGPAC...). Así se puede exportar o importar fácilmente.
- **Superficie**: se calcula en el servidor (`geo.area_ha`) con la fórmula del área sobre la esfera.
  El error es de menos del 1 % para el tamaño de una parcela.
- **Migración**: `db.upgrade_schema()` añade las columnas nuevas a una `agronova.db` antigua al arrancar,
  sin borrar datos.
- **Rendimiento**: el mapa solo vuelve a dibujar los campos cuando cambian de verdad (compara el JSON),
  para no interrumpir al usuario mientras edita.

## Datos de demostración (modelo de clima propio)

- **Requisito:** los datos de los sensores salen de nuestra propia base de datos SQLite y no
  dependen de ninguna API externa. La app funciona sin internet, también el día de la final.
- Probamos APIs meteorológicas (Open-Meteo, RIA de la Junta y AEMET), pero las descartamos: no
  queremos depender de internet, y además dan el tiempo **al aire libre**. Nuestros sensores están
  **dentro del invernadero**.
- `scripts/clima.py` modela tres cosas:
  1. El exterior por zona (costa o Vega), con temperaturas medias mensuales aproximadas y un
     tiempo distinto cada día, que sale de una semilla fija por fecha.
  2. El efecto del invernadero: luz que deja pasar el plástico, calentamiento solar con
     ventilación por encima de 25 °C, calor retenido de noche, calefacción antiheladas en la Vega
     y humedad por la transpiración del cultivo.
  3. El riego por goteo.
  4. Los sensores que dependen de los anteriores: CO₂ (respiración de noche, fotosíntesis de
     día, menos efecto con las ventanas abiertas), temperatura del suelo (media del aire del
     último día), conductividad (las sales se concentran al secarse el suelo), mojado de hoja
     (a partir de ~88 % de humedad) y viento exterior (uno por día, con algún temporal).
- El **mismo instante da siempre el mismo valor** (es determinista), así que el histórico de
  `init_db.py` y el simulador en directo encajan sin saltos. El error de medida se añade aparte
  (`sensores.con_ruido`).
- El simulador envía los datos por `POST /api/sensors/{id}/data`, igual que un sensor real.
  Cambiarlo por sensores físicos no obligaría a tocar nada de la app.
- **Alertas por episodio, con histéresis**: no se crea otra alerta si ya hay una pendiente. En el
  histórico, un episodio termina tras 1 hora seguida de valores normales.
- `tests/test_clima.py` comprueba que los datos son creíbles: en diciembre Motril no hiela, la
  Vega es más fría en invierno y más calurosa en verano, dentro hace más calor que fuera, el riego
  sube la humedad del suelo, etc.

## Tipos de sensor

- Están en `services.SENSOR_TYPES` (nombre, unidad, prefijo del id y límites por defecto). Para
  añadir uno hay que tocar también `state.py` (nombre corto, escala, color y orden de la
  tarjeta), el icono en `agronova.py`, el consejo de sus alertas (`services.ADVICE`) y el modelo
  de `clima.lecturas`. `tests/test_sensores_nuevos.py` comprueba que no falte nada.
- El **mojado de hoja** no tiene alertas propias: si el campo lo tiene, el riesgo de botritis y
  mildiu cuenta la hoja mojada como humedad de 90 % (`agronomia.humedad_efectiva`).
- `init_db.py` sin `--reset` da de alta en una base de datos antigua los sensores de ejemplo
  que falten, con 7 días de histórico. `iniciar.py` lo ejecuta siempre al arrancar.

## Diseño de la interfaz

- **Panel profesional claro**: barra lateral con el menú y los invernaderos (con un punto de
  color según su estado), tarjetas grandes por sensor, gráfica principal con la franja de valores
  correctos, alertas con consejos y un resumen de 24 h. En el móvil, la barra lateral pasa a ser
  una barra superior.
- **Un color por tipo de sensor**, igual en tarjetas, gráficas y tabla: temperatura en naranja,
  humedad ambiente en azul, suelo en verde y luz en ámbar. El rojo indica un valor alto y el azul
  uno bajo.
- Los colores y la tipografía (Plus Jakarta Sans) están definidos como variables en
  `assets/agronova.css`. La fuente va dentro del proyecto (`assets/fonts/`, licencia OFL) y no se
  pide a Google Fonts, así que la web se ve igual sin internet. El logo y los colores de marca salen del logo del equipo
  (`docs/img/logo-original.png`).
- Cuidado con los puntos de corte: las props de Radix (`columns`, `direction`) usan
  xs = 520 px, sm = 768 px y md = 1024 px. Las listas de estilo (`display=[...]`) usan los de
  Reflex (30em, 48em, 62em...).

## Cultivos y tipos de campo

- `agronova/catalogo.py` contiene el catálogo: 273 cultivos (nombre, categoría, emoji y nombre
  científico) y los 6 tipos de campo. `db.sync_catalog()` lo vuelca en la tabla `crops` al arrancar.
- **Tablas**:
  - `crops`: los cultivos del catálogo y los creados por los usuarios (`custom`, `created_by`).
  - `plantings`: qué hay plantado en cada campo, con fecha, variedad y notas.
  - `parcels.field_type`: el tipo de campo.
  - `parcels.crop`: se mantiene como texto, con la lista de lo plantado, para la API y el mapa.
- **Fotos**: `scripts/descargar_imagenes_cultivos.py` las descargó una vez de Wikimedia Commons.
  - Solo acepta licencias libres y comprueba que el artículo trata de una planta.
  - Recorta las fotos a 400 × 300 px y escribe los créditos en `docs/CREDITOS_IMAGENES.md`.
  - Si ningún artículo de Wikipedia tiene una foto libre, busca directamente en Commons.
  - Las revisamos a mano. Cuando la automática no vale (un mapa, fotos repetidas), elegimos otra
    y la dejamos fijada en `ARCHIVOS_ELEGIDOS`, así sale la misma si se vuelve a ejecutar.
  - Si falta la foto, se muestra el emoji.
  - Las fotos de los cultivos creados por los usuarios se guardan en `uploaded_files/crops`.
- El simulador lee el `field_type` de cada campo y `clima.lecturas()` cambia el modelo según el tipo:
  invernadero completo, túnel intermedio, malla con sombra, o aire libre con o sin riego.

## Límites según el cultivo y riesgo de enfermedades

- **`agronomia.py`** guarda el conocimiento agronómico separado del resto. Son valores
  **orientativos** para cultivo protegido en Granada; conviene que los revise el equipo de agraria.
- **Límites**: cada una de las 18 categorías del catálogo tiene un rango de temperatura, humedad
  ambiente y humedad del suelo, y los cultivos principales (tomate, pimiento, aguacate, mango...)
  tienen el suyo propio. Si en un campo hay varios cultivos, `combinar()` se queda con la parte en
  la que coinciden todos. Si no coinciden (setas y melón, por ejemplo), ese tipo se marca como
  conflicto y no se recomienda nada.
- El panel enseña la propuesta cuando los límites de los sensores no coinciden con ella. Solo el
  técnico la aplica (`services.apply_crop_limits`), igual que los umbrales a mano.
- **Riesgo de enfermedades**: se cuentan las horas de las últimas 24 h con las condiciones que
  favorecen cada hongo, usando la temperatura y la humedad ambiente del campo en tramos de 15 min:

  | Enfermedad | Condiciones | Riesgo medio | Riesgo alto |
  |---|---|---|---|
  | Botritis | HR ≥ 90 % y 15–25 °C | 3 h | 6 h |
  | Mildiu | HR ≥ 90 % y 10–22 °C | 4 h | 8 h |
  | Oídio | 20–30 °C y HR 50–80 % | 8 h | 14 h |

  Cada resultado dice a qué cultivos del campo afecta y qué conviene hacer. Primero va el riesgo
  más alto.
- **Series por tramos** (`services.series`): el simulador envía una lectura cada 5 s, así que pedir
  "las últimas N lecturas" solo cubría unos minutos. Ahora la base de datos agrupa las lecturas en
  tramos (15 min para 24 h; para 7 días, tramos más largos) y devuelve la media de cada uno. Las
  gráficas, los mínimos y el riesgo cubren siempre el periodo completo.
- **Huecos del simulador**: si ha estado parado, al arrancar rellena el hueco con el mismo modelo
  de clima (una lectura cada 15 min, máximo 7 días).

## Sin internet

- Todo lo necesario va dentro del proyecto: código, base de datos, fotos de los cultivos y
  tipografía. Lo único que se descarga son las teselas del mapa (satélite de Esri y OpenStreetMap).
- Si las teselas fallan (3 errores seguidos) o el navegador pierde la conexión, el mapa pone una
  cuadrícula de fondo y un aviso. Los contornos de los campos se siguen viendo y editando.

## Seguridad y roles

- **Contraseñas**: nunca se guardan en claro. Se guardan cifradas con PBKDF2-SHA256, 200 000 iteraciones y una sal distinta para cada usuario, usando solo la librería estándar `hashlib`. La comprobación usa `hmac.compare_digest` para no dar pistas por el tiempo de respuesta.
- **Web**: la sesión vive en el estado de Reflex (`AuthState`). Las páginas privadas heredan de él y redirigen a `/login` si no hay sesión o si ha caducado (cada evento lo comprueba con `_session_ok()` y, si ha caducado, la cierra y avisa en la página de entrar). Los permisos se comprueban también en el servidor dentro de cada evento: ocultar un botón no basta.
- **API**: `POST /api/auth/login` devuelve un token firmado con HMAC-SHA256 que caduca cuando el usuario eligió en Ajustes (1 h, 4 h, 8 h, 12 h, 1 día, 7 días o 30 días; 12 h por defecto). Se cambia también con `PUT /api/auth/session`. Las acciones que cambian datos (marcar alertas, umbrales) lo exigen. Recibir datos de sensores es abierto para que cualquier dispositivo pueda enviar. Una mejora sería una clave por sensor.
- **Roles**: `agricultor` (consulta y marca alertas), `tecnico` (además configura umbrales) y
  `admin` (además gestiona usuarios). Los permisos se comprueban en el servidor: el gestor de
  usuarios redirige a quien no es administrador y cada acción vuelve a comprobar el rol.
- **Usuarios**: los nombres son de 3 a 30 caracteres en minúscula y las contraseñas tienen al
  menos 6. Cambiar la contraseña propia exige la actual. No se puede borrar ni degradar al último
  administrador, ni borrarse a uno mismo.

- **Histórico entre fechas**: las fechas del selector son días completos en hora peninsular
  (de 00:00 a 23:59:59) y se pasan a UTC, que es como se guarda todo. La gráfica agrupa las lecturas
  en unos 300 tramos sea cual sea el periodo, para que un mes no cargue miles de puntos.
- **CSV**: separado por punto y coma, con coma decimal y con BOM, que es lo que necesita el Excel en
  español para abrirlo bien con un doble clic. Lleva la hora en UTC (la del reto) y en hora local.
  Como mucho 100.000 lecturas por descarga.

## Mejoras previstas

- Asignar parcelas a cada agricultor (que cada uno vea solo las suyas).
- Clave de API por sensor para el envío de datos.
- Colocar los sensores en el mapa, dentro de su campo.
- Importar contornos desde SIGPAC o desde un fichero GeoJSON/KML.
- Más recomendaciones agronómicas (por ejemplo, riego cuando baja la humedad del suelo) y un
  cuaderno de campo con los tratamientos.
