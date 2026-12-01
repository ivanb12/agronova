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

## 01/12/2026 · Datos realistas con Open-Meteo (rama `feature/open-meteo`)

- **Problema:** los datos inventados no se parecían al clima real. Salían 40 °C en Motril en
  diciembre (en noviembre real: 10–18 °C).
- Buscamos APIs: **Open-Meteo** (tiempo real, gratis y sin clave), **RIA** de la Junta (estaciones
  reales pero datos diarios) y **AEMET** (necesita clave). Elegimos Open-Meteo para el tiempo real.
- El histórico inicial y el simulador usan ya el tiempo real de Motril y de Chauchina, con un ajuste
  aproximado para el invernadero.
- Umbrales con criterio agronómico: aguacate de 3 a 35 °C, tomate de 8 a 32 °C, y humedad del suelo
  en % de agua en volumen.
- Las alertas ya no se repiten en cada lectura: una por episodio.
- 4 pruebas nuevas (conversión de unidades, invernadero, interpolación y alertas sin repetir).
