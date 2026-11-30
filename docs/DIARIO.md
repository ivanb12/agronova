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
- [ ] Gestión de parcelas y sensores desde la web
- [ ] Contenido útil para el agricultor (ideas de los compañeros de agraria/forestal)
- [ ] Mejorar el diseño y preparar la presentación (16/12)

## 30/11/2026 · Login y roles (rama `feature/login`)

- Página de login. El panel ya no se ve sin iniciar sesión.
- Contraseñas cifradas con PBKDF2 y dos usuarios de prueba: `agricultor` y `tecnico`.
- El técnico puede cambiar los umbrales de alerta desde el panel. El agricultor no ve esa opción y, aunque lo intentara, el servidor no le deja.
- API: `POST /api/auth/login` devuelve un token. Marcar alertas y cambiar umbrales lo exigen.
- 5 pruebas nuevas: login, cifrado, token manipulado y permisos por rol.
- Es el primer cambio que hacemos con rama + pull request, como piden las bases.
