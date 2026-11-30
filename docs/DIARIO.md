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
- [ ] Login de usuarios (agricultor / técnico)
- [ ] Gestión de parcelas y sensores desde la web
- [ ] Contenido útil para el agricultor (ideas de los compañeros de agraria/forestal)
- [ ] Mejorar el diseño y preparar la presentación (16/12)
