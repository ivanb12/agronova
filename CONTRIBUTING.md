# Cómo trabajamos con git

Las bases del reto valoran los **commits frecuentes**, las **ramas por funcionalidad** y los
**pull requests**. Este es nuestro flujo:

## 1. Antes de empezar, actualiza `main`

```bash
git checkout main
git pull
```

## 2. Crea una rama para lo que vas a hacer

```bash
git checkout -b feature/login        # nueva funcionalidad
git checkout -b fix/grafica-movil    # arreglo
git checkout -b docs/readme          # documentación
```

## 3. Haz commits pequeños y con mensajes claros

```bash
git add agronova/state.py
git commit -m "Añade filtro por fechas al histórico"
```

- Un commit = un cambio con sentido.
- Los mensajes van en español y en imperativo: "Añade…", "Corrige…", "Mejora…".
- **No subas** `.venv`, `.web` ni `logs/`: ya están en `.gitignore`.
- `agronova.db` **sí está en el repositorio**, con los datos de ejemplo. Al usar la web cambia sola
  (llegan lecturas del simulador, se marcan alertas...). **No hagas commit de esos cambios**:
  antes de `git add`, descártalos con `git restore agronova.db`. Si quieres subir unos datos de
  ejemplo nuevos, genera la base de datos limpia con `python scripts/init_db.py --reset` y súbela en
  un commit aparte.

## 4. Sube tu rama y abre un Pull Request

```bash
git push -u origin feature/login
```

En GitHub pulsa **"Compare & pull request"**, explica qué has hecho y pide a un compañero
que lo revise. Cuando esté aprobado, se hace *merge* a `main`.

## 5. Antes de pedir revisión

```bash
pytest          # las pruebas pasan
reflex run      # la app arranca y lo nuevo funciona
```

## Reparto del trabajo

| Área | Ficheros |
|---|---|
| Interfaz (lo que ve el usuario) | `agronova/agronova.py`, `agronova/state.py` |
| Recepción de datos (API y BD) | `agronova/api.py`, `agronova/services.py`, `agronova/models.py` |
| Datos de prueba | `scripts/` |
| Documentación | `README.md`, `docs/` |
