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

## Seguridad y roles

- **Contraseñas**: nunca se guardan en claro. Se guardan cifradas con PBKDF2-SHA256, 200 000 iteraciones y una sal distinta para cada usuario, usando solo la librería estándar `hashlib`. La comprobación usa `hmac.compare_digest` para no dar pistas por el tiempo de respuesta.
- **Web**: la sesión vive en el estado de Reflex (`AuthState`). Las páginas privadas heredan de él y redirigen a `/login` si no hay sesión. Los permisos se comprueban también en el servidor dentro de cada evento: ocultar un botón no basta.
- **API**: `POST /api/auth/login` devuelve un token firmado con HMAC-SHA256 que caduca a las 12 h. Las acciones que cambian datos (marcar alertas, umbrales) lo exigen. Recibir datos de sensores es abierto para que cualquier dispositivo pueda enviar. Una mejora sería una clave por sensor.
- **Roles**: `agricultor` (consulta y marca alertas) y `tecnico` (además configura umbrales).

## Mejoras previstas

- Asignar parcelas a cada agricultor (que cada uno vea solo las suyas).
- Clave de API por sensor para el envío de datos.
- Alta, edición y borrado de parcelas y sensores desde la web.
- Selector de fechas libre para el histórico.
- Recomendaciones agronómicas según los datos (por ejemplo, riego cuando baja la humedad del suelo).
