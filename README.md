<p align="center"><img src="docs/img/logo-original.png" alt="Agronova, soluciones agrícolas" width="420"></p>

# Agronova

**Web app para monitorizar en tiempo real los sensores de una parcela agrícola.**

Proyecto del equipo **Agronova** (EFA El Soto, Chauchina) para el
[II Reto Agrotech Startup 2026](https://agrotechstartup.com/).

El agricultor o técnico ve de un vistazo la temperatura, la humedad del suelo, la
humedad ambiente y la luminosidad de cada parcela. También ve la evolución de las
últimas horas y recibe una alerta cuando un valor se sale del rango configurado.

<p align="center">
  <img src="docs/img/usuarios.jpg" alt="Gestor de usuarios" width="100%">
</p>
<p align="center">
  <img src="docs/img/mapa.jpg" alt="Mapa interactivo de campos" width="100%">
</p>
<p align="center">
  <img src="docs/img/dark_gui.png" alt="Diseño oscuro de la web" width="100%">
</p>
<p align="center">
  <img src="docs/img/dark_gui2.png" alt="Diseño oscuro de la web 2" width="100%">
</p>
<p align="center">
  <img src="docs/img/login_phone.png" alt="Login en versión móvil" width="240">
</p>
<p align="center">
  <img src="docs/img/cultivos_phone.png" alt="Cultivos en versión móvil" width="240">
</p>
<p align="center">
  <img src="docs/img/alertas_phone.png" alt="Alertas en versión móvil" width="240">
</p>

## Funcionalidades

- 🔐 **Login con roles**: el *agricultor* consulta sus invernaderos y marca alertas; el *técnico* además configura los límites de alerta de cada sensor, y el *administrador* además gestiona los usuarios.
- 👥 **Gestor de usuarios** (solo administrador): crear usuarios, cambiar su rol y su contraseña, y borrarlos. Siempre queda al menos un administrador.
- ⚙️ **Ajustes de usuario**: cada persona cambia su nombre visible, su contraseña (pide la actual), su **foto de perfil** y **cuánto dura su sesión** (de 1 hora a 30 días; 12 h si no la cambia). La duración vale para la web y para los tokens de la API. La foto se recorta en cuadrado y pierde sus metadatos, como la ubicación GPS. Se guarda en `uploaded_files/`, que no se sube a git.
- 🌙 **Modo claro y modo oscuro**: sigue el del sistema y se puede cambiar con un botón.
- 🔔 **Alertas con consejo**: cada alerta explica qué ha pasado y qué conviene hacer. El histórico de ejemplo trae incidencias creíbles: fallo de la calefacción, ventanas atascadas, gotero obstruido y una noche con condensación.
- 🌱 **Catálogo de cultivos**: 273 cultivos en 18 categorías, con especial atención a los subtropicales de la Costa Tropical. Tiene buscador (sin importar las tildes) y filtros por categoría, y una foto real de Wikimedia Commons para cada uno guardadas en el proyecto, así que no hace falta internet. Si un cultivo no está, se **crea** con su foto. Créditos de las fotos en [docs/CREDITOS_IMAGENES.md](docs/CREDITOS_IMAGENES.md).
- 🪴 **Cultivos plantados en cada campo**: se eligen del catálogo con su fecha de siembra, variedad y notas, y el panel muestra cuántos días llevan plantados.
- 🏠 **Tipo de campo**: invernadero, túnel, malla o umbráculo, aire libre de regadío, aire libre de secano o vivero. El simulador lo tiene en cuenta: dentro del plástico hace más calor que fuera, la malla da sombra y en secano el suelo está más seco.
- 📡 **9 tipos de sensor**: temperatura, humedad ambiente, humedad del suelo y luz, y además:
  - **CO₂**: avisa cuando falta para la fotosíntesis (invernadero cerrado en invierno).
  - **Temperatura del suelo**: con el suelo frío las raíces absorben mal.
  - **Conductividad eléctrica (CE)**: las sales del abonado; sube cuando el suelo se seca o falla el riego.
  - **Mojado de hoja**: afina el riesgo de botritis y mildiu.
  - **Viento** en la estación exterior: aviso para cerrar ventanas y revisar el plástico.
- 📊 **Resumen de 24 h**: valor actual, mínimo, media y máximo de cada sensor.
- 🗺️ **Mapa interactivo de campos**: vista satélite, dibuja el contorno de cada campo con el ratón (o el dedo en el móvil). La superficie en hectáreas se calcula sola, y puedes editar el contorno o borrar el campo. Cada campo se colorea según su estado: verde si está bien, rojo si tiene alertas y gris si no tiene sensores.
- 📊 **Panel en tiempo real**: último valor de cada sensor, que se actualiza cada 5 segundos.
- 📈 **Histórico** por sensor con gráfica: 6 h, 24 h, 48 h, 7 días o **entre dos fechas** que elijas.
- ⬇️ **Descarga en CSV** de las lecturas de todos los sensores del campo en el periodo que estés viendo,
  lista para abrir en Excel o LibreOffice (punto y coma y coma decimal) y llevar al cuaderno de campo.
- 🌡️ **Datos de demostración creíbles y sin internet**: un modelo de clima propio simula los sensores **dentro de invernaderos** de la **Costa Tropical** (Carchuna, Motril) y de la **Vega de Granada** (Chauchina), con el efecto del plástico y el riego por goteo.
- ⚠️ **Alertas** cuando un valor sale de los umbrales mínimo y máximo del sensor. Se pueden marcar como revisadas.
- 🎯 **Límites según el cultivo**: al plantar un cultivo, el panel propone los límites de temperatura y humedad que le convienen (si hay varios cultivos, la parte en la que coinciden todos). El técnico los aplica a los sensores con un botón.
- 🍄 **Riesgo de enfermedades**: con las horas de humedad y temperatura de las últimas 24 h, el panel avisa del riesgo de **botritis**, **mildiu** y **oídio**, y dice a qué cultivos del campo afecta y qué hacer. Los valores son orientativos y están en [`agronova/agronomia.py`](agronova/agronomia.py).
- 🔌 **API REST** para que los sensores (o el simulador) envíen datos en JSON.
- 📱 **Diseño responsivo**: ordenador, tableta y móvil. Tiene modo claro y oscuro.
- 📴 **Funciona sin internet**: la tipografía y las fotos van dentro del proyecto. Solo la imagen de satélite del mapa necesita conexión; sin ella el mapa muestra una cuadrícula y un aviso, y los campos se siguen viendo y editando.

## Tecnologías

| Parte | Tecnología |
|---|---|
| Interfaz y lógica | Python 3.11+ con [Reflex](https://reflex.dev) |
| API REST | FastAPI, montada dentro de Reflex |
| Mapa | [Leaflet](https://leafletjs.com) + [Geoman](https://geoman.io) (libres), imágenes de satélite de Esri y mapa de OpenStreetMap (lo único que necesita internet) |
| Tipografía | [Plus Jakarta Sans](https://fonts.google.com/specimen/Plus+Jakarta+Sans), incluida en `assets/fonts/` (licencia OFL) |
| Base de datos | SQLite (un solo fichero, `agronova.db`) con SQLAlchemy |
| Pruebas | pytest |
| Control de versiones | git + GitHub |

## Arranque rápido

**Windows**: doble clic en **`iniciar.bat`**. **Linux o macOS**: `./iniciar.sh`.

El script lo hace todo:
1. La primera vez crea el entorno de Python e instala las dependencias (tarda unos minutos).
2. Si no existe la base de datos, la crea con los datos de ejemplo.
3. Arranca la web y el **simulador de sensores**, que guarda sus mensajes en `logs/simulador.log`.
4. Abre el navegador en <http://localhost:3000>. Entra con `admin` / `admin`.

Para pararlo todo, pulsa **Ctrl+C** en la ventana. Si Windows pregunta «¿Desea terminar el trabajo
por lotes?», responde `S`.

Opciones: `iniciar.bat --reset` regenera la base de datos de ejemplo, y `iniciar.bat --sin-simulador`
arranca sin datos simulados. Si ya tienes el entorno activado, también vale `python iniciar.py`.

## Instalación paso a paso

Requisitos: **Python 3.11 o superior** y git.

```bash
git clone https://github.com/ivanb12/agronova.git
cd agronova

python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux / macOS:
source .venv/bin/activate

pip install -r requirements.txt
# La base de datos de ejemplo (agronova.db) ya viene en el repositorio.
python scripts/init_db.py --reset   # opcional: la regenera con las fechas de hoy
```

## Ejecución

```bash
reflex run
```

- Web: <http://localhost:3000>
- API: <http://localhost:8000>. La documentación interactiva está en <http://localhost:8000/docs>.

### Mapa de campos

En la pestaña **Mapa** (<http://localhost:3000/mapa>):

1. Pulsa el botón de **polígono** (o de **rectángulo**) en la esquina superior izquierda del mapa.
2. Haz clic en cada esquina del campo y vuelve a pulsar el primer punto para cerrarlo.
3. Ponle nombre, cultivo y ubicación y pulsa **Guardar**. La superficie se calcula sola.
4. Para cambiar la forma de un campo, pulsa **Editar capas**, arrastra los vértices y pulsa **Finalizar**.

Con el botón de capas (arriba a la derecha) se cambia entre la vista **satélite** y el **mapa** de calles.
Un campo que tiene sensores no se puede borrar, para no perder sus datos por error.

### Usuarios de prueba

`init_db.py` crea estos usuarios para la demo:

| Usuario | Contraseña | Rol | Puede |
|---|---|---|---|
| **`admin`** | **`admin`** | Administrador | Todo, incluida la gestión de usuarios (cuenta principal para la demo) |
| `agricultor` | `agricultor123` | Agricultor | Ver el panel y marcar alertas como revisadas |
| `tecnico` | `tecnico123` | Técnico | Lo anterior y además cambiar los umbrales de los sensores |

> En una instalación real hay que cambiar estas contraseñas y definir la variable de
> entorno `AGRONOVA_SECRET` (clave con la que se firman los tokens de la API).

Para simular sensores enviando datos en directo, abre **otra terminal** con el entorno activado:

```bash
python scripts/simulador.py                     # una lectura por sensor cada 5 s
python scripts/simulador.py --intervalo 2       # más rápido
python scripts/simulador.py --anomalias 0.05    # mete un 5 % de valores fuera de rango para ver alertas
```

Si el simulador ha estado parado (por ejemplo, el portátil apagado por la noche), al arrancar
rellena ese hueco con una lectura cada 15 minutos, hasta 7 días. Así la gráfica de 24 h y el riesgo
de enfermedades siempre tienen datos. Para no rellenar: `--sin-rellenar`.

#### De dónde salen los datos (sin internet)

No tenemos sensores físicos, así que los datos son **ficticios pero creíbles**. Salen de un modelo
de clima propio ([`scripts/clima.py`](scripts/clima.py)) que se guarda en la base de datos SQLite
igual que si llegaran de sensores reales. El modelo funciona en tres pasos:

1. **Clima exterior de la zona**, según el mes y la hora:

   | | Costa Tropical (Carchuna, Motril) | Vega de Granada (Chauchina) |
   |---|---|---|
   | Diciembre | 9–18 °C, sin heladas | 2–13 °C, heladas y nieblas |
   | Julio | 21–29 °C | 17–34 °C |

   Cada día tiene su propio tiempo (más frío, más cálido, nublado...). El mismo día da siempre el
   mismo resultado, así que el histórico y el simulador en directo encajan.

2. **Dentro del invernadero**:
   - El plástico deja pasar el 68 % de la luz, y en verano el 45 % porque se blanquea con cal.
   - De día el sol calienta hasta +11 °C sobre el exterior. Por encima de 25 °C se abren las
     ventanas y la subida se frena.
   - De noche guarda +2/+2,5 °C.
   - En la Vega hay calefacción antiheladas a 3 °C.
   - Hay más humedad que fuera, porque el cultivo transpira.

3. **Riego por goteo**:
   - Carchuna (tomate cherry): todos los días a las 10:00 y a las 14:00.
   - Chauchina (lechuga): cada dos días a las 11:00.
   - La humedad del suelo sube con cada riego y luego baja poco a poco. Algún día falla el riego.

4. **Los otros sensores** salen de lo anterior:
   - **CO₂**: unas 420 ppm fuera. De noche las plantas respiran y sube (~550 ppm); de día lo gastan
     y baja, sobre todo con las ventanas cerradas (~320 ppm).
   - **Temperatura del suelo**: la media del aire del último día, con poca oscilación y retraso.
   - **Conductividad (CE)**: el abonado se da con el riego; al secarse el suelo las sales se
     concentran y la CE sube.
   - **Mojado de hoja**: la hoja se moja cuando la humedad pasa de ~88 %.
   - **Viento**: cada día tiene el suyo, más fuerte por la tarde; algún día hay temporal.

A cada valor se le suma el pequeño error de medida de un sensor real. Una zona nueva del mapa se
clasifica como costa si está por debajo de 36,85° de latitud y como Vega si está por encima.

Las alertas se crean una por episodio, no una por lectura. Por ejemplo, una noche en la que el
tomate baja de 10 °C genera una sola alerta.

Para empezar con la base de datos limpia: `python scripts/init_db.py --reset`

Si ya tenías una base de datos de una versión anterior, `python scripts/init_db.py` (o `iniciar.bat`)
añade los sensores de ejemplo nuevos a los dos invernaderos, con su histórico, sin borrar nada.

## API REST

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/auth/login` | Inicia sesión y devuelve un token (dura lo que el usuario eligió, 12 h por defecto) |
| PUT | `/api/auth/session` | Cambia cuánto dura tu sesión: `{"hours": 1, 4, 8, 12, 24, 168 o 720}` 🔐 |
| GET | `/api/parcels` | Lista de campos con contorno GeoJSON, superficie, nº de sensores y estado |
| POST | `/api/parcels` | Crea un campo a partir de su contorno 🔐 |
| PUT | `/api/parcels/{id}` | Cambia nombre, cultivo, ubicación o contorno 🔐 |
| DELETE | `/api/parcels/{id}` | Borra un campo sin sensores 🔐 |
| GET | `/api/parcels/{id}/sensors` | Sensores de una parcela |
| POST | `/api/parcels/{id}/sensors` | Da de alta un sensor (tipo y nombre; el id se genera solo) 🔐 *técnico* |
| PUT | `/api/sensors/{sensor_id}` | Cambia el nombre de un sensor 🔐 *técnico* |
| DELETE | `/api/sensors/{sensor_id}` | Borra un sensor con sus lecturas y alertas 🔐 *técnico* |
| POST | `/api/sensors/{sensor_id}/data` | Envía una lectura de un sensor |
| GET | `/api/sensors/{sensor_id}/data?from=&to=&limit=` | Histórico de un sensor |
| GET | `/api/parcels/{id}/data.csv?from=&to=` | Lecturas de todos los sensores del campo en CSV (por defecto, 7 días) |
| GET | `/api/dashboard?parcel_id=` | Último valor de cada sensor y alertas pendientes |
| PUT | `/api/sensors/{sensor_id}/thresholds` | Cambia los umbrales 🔐 *solo técnico* |
| GET | `/api/parcels/{id}/crop-limits` | Límites recomendados según los cultivos plantados |
| POST | `/api/parcels/{id}/crop-limits/apply` | Aplica esos límites a los sensores del campo 🔐 *solo técnico* |
| GET | `/api/parcels/{id}/disease-risk?hours=24` | Riesgo de botritis, mildiu y oídio |
| POST | `/api/alerts/{id}/ack` | Marca una alerta como revisada 🔐 |

🔐 = necesita la cabecera `Authorization: Bearer <token>`. Enviar y leer datos de sensores
no necesita token, porque los sensores no inician sesión.

### Iniciar sesión en la API

```bash
curl -X POST http://localhost:8000/api/auth/login   -H "Content-Type: application/json"   -d '{"username": "tecnico", "password": "tecnico123"}'
# -> {"token": "eyJzdWIi...", "token_type": "bearer", "username": "tecnico", "role": "tecnico", "expires_in": 43200}

curl -X PUT http://localhost:8000/api/sensors/t001/thresholds   -H "Authorization: Bearer <token>" -H "Content-Type: application/json"   -d '{"threshold_low": 5, "threshold_high": 35}'
```

### Enviar un dato

```bash
curl -X POST http://localhost:8000/api/sensors/t001/data \
  -H "Content-Type: application/json" \
  -d '{"sensor_id": "t001", "timestamp": "2026-12-01T12:34:56Z", "type": "temperatura", "value": 23.7, "unit": "ºC"}'
```

Solo `value` es obligatorio. Si no se envía `timestamp`, se usa la hora del servidor.
Respuesta (`201`):

```json
{
  "ok": true,
  "reading": {"sensor_id": "t001", "timestamp": "2026-12-01T12:34:56Z", "type": "temperatura", "value": 23.7, "unit": "ºC"},
  "alert": null
}
```

Si el valor se sale de los umbrales, `alert` trae `{"type": "HIGH" | "LOW", "message": "..."}`.

### Leer el histórico

```bash
curl "http://localhost:8000/api/sensors/t001/data?limit=3"
curl "http://localhost:8000/api/sensors/t001/data?from=2026-12-01T00:00:00Z&to=2026-12-01T23:59:59Z"
```

### Descargar las lecturas de un campo en CSV

```bash
curl -o lecturas.csv "http://localhost:8000/api/parcels/1/data.csv?from=2026-12-01T00:00:00Z&to=2026-12-03T23:59:59Z"
```

```text
fecha_hora_utc;fecha_hora_local;sensor;tipo;descripcion;valor;unidad
2026-12-01T00:00:00Z;01/12/2026 01:00:00;ce001;conductividad;Conductividad del suelo;2,82;dS/m
```

## Sensores de ejemplo

| Id | Parcela | Tipo | Unidad | Rango OK |
|---|---|---|---|---|
| t001 / t002 | 1 / 2 | temperatura | ºC | 10–32 (tomate) / 2–28 (lechuga) |
| hs001 / hs002 | 1 / 2 | humedad_suelo | % vol. | 20–40 / 18–40 |
| ha001 / ha002 | 1 / 2 | humedad_ambiental | % | 35–95 (> 95 %: riesgo de hongos) |
| l001 / l002 | 1 / 2 | luminosidad | lx | sin umbrales |

## Estructura del proyecto

```
agronova/
├── agronova.py     # Páginas e interfaz (componentes Reflex)
├── pages/mapa.py   # Página del mapa de campos
├── pages/usuarios.py  # Gestor de usuarios (administrador)
├── pages/ajustes.py   # Ajustes del propio usuario
├── components/
│   ├── mapa.py              # Componente Reflex que envuelve el mapa
│   └── mapa_parcelas.jsx    # Mapa en React + Leaflet + Geoman (dibujar y editar)
├── geo.py          # Validar polígonos y calcular superficie (ha)
├── state.py        # Estado de la interfaz: qué se muestra y cómo se actualiza
├── api.py          # API REST (FastAPI)
├── auth.py         # Usuarios, contraseñas cifradas, roles y tokens
├── services.py     # Lógica compartida: guardar lecturas, alertas, consultas
├── models.py       # Tablas de la base de datos
└── db.py           # Conexión a SQLite
scripts/
├── init_db.py      # Crea la BD con 7 días de datos de ejemplo
├── simulador.py    # Simula sensores enviando datos a la API en directo
├── clima.py        # Modelo de clima: costa/Vega, efecto invernadero y riego
└── sensores.py     # Invernaderos, sensores, umbrales y error de medida
tests/              # Pruebas con pytest
docs/               # Arquitectura y diario del proyecto
```

## Pruebas

```bash
pytest
```

Usan una base de datos temporal y no tocan `agronova.db`.

## Documentación

- [Arquitectura y decisiones técnicas](docs/ARQUITECTURA.md)
- [Diario de desarrollo](docs/DIARIO.md)
- [Cómo trabajamos con git](CONTRIBUTING.md)

## Equipo

Equipo **Agronova**, EFA El Soto (Chauchina, Granada).

## Licencia

Este programa es software libre: puedes redistribuirlo y/o modificarlo bajo los términos de la
[GNU General Public License](LICENSE) publicada por la Free Software Foundation, versión 3 o
(a tu elección) cualquier versión posterior.
