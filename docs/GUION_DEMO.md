# Guion de la demo en directo

Final del II Reto Agrotech Startup, 16 de diciembre de 2026, en la Cooperativa Granada La Palma (Carchuna, Motril).
La presentación dura unos 5 minutos y la demo unos 4.

## Antes de salir al escenario

- [ ] Portátil cargado y con el cargador a mano.
- [ ] Ejecutar `iniciar.bat` (o `./iniciar.sh`) **al menos 5 minutos antes**. Así el simulador habrá metido lecturas recientes.
- [ ] Iniciar sesión una vez y dejar abierta la pestaña del panel.
- [ ] Comprobar la conexión a internet del recinto. Solo la foto de satélite del mapa la necesita.
- [ ] Llevar el móvil en la misma red Wi‑Fi si se quiere enseñar la web en el teléfono.
- [ ] Tener abierta la presentación en otra pestaña.

Usuarios de prueba (los mismos que en el README):

| Usuario | Rol | Para qué |
| --- | --- | --- |
| `admin` | Administrador | La demo entera |
| `tecnico` | Técnico | Enseñar que cambia límites y sensores |
| `agricultor` | Agricultor | Enseñar que solo ve sus campos |

## Pasos

| Min | Qué hacemos | Qué contamos |
| --- | --- | --- |
| 0:00 | Entrar como `admin`. | Cada persona tiene su usuario y su rol. |
| 0:30 | Panel del **Invernadero Carchuna**: señalar las 4 tarjetas y la flecha de tendencia. Cambiar la gráfica de 24 h a 7 d. Bajar a **Riesgo de enfermedades**. | Lecturas cada pocos minutos y cómo han ido los últimos días. Con la humedad y la temperatura calcula el riesgo de botritis, mildiu y oídio. |
| 1:15 | Abrir la alerta de humedad. Leer la causa y el consejo. Pulsar **Marcar como revisada**. | No solo da un número: explica por qué pasa y qué hacer. Un aviso por episodio, sin saturar. |
| 1:45 | En la barra lateral pasar al **Invernadero El Soto** (Vega de Granada). | La vega es más fría que la costa; el simulador lo tiene en cuenta. |
| 2:15 | **Mapa de campos**: botón de polígono, cuatro clics y volver al primer punto. Poner nombre, elegir *Aire libre de regadío* y guardar. | La superficie en hectáreas sale sola. |
| 3:00 | **Ver panel** del campo nuevo → **Añadir cultivo**, buscar «tomate». Después **Sensores** → añadir uno de temperatura. Pulsar **Aplicar a los sensores**. | Catálogo de 273 cultivos con foto. El sensor queda listo para enviar datos a la API, y con un botón se le ponen los límites que necesita el tomate. |
| 3:30 | Pulsar **Modo oscuro**. Si da tiempo, abrir la web en el móvil o estrechar la ventana. | Pensada para usarla en la finca. |
| 4:00 | Volver a la presentación (diapositiva de cierre). | — |

Si sobra tiempo, borrar el campo de prueba desde el mapa (icono de papelera).

## Plan B

- **Sin internet:** la app funciona igual; la letra y las fotos van dentro del proyecto. El mapa sale con una cuadrícula y un aviso en vez del satélite, pero se puede dibujar igual. Si queremos enseñar el satélite, usar la diapositiva 6 de la presentación.
- **La web no responde:** cerrar la ventana de `iniciar.bat` con Ctrl+C y volver a lanzarlo.
- **No hay alertas sin revisar:** el panel de El Soto o el historial de *Revisadas recientemente* sirven para explicar cómo son.

## Preguntas que nos pueden hacer

- **¿Los datos son reales?** Vienen de un simulador con un modelo del clima de Motril y de Chauchina, del efecto del plástico y del riego. La API ya acepta lecturas de sensores reales por HTTP (`POST /api/sensors/{id}/data`).
- **¿Cuánto costaría?** Es software libre (GPL v3). El coste estaría en los sensores y en un servidor pequeño.
- **¿Qué haríais después?** Conectar sensores reales, avisos por WhatsApp o correo y recomendaciones de riego.
