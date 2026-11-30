"""Configuración de Reflex para Agronova."""

import reflex as rx

config = rx.Config(
    app_name="agronova",
    # Base de datos SQLite: todo en un único fichero (agronova.db).
    # db_url lo usan los scripts y los comandos `reflex db`;
    # async_db_url lo usa la aplicación (consultas sin bloquear).
    db_url="sqlite:///agronova.db",
    async_db_url="sqlite+aiosqlite:///agronova.db",
    plugins=[
        rx.plugins.SitemapPlugin(),
        rx.plugins.RadixThemesPlugin(theme=rx.theme(accent_color="grass", radius="large")),
    ],
)
