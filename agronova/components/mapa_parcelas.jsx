// SPDX-License-Identifier: GPL-3.0-or-later
// Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
//
// Mapa interactivo de campos (React + Leaflet + Geoman).
// Se usa desde Python con el componente MapaParcelas (agronova/components/mapa.py).
//
// Props que recibe desde Reflex:
//   parcels    lista de {id, name, crop, area_ha, status, geometry (GeoJSON)}
//   selectedId id del campo seleccionado (se resalta y el mapa se centra en él)
//   canEdit    si true, muestra las herramientas para dibujar y editar
// Eventos que envía a Reflex:
//   onCreate(geometry)        al terminar de dibujar un campo nuevo
//   onSelect(id)              al hacer clic en un campo
//   onEdit({id, geometry})    al terminar de mover vértices de un campo

import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "@geoman-io/leaflet-geoman-free";
import "@geoman-io/leaflet-geoman-free/dist/leaflet-geoman.css";

const COLORS = {
  ok: "#46a758",
  alerta: "#e5484d",
  sin_sensores: "#8b8d98",
};

// Centro inicial: provincia de Granada
const START = { center: [37.0, -3.6], zoom: 9 };
// Por debajo de este zoom se muestran puntos en vez de solo los contornos
const MARKERS_MAX_ZOOM = 14;

// Medimos el trazo en la misma proyección y escala que ve el usuario.
function tieneAnchuraVisible(map, geometry) {
  const puntos = geometry.coordinates[0].map(([lon, lat]) => map.project([lat, lon]));
  const primero = puntos[0];
  const masLejano = (origen) => puntos.reduce((mejor, punto) =>
    punto.distanceTo(origen) > mejor.distanceTo(origen) ? punto : mejor, origen);
  const a = masLejano(primero);
  const b = masLejano(a);
  const largo = a.distanceTo(b);
  if (!largo) return false;

  // Un trazo que cabe en una franja de 3 píxeles tiene el grosor de la propia línea.
  const distancias = puntos.map(p =>
    ((b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x)) / largo);
  let min = 0, max = 0;
  for (const distancia of distancias) {
    min = Math.min(min, distancia);
    max = Math.max(max, distancia);
  }
  return max - min > 3 + 1e-7;
}

function validarDibujo(map, geometry, centro) {
  if (tieneAnchuraVisible(map, geometry)) return true;
  L.popup().setLatLng(centro)
    .setContent("El contorno debe encerrar una superficie. Acerca el mapa para dibujar parcelas estrechas.")
    .openOn(map);
  return false;
}

