# 🌱 Agronova

**Web app para monitorizar en tiempo real los sensores de una parcela agrícola.**

Proyecto del equipo **Agronova** (EFA El Soto, Chauchina) para el
[II Reto Agrotech Startup 2026](https://agrotechstartup.com/).

El agricultor o técnico ve de un vistazo la temperatura, la humedad del suelo, la
humedad ambiente y la luminosidad de cada parcela. También ve la evolución de las
últimas horas y recibe una alerta cuando un valor se sale del rango configurado.

<p align="center">
  <img src="docs/img/panel.jpg" alt="Panel de Agronova en ordenador" width="70%">
  <img src="docs/img/panel-movil.jpg" alt="Panel de Agronova en móvil" width="22%">
</p>
<p align="center">
  <img src="docs/img/mapa.jpg" alt="Mapa interactivo de campos" width="70%">
</p>

## Funcionalidades

- 🔐 **Login con roles**: el *agricultor* consulta sus parcelas y marca alertas; el *técnico* además configura los umbrales de alerta de cada sensor.
- 🗺️ **Mapa interactivo de campos**: vista satélite, dibuja el contorno de cada campo con el ratón (o el dedo en el móvil). La superficie en hectáreas se calcula sola, y puedes editar el contorno o borrar el campo. Cada campo se colorea según su estado: verde si está bien, rojo si tiene alertas y gris si no tiene sensores.
- 📊 **Panel en tiempo real**: último valor de cada sensor, que se actualiza cada 5 segundos.
- 📈 **Histórico** por sensor (6 h, 24 h y 48 h) con gráfica.
- ⚠️ **Alertas** cuando un valor sale de los umbrales mínimo y máximo del sensor. Se pueden marcar como revisadas.
- 🌦️ **Datos realistas**: los sensores de demostración usan el **tiempo real** de Motril y de Chauchina, que llega de [Open-Meteo](https://open-meteo.com). Así se ve el clima subtropical de la costa frente a las heladas de la Vega.
- 🔌 **API REST** para que los sensores (o el simulador) envíen datos en JSON.
- 📱 **Diseño responsivo**: ordenador, tableta y móvil. Tiene modo claro y oscuro.

## Tecnologías

| Parte | Tecnología |
|---|---|
| Interfaz y lógica | Python 3.11+ con [Reflex](https://reflex.dev) |
| API REST | FastAPI, montada dentro de Reflex |
| Mapa | [Leaflet](https://leafletjs.com) + [Geoman](https://geoman.io) (libres), imágenes de satélite de Esri y mapa de OpenStreetMap |
| Base de datos | SQLite (un solo fichero, `agronova.db`) con SQLAlchemy |
| Pruebas | pytest |
| Control de versiones | git + GitHub |

## Instalación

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
python scripts/init_db.py      # crea agronova.db con 2 campos, 8 sensores y 48 h de datos REALES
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
| **`admin`** | **`admin`** | Técnico | Todo (cuenta principal para la demo) |
| `agricultor` | `agricultor123` | Agricultor | Ver el panel y marcar alertas como revisadas |
| `tecnico` | `tecnico123` | Técnico | Lo anterior y además cambiar los umbrales de los sensores |

> En una instalación real hay que cambiar estas contraseñas y definir la variable de
> entorno `AGRONOVA_SECRET` (clave con la que se firman los tokens de la API).

Para simular sensores enviando datos en directo, abre **otra terminal** con el entorno activado:

```bash
python scripts/simulador.py                     # datos reales de Open-Meteo, una lectura por sensor cada 5 s
python scripts/simulador.py --intervalo 2       # más rápido
python scripts/simulador.py --anomalias 0.05    # mete un 5 % de valores fuera de rango para ver alertas
python scripts/simulador.py --fuente inventada  # sin internet
```

#### De dónde salen los datos

No tenemos sensores físicos, así que los simulamos con datos **reales**:

1. El simulador pide a la API los campos y sus sensores, y calcula el centro de cada campo a partir
   de su contorno en el mapa.
2. Para esas coordenadas pide a [Open-Meteo](https://open-meteo.com) el tiempo actual, como mucho
   cada 10 minutos. Es gratis y no necesita clave.
3. Convierte cada dato a lo que mediría nuestro sensor y le añade el pequeño error de medida de un
   sensor real:

| Sensor | Dato de Open-Meteo | Conversión |
|---|---|---|
| Temperatura | `temperature_2m` | °C |
| Humedad ambiente | `relative_humidity_2m` | % |
| Humedad del suelo | `soil_moisture_9_to_27cm` (zona de raíces) | m³/m³ × 100 → % de agua en volumen |
| Luminosidad | `shortwave_radiation` | W/m² × 120 → lux |

Si el nombre del campo contiene «Invernadero», se aproxima el efecto del plástico:
**+6 °C de día y +3 °C de noche, +10 % de humedad, 65 % de la luz y +10 puntos de humedad de suelo**
(por el riego por goteo).

`init_db.py` hace lo mismo con los datos horarios de las últimas 48 h. Sin internet, o con
`--sin-internet`, usa valores inventados.

Una alerta se crea al empezar un episodio, por ejemplo cuando el invernadero baja de 8 °C. No se
vuelve a crear en cada lectura mientras siga pendiente de revisar.

Para empezar con la base de datos limpia: `python scripts/init_db.py --reset`

## API REST

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/auth/login` | Inicia sesión y devuelve un token |
| GET | `/api/parcels` | Lista de campos con contorno GeoJSON, superficie, nº de sensores y estado |
| POST | `/api/parcels` | Crea un campo a partir de su contorno 🔐 |
| PUT | `/api/parcels/{id}` | Cambia nombre, cultivo, ubicación o contorno 🔐 |
| DELETE | `/api/parcels/{id}` | Borra un campo sin sensores 🔐 |
| GET | `/api/parcels/{id}/sensors` | Sensores de una parcela |
| POST | `/api/sensors/{sensor_id}/data` | Envía una lectura de un sensor |
| GET | `/api/sensors/{sensor_id}/data?from=&to=&limit=` | Histórico de un sensor |
| GET | `/api/dashboard?parcel_id=` | Último valor de cada sensor y alertas pendientes |
| PUT | `/api/sensors/{sensor_id}/thresholds` | Cambia los umbrales 🔐 *solo técnico* |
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

## Sensores de ejemplo

| Id | Parcela | Tipo | Unidad | Rango OK |
|---|---|---|---|---|
| t001 / t002 | 1 / 2 | temperatura | ºC | 3–35 (aguacate) / 8–32 (tomate) |
| hs001 / hs002 | 1 / 2 | humedad_suelo | % vol. | 12–40 / 20–45 |
| ha001 / ha002 | 1 / 2 | humedad_ambiental | % | 20–95 / 40–95 (hongos) |
| l001 / l002 | 1 / 2 | luminosidad | lx | sin umbrales |

## Estructura del proyecto

```
agronova/
├── agronova.py     # Páginas e interfaz (componentes Reflex)
├── pages/mapa.py   # Página del mapa de campos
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
├── init_db.py      # Crea la BD con datos de ejemplo
├── simulador.py    # Simula sensores con datos reales de Open-Meteo y los envía a la API
├── meteo.py        # Cliente de Open-Meteo y conversión a valores de sensor
└── sensores.py     # Parcelas, sensores y generador de valores realistas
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

## Créditos de datos

Datos meteorológicos de [Open-Meteo.com](https://open-meteo.com/), con licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Licencia

Este programa es software libre: puedes redistribuirlo y/o modificarlo bajo los términos de la
[GNU General Public License](LICENSE) publicada por la Free Software Foundation, versión 3 o
(a tu elección) cualquier versión posterior.
