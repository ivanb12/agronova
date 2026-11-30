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
- **No subas** `agronova.db`, `.venv` ni `.web`: ya están en `.gitignore`.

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
