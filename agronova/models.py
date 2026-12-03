# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Tablas de la base de datos (siguen el esquema sugerido en las bases del reto)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Clase base de todas las tablas."""


class User(Base):
    """Usuario de la aplicación (agricultor, técnico o administrador)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="agricultor")  # agricultor|tecnico|admin
    full_name: Mapped[str | None] = mapped_column(String(100), nullable=True)  # nombre visible
    avatar: Mapped[str | None] = mapped_column(String(100), nullable=True)  # foto de perfil


class Parcel(Base):
    """Parcela de un cliente donde están instalados los sensores."""

    __tablename__ = "parcels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    location: Mapped[str] = mapped_column(String(200), default="")
    crop: Mapped[str] = mapped_column(String(100), default="")  # cultivo (aguacate, tomate...)
    # Contorno del campo dibujado en el mapa (polígono GeoJSON en texto) y su superficie
    geometry: Mapped[str | None] = mapped_column(Text, nullable=True)
    area_ha: Mapped[float | None] = mapped_column(Float, nullable=True)

    sensors: Mapped[list[Sensor]] = relationship(back_populates="parcel")


class Sensor(Base):
    """Sensor físico o simulado. El id es un texto corto, p. ej. "t001"."""

    __tablename__ = "sensors"

    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    parcel_id: Mapped[int] = mapped_column(ForeignKey("parcels.id"))
    type: Mapped[str] = mapped_column(String(30))  # temperatura, humedad_suelo, luminosidad...
    unit: Mapped[str] = mapped_column(String(10))
    description: Mapped[str] = mapped_column(String(200), default="")
    # Umbrales para generar alertas. None = sin umbral.
    threshold_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    threshold_high: Mapped[float | None] = mapped_column(Float, nullable=True)

    parcel: Mapped[Parcel] = relationship(back_populates="sensors")


class SensorData(Base):
    """Una lectura de un sensor."""

    __tablename__ = "sensor_data"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sensor_id: Mapped[str] = mapped_column(ForeignKey("sensors.id"), index=True)
    # Siempre en UTC.
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)
    value: Mapped[float] = mapped_column(Float)
    raw: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON original recibido


class Alert(Base):
    """Alerta generada cuando una lectura se sale de los umbrales del sensor."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sensor_id: Mapped[str] = mapped_column(ForeignKey("sensors.id"), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime)
    type: Mapped[str] = mapped_column(String(10))  # LOW | HIGH
    message: Mapped[str] = mapped_column(String(300))
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