function escapeHtml(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

export function MapaParcelas({
  parcels = [],
  selectedId = 0,
  canEdit = false,
  height = "520px",
  onCreate,
  onSelect,
  onEdit,
  preview = {},
  onResolve,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const groupRef = useRef(null);
  const markersRef = useRef(null);
  const layersById = useRef({});
  const fittedRef = useRef(false);
  // Guardamos los callbacks en una ref para que los listeners de Leaflet usen siempre los últimos
  const callbacks = useRef({});
  callbacks.current = { onCreate, onSelect, onEdit };

  // 1) Crear el mapa una sola vez
  useEffect(() => {
    const map = L.map(containerRef.current, { ...START, zoomControl: true });

    const satelite = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      { maxZoom: 19, attribution: "Imágenes &copy; Esri" },
    );
    const callejero = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: "&copy; OpenStreetMap",
    });
    satelite.addTo(map);
    L.control.layers({ "Satélite": satelite, "Mapa": callejero }, {}, { position: "topright" }).addTo(map);
    L.control.scale({ imperial: false }).addTo(map);

    // Sin internet el fondo (satélite o callejero) no carga. En vez de dejar el mapa gris,
    // mostramos una cuadrícula y un aviso: los campos se siguen viendo, creando y editando.
    const aviso = L.control({ position: "bottomleft" });
    aviso.onAdd = () => {
      const div = L.DomUtil.create("div", "nv-mapa-aviso");
      div.innerHTML = "<b>Sin conexión</b>: no se puede cargar el fondo del mapa. "
        + "Los campos siguen funcionando.";
      return div;
    };
    let fallos = 0;
    let sinRed = false;
    const ponerSinRed = (valor) => {
      if (valor === sinRed) return;
      sinRed = valor;
      containerRef.current?.classList.toggle("nv-mapa-sin-red", valor);
      if (valor) aviso.addTo(map);
      else aviso.remove();
    };
    for (const capa of [satelite, callejero]) {
      capa.on("tileerror", () => { fallos += 1; if (fallos >= 3) ponerSinRed(true); });
      capa.on("tileload", () => { fallos = 0; ponerSinRed(false); });
    }
    const alPerderRed = () => ponerSinRed(true);
    window.addEventListener("offline", alPerderRed);
    if (navigator.onLine === false) ponerSinRed(true);

    groupRef.current = L.featureGroup().addTo(map);
    // Puntos en el centro de cada campo: solo se ven con el mapa alejado,
    // porque a esa escala los polígonos son demasiado pequeños.
    markersRef.current = L.layerGroup();
    const toggleMarkers = () => {
      if (map.getZoom() < MARKERS_MAX_ZOOM) markersRef.current.addTo(map);
      else markersRef.current.remove();
    };
    map.on("zoomend", toggleMarkers);
    toggleMarkers();

    map.pm.setLang("es");
    map.pm.setGlobalOptions({
      allowSelfIntersection: false,
      pathOptions: { color: "#ffd60a", weight: 3 },
    });

    // Campo nuevo dibujado: se lo pasamos a Python y quitamos la capa temporal
    map.on("pm:create", (e) => {
      const geometry = e.layer.toGeoJSON(false).geometry;
      map.removeLayer(e.layer);
      if (validarDibujo(map, geometry, e.layer.getBounds().getCenter())) {
        callbacks.current.onCreate?.(geometry);
      }
    });

    mapRef.current = map;    // En layouts flex el tamaño real llega un poco después
    const timer = setTimeout(() => map.invalidateSize(), 250);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("offline", alPerderRed);
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // 2) Herramientas de dibujo solo si el usuario puede editar
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.pm.removeControls();
    if (canEdit && !preview.token) {
      map.pm.addControls({
        position: "topleft",
        drawPolygon: true,
        drawRectangle: true,
        drawMarker: false,
        drawCircleMarker: false,
        drawPolyline: false,
        drawCircle: false,
        drawText: false,
        editMode: true,
        dragMode: false,
        cutPolygon: false,
        removalMode: false,
        rotateMode: false,
      });
    }
  }, [canEdit, preview.token]);

  // 3) Dibujar los campos (solo cuando cambian de verdad, para no cortar una edición)
  const parcelsKey = JSON.stringify(parcels);
  useEffect(() => {
    const map = mapRef.current;
    const group = groupRef.current;
    if (!map || !group) return;
    group.clearLayers();
    markersRef.current.clearLayers();
    layersById.current = {};

    parcels.forEach((p) => {
      if (!p.geometry) return;
      const color = COLORS[p.status] ?? COLORS.ok;
      L.geoJSON(p.geometry).eachLayer((layer) => {
        layer.setStyle({ color, weight: 2, fillColor: color, fillOpacity: 0.3 });
        layer.bindTooltip(
          `<b>${escapeHtml(p.name)}</b><br>${escapeHtml(p.crop || "Sin cultivo")}` +
            (p.area_ha != null ? ` · ${p.area_ha} ha` : ""),
          { sticky: true },
        );
        layer.on("click", () => callbacks.current.onSelect?.(p.id));
        // pm:update se lanza al terminar de editar el contorno
        layer.on("pm:update", (e) => {
          const geometry = e.layer.toGeoJSON(false).geometry;
          const centro = e.layer.getBounds().getCenter();
          // Mostrar el contorno guardado hasta que el servidor acepte la edición.
          layer.setLatLngs(L.GeoJSON.coordsToLatLngs(p.geometry.coordinates, 1));
          if (validarDibujo(map, geometry, centro)) {
            callbacks.current.onEdit?.({ id: p.id, geometry });
          }
        });
        layer.agronovaColor = color; // color normal, para restaurarlo al deseleccionar
        group.addLayer(layer);
        layersById.current[p.id] = layer;

        const marker = L.circleMarker(layer.getBounds().getCenter(), {
          radius: 8, color: "#ffffff", weight: 2, fillColor: color, fillOpacity: 1,
        });
        marker.bindTooltip(escapeHtml(p.name), { direction: "top", offset: [0, -8] });
        marker.on("click", () => callbacks.current.onSelect?.(p.id));
        markersRef.current.addLayer(marker);
      });
    });

    // La primera vez, encuadrar todos los campos
    if (!fittedRef.current && group.getLayers().length > 0) {
      map.fitBounds(group.getBounds(), { padding: [30, 30], maxZoom: 17 });
      fittedRef.current = true;
    }
  }, [parcelsKey]);

  // 4) Resaltar y centrar el campo seleccionado
  useEffect(() => {
    const map = mapRef.current;
    Object.entries(layersById.current).forEach(([id, layer]) => {
      const selected = Number(id) === selectedId;
      layer.setStyle({
        color: selected ? "#ffd60a" : layer.agronovaColor,
        weight: selected ? 4 : 2,
      });
      if (selected && map) {
        layer.bringToFront();
        map.flyToBounds(layer.getBounds(), { padding: [40, 40], maxZoom: 17, duration: 0.6 });
      }
    });
  }, [selectedId, parcelsKey]);

  // La geometría propuesta solo se usa para la comparación.
  useEffect(() => {
    const map = mapRef.current;
    const saved = layersById.current[preview.id];
    if (!map || !saved || !preview.token) return;
    const previousStyle = { ...saved.options };
    saved.setStyle({ color: "#374151", weight: 4, dashArray: "7 6", fillOpacity: 0 });
    const proposed = L.geoJSON(preview.after, {
      interactive: false, pmIgnore: true, snapIgnore: true,
      style: { color: "#ffd60a", weight: 4, fillOpacity: 0.15 },
    }).addTo(map);
    saved.bringToFront();
    map.stop().fitBounds(L.latLngBounds([saved.getBounds(), proposed.getBounds()]), {
      padding: [24, 24], maxZoom: 19, animate: false,
    });
    return () => {
      proposed.remove();
      saved.setStyle({ ...previousStyle, dashArray: previousStyle.dashArray || null });
    };
  }, [preview.token, parcelsKey, selectedId]);

  const formatArea = area => area == null ? "—" : area.toLocaleString("es-ES", {
    minimumFractionDigits: 2, maximumFractionDigits: 2,
  }) + " ha";
  return (
    <div>
      <div
        ref={containerRef}
        style={{ width: "100%", height, borderRadius: "12px", overflow: "hidden", zIndex: 0 }}
      />
      {preview.token && (
        <section className="nv-contorno-preview" aria-label="Vista previa del contorno" aria-live="polite">
          <strong>{preview.name}</strong>
          <span><i className="nv-contorno-antes" />Antes: {formatArea(preview.oldArea)}</span>
          <span><i className="nv-contorno-ahora" />Ahora: {formatArea(preview.newArea)}</span>
          <button type="button" onClick={() => onResolve(preview.token, false)}>Cancelar</button>
          <button type="button" onClick={() => onResolve(preview.token, true)}>Guardar</button>
        </section>
      )}
    </div>
  );
}
