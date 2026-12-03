"""Servicios de limpieza, entrenamiento K-Means, métricas de laboratorio e inferencia logística."""

import json
import math
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# Límites geográficos operativos del área metropolitana de Nueva York.
NYC_LATITUDE = (40.4, 41.1)
NYC_LONGITUDE = (-74.4, -73.5)

# Variables de entrada (X) estrictamente numéricas y sin etiquetas previas.
FEATURES = ["latitude", "longitude", "franja_horaria"]

# Lista blanca de gráficas estáticas permitidas para exposición pública.
CHART_FILES = frozenset(
    {
        "geographic_map.png",
        "elbow.png",
        "silhouette.png",
        "clusters_2d.png",
        "clusters_3d.png",
    }
)

# Paleta diferenciada para clústeres: Verde, Azul y Naranja (más colores de respaldo si K > 3).
CLUSTER_PALETTE = [
    "#1F9D6B",
    "#2563EB",
    "#EA580C",
    "#0D9488",
    "#7C3AED",
    "#D97706",
    "#354F52",
    "#0284C7",
]

# Escenarios reales preconfigurados para pruebas en un clic sin memorizar coordenadas.
EXAMPLE_ORDERS = [
    {
        "id": "midtown-morning",
        "title": "Entrega corporativa en Midtown",
        "short": "Midtown",
        "subtitle": "5ta Avenida y Calle 34 · 09:00",
        "description": "Alta densidad matutina de paquetería comercial en Manhattan.",
        "latitude": 40.7484,
        "longitude": -73.9857,
        "hour": 9,
    },
    {
        "id": "wall-street-midday",
        "title": "Distrito Financiero al mediodía",
        "short": "Wall Street",
        "subtitle": "Zona Wall Street · 13:00",
        "description": "Envíos prioritarios y mensajería urgente en el Bajo Manhattan.",
        "latitude": 40.7060,
        "longitude": -74.0088,
        "hour": 13,
    },
    {
        "id": "queens-corridor",
        "title": "Corredor Queens y Aeropuerto JFK",
        "short": "Queens / JFK",
        "subtitle": "Jamaica / Conexión aérea · 15:00",
        "description": "Demanda residencial y logística de enlace en el sector este.",
        "latitude": 40.6650,
        "longitude": -73.7890,
        "hour": 15,
    },
    {
        "id": "brooklyn-evening",
        "title": "Reparto vespertino en Williamsburg",
        "short": "Williamsburg",
        "subtitle": "Norte de Brooklyn · 19:00",
        "description": "Pedidos minoristas y entregas domiciliarias al caer la tarde.",
        "latitude": 40.7143,
        "longitude": -73.9614,
        "hour": 19,
    },
    {
        "id": "upper-west-night",
        "title": "Pedido nocturno en Upper West Side",
        "short": "Upper West",
        "subtitle": "Broadway y Calle 79 · 21:00",
        "description": "Entregas residenciales de última milla en horario nocturno.",
        "latitude": 40.7841,
        "longitude": -73.9776,
        "hour": 21,
    },
]

# Caché en memoria de artefactos serializados indexado por ruta y marca de modificación.
_ARTIFACT_CACHE = {}


def haversine_km(lat1, lon1, lat2, lon2):
    """Calcula la distancia geográfica real en kilómetros entre dos coordenadas GPS."""
    radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return float(2.0 * radius_km * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)))


def estimate_eta_minutes(distance_km, hour):
    """Estima el tiempo de recorrido urbano en minutos según distancia y congestión horaria."""
    is_peak = (7 <= hour <= 9) or (16 <= hour <= 19)
    urban_speed_kmh = 19.0 if is_peak else 25.0
    # Suma 4 minutos operativos de preparación en Dark Store al tiempo vial estimado.
    minutes = 4.0 + (distance_km * 1.28 / urban_speed_kmh) * 60.0
    return max(5, int(round(minutes)))


def format_hour_window(hour):
    """Convierte una hora entera (0-23) en una etiqueta legible con su turno operativo."""
    hour_int = int(round(hour)) % 24
    if 5 <= hour_int < 12:
        period = "Turno mañana"
    elif 12 <= hour_int < 17:
        period = "Turno tarde"
    elif 17 <= hour_int < 22:
        period = "Turno noche"
    else:
        period = "Turno madrugada"
    return f"{hour_int:02d}:00 ({period})"


def describe_corridor(latitude, longitude):
    """Identifica el corredor urbano aproximado a partir de la coordenada del centroide."""
    if longitude > -73.86:
        return "Queens y Corredor Este"
    if longitude < -74.03:
        return "Corredor Oeste del Hudson"
    if latitude < 40.715:
        return "Bajo Manhattan y Brooklyn"
    if latitude > 40.775:
        return "Alto Manhattan y Bronx"
    return "Midtown Manhattan Centro"


def _build_dispatch_action(distance_km, hour):
    """Genera una recomendación operativa contextual según la distancia real y el horario."""
    is_peak = (7 <= hour <= 9) or (16 <= hour <= 19)
    if distance_km <= 2.5:
        base = "Despacho inmediato en moto eléctrica de corto alcance desde esta base."
    elif distance_km <= 7.5:
        base = "Salida en motocicleta urbana por corredor rápido desde este almacén."
    else:
        base = "Envió en unidad ligera consolidada por avenida principal desde este centro."
    if is_peak:
        return f"{base} Hora pico activa: priorizar carriles ágiles."
    return f"{base} Tránsito fluido: tiempo estándar garantizado."


def clean_dataframe(raw):
    """Limpia nulos, descarta valores atípicos, omite etiquetas previas y extrae la hora."""
    frame = raw.rename(
        columns={"Date/Time": "date_time", "Lat": "latitude", "Lon": "longitude"}
    ).copy()
    required = ["date_time", "latitude", "longitude"]
    if not set(required).issubset(frame.columns):
        raise ValueError("El archivo CSV debe contener las columnas Date/Time, Lat y Lon.")
    frame["date_time"] = pd.to_datetime(frame["date_time"], errors="coerce")
    frame["latitude"] = pd.to_numeric(frame["latitude"], errors="coerce")
    frame["longitude"] = pd.to_numeric(frame["longitude"], errors="coerce")
    frame = frame.dropna(subset=required)
    frame = frame[
        frame.latitude.between(*NYC_LATITUDE) & frame.longitude.between(*NYC_LONGITUDE)
    ]
    frame["franja_horaria"] = frame.date_time.dt.hour.astype(int)
    return frame[["date_time", *FEATURES]].reset_index(drop=True)


def clean_csv(csv_path):
    """Lee un archivo CSV crudo desde disco y devuelve el DataFrame depurado."""
    return clean_dataframe(pd.read_csv(csv_path))


def _style_axis(fig, axis, title, xlabel, ylabel):
    """Aplica estilo limpio en tonos verdes a un eje de Matplotlib."""
    fig.patch.set_facecolor("#FFFFFF")
    axis.set_facecolor("#FAFBF9")
    axis.spines["top"].set_visible(False)
    axis.spines["right"].set_visible(False)
    axis.spines["left"].set_color("#C8D4CC")
    axis.spines["bottom"].set_color("#C8D4CC")
    axis.grid(True, color="#E6ECE8", linewidth=0.8)
    axis.set_axisbelow(True)
    axis.set_title(title, fontsize=11.5, fontweight="bold", color="#111C16", pad=12)
    axis.set_xlabel(xlabel, fontsize=9.5, color="#3D4F44", labelpad=6)
    axis.set_ylabel(ylabel, fontsize=9.5, color="#3D4F44", labelpad=6)
    axis.tick_params(colors="#526358", labelsize=9)


def _plot_metrics(k_values, inertias, silhouettes, directory, selected_k=None):
    """Genera las gráficas estáticas de justificación matemática (Codo y Silueta)."""
    specs = [
        (
            inertias,
            "Inercia intra-clúster (menor = zonas más compactas)",
            "Método del Codo — Rendimiento decreciente por cantidad de centros",
            "elbow.png",
        ),
        (
            silhouettes,
            "Coeficiente de Silueta (mayor = mejor separación)",
            "Análisis de Silueta — Calidad de separación entre zonas",
            "silhouette.png",
        ),
    ]
    for values, label, title, filename in specs:
        fig, axis = plt.subplots(figsize=(6.4, 4.0))
        _style_axis(fig, axis, title, "Número de centros de distribución (K)", label)
        axis.plot(
            k_values,
            values,
            color="#1B4332",
            linewidth=2.2,
            marker="o",
            markersize=6,
            markerfacecolor="#52B788",
            markeredgecolor="#FFFFFF",
            markeredgewidth=1.2,
        )
        if selected_k in k_values:
            idx = list(k_values).index(selected_k)
            axis.axvline(selected_k, color="#74C69D", linestyle="--", linewidth=1.2)
            axis.scatter(
                [selected_k],
                [values[idx]],
                color="#1B4332",
                s=85,
                zorder=5,
                label=f"K óptimo seleccionado = {selected_k}",
            )
            axis.legend(frameon=False, fontsize=9, labelcolor="#1B4332")
        axis.set_xticks(list(k_values))
        fig.savefig(directory / filename, bbox_inches="tight", dpi=170)
        plt.close(fig)


def plot_clusters(frame, labels, centers, directory):
    """Genera el mapa geográfico estático con centroides y las vistas 2D/3D."""
    directory = Path(directory)
    sample = frame.assign(cluster=labels).sample(min(20_000, len(frame)), random_state=701)
    point_colors = [CLUSTER_PALETTE[int(c) % len(CLUSTER_PALETTE)] for c in sample.cluster]

    fig, axis = plt.subplots(figsize=(7.2, 5.2))
    _style_axis(
        fig,
        axis,
        "Demanda histórica y ubicación óptima de Centros de Distribución",
        "Longitud (Oeste a Este)",
        "Latitud (Sur a Norte)",
    )
    axis.scatter(sample.longitude, sample.latitude, c=point_colors, s=2.2, alpha=0.55, linewidths=0)
    axis.scatter(
        centers[:, 1],
        centers[:, 0],
        c="#111C16",
        marker="X",
        s=130,
        edgecolors="#FFFFFF",
        linewidths=1.4,
        label="Centro de acopio óptimo (Dark Store)",
        zorder=6,
    )
    offsets = [(8, 7), (-28, -16), (9, 9), (-28, 9), (9, -16)]
    for idx, center in enumerate(centers):
        dx, dy = offsets[idx % len(offsets)]
        axis.annotate(
            f"Z{idx + 1}",
            (center[1], center[0]),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=8.5,
            fontweight="bold",
            color="#111C16",
            arrowprops={"arrowstyle": "-", "color": "#526358", "lw": 0.8},
            bbox={"boxstyle": "round,pad=0.22", "fc": "#FFFFFF", "ec": "#B5C8BD", "alpha": 0.94},
            zorder=7,
        )
    axis.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#DDE5DF", fontsize=9)
    fig.savefig(directory / "geographic_map.png", bbox_inches="tight", dpi=180)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(6.4, 4.4))
    _style_axis(fig, axis, "Cobertura geográfica de zonas en 2D", "Longitud", "Latitud")
    axis.scatter(sample.longitude, sample.latitude, c=point_colors, s=2.0, alpha=0.55, linewidths=0)
    fig.savefig(directory / "clusters_2d.png", bbox_inches="tight", dpi=160)
    plt.close(fig)

    fig = plt.figure(figsize=(6.6, 4.8), facecolor="#FFFFFF")
    axis = fig.add_subplot(projection="3d")
    axis.set_facecolor("#FFFFFF")
    axis.scatter(
        sample.longitude,
        sample.latitude,
        sample.franja_horaria,
        c=point_colors,
        s=1.8,
        alpha=0.45,
    )
    axis.scatter(
        centers[:, 1],
        centers[:, 0],
        centers[:, 2],
        c="#111C16",
        marker="X",
        s=90,
        label="Centroides",
    )
    axis.set_xlabel("Longitud", fontsize=9, color="#3D4F44")
    axis.set_ylabel("Latitud", fontsize=9, color="#3D4F44")
    axis.set_zlabel("Hora (0-23)", fontsize=9, color="#3D4F44")
    axis.set_title(
        "Distribución espacio-temporal 3D (Coordenadas + Hora)",
        fontsize=10.5,
        fontweight="bold",
        color="#111C16",
    )
    axis.tick_params(colors="#526358", labelsize=8)
    fig.savefig(directory / "clusters_3d.png", bbox_inches="tight", dpi=160)
    plt.close(fig)


def write_lab_metrics(frame, labels, centers, k_values, inertias, silhouettes, selected_k, directory):
    """Exporta en JSON las métricas e historial muestreado para las gráficas animadas del Modo Científico."""
    directory = Path(directory)
    total = int(len(frame))
    counts = pd.Series(labels).value_counts().to_dict()

    sample_df = frame.assign(cluster=labels).sample(min(420, len(frame)), random_state=701)
    sample_points = [
        {
            "lat": round(float(row.latitude), 5),
            "lon": round(float(row.longitude), 5),
            "hour": int(row.franja_horaria),
            "cluster": int(row.cluster),
        }
        for row in sample_df.itertuples(index=False)
    ]

    zone_stats = []
    for idx, center in enumerate(centers):
        lat, lon, peak_h = float(center[0]), float(center[1]), float(center[2])
        trip_count = int(counts.get(idx, 0))
        zone_stats.append(
            {
                "cluster": idx,
                "code": f"Z{idx + 1}",
                "corridor": describe_corridor(lat, lon),
                "latitude": round(lat, 5),
                "longitude": round(lon, 5),
                "peak_hour": round(peak_h, 2),
                "peak_window": format_hour_window(peak_h),
                "trip_count": trip_count,
                "share_pct": round((trip_count / total) * 100.0, 1) if total else 0.0,
            }
        )

    payload = {
        "total_clean_records": total,
        "selected_k": int(selected_k),
        "k_values": [int(k) for k in k_values],
        "inertias": [round(float(v), 2) for v in inertias],
        "silhouettes": [round(float(v), 4) for v in silhouettes],
        "zones": zone_stats,
        "sample_points": sample_points,
    }
    (directory / "metrics.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return payload


def train_dataframe(frame, artifact_dir, k_values=range(2, 9), sample_size=10_000):
    """Escala variables, evalúa K por Codo/Silueta, entrena K-Means final y exporta artefactos."""
    directory = Path(artifact_dir)
    directory.mkdir(parents=True, exist_ok=True)
    features = frame[FEATURES].to_numpy()
    if len(features) < 3:
        raise ValueError("Se requieren al menos tres registros limpios para entrenar.")
    k_values = [k for k in k_values if 1 < k < len(features)]
    if not k_values:
        raise ValueError("No hay suficientes registros para evaluar los valores de K solicitados.")

    sample = frame.sample(min(sample_size, len(frame)), random_state=701)[FEATURES].to_numpy()
    sample_scaled = StandardScaler().fit_transform(sample)
    inertias, silhouettes = [], []
    for k in k_values:
        candidate = KMeans(n_clusters=k, random_state=701, n_init=10).fit(sample_scaled)
        inertias.append(candidate.inertia_)
        silhouettes.append(silhouette_score(sample_scaled, candidate.labels_))

    selected_k = k_values[int(np.argmax(silhouettes))]

    scaler = StandardScaler().fit(features)
    scaled = scaler.transform(features)
    model = KMeans(n_clusters=selected_k, random_state=701, n_init=10).fit(scaled)
    centers = scaler.inverse_transform(model.cluster_centers_)

    joblib.dump(scaler, directory / "scaler.joblib")
    joblib.dump(model, directory / "modelo_kmeans.joblib")
    _plot_metrics(k_values, inertias, silhouettes, directory, selected_k=selected_k)
    plot_clusters(frame, model.labels_, centers, directory)
    write_lab_metrics(
        frame,
        model.labels_,
        centers,
        k_values,
        inertias,
        silhouettes,
        selected_k,
        directory,
    )
    return {"k": selected_k, "inertias": inertias, "silhouettes": silhouettes, "centers": centers}


def _load_artifacts(artifact_dir):
    """Carga el escalador y el modelo desde disco reutilizando caché si no cambiaron."""
    directory = Path(artifact_dir).resolve()
    scaler_path = directory / "scaler.joblib"
    model_path = directory / "modelo_kmeans.joblib"
    signature = (scaler_path.stat().st_mtime_ns, model_path.stat().st_mtime_ns)
    cached = _ARTIFACT_CACHE.get(directory)
    if cached is None or cached[0] != signature:
        cached = (signature, joblib.load(scaler_path), joblib.load(model_path))
        _ARTIFACT_CACHE[directory] = cached
    return cached[1], cached[2]


def get_zone_catalog(artifact_dir):
    """Devuelve el resumen descriptivo de los centros de distribución descubiertos."""
    directory = Path(artifact_dir)
    if not (directory / "scaler.joblib").exists() or not (directory / "modelo_kmeans.joblib").exists():
        return []
    scaler, model = _load_artifacts(directory)
    centers = scaler.inverse_transform(model.cluster_centers_)
    zones = []
    for idx, center in enumerate(centers):
        lat, lon, peak_hour = float(center[0]), float(center[1]), float(center[2])
        corridor = describe_corridor(lat, lon)
        zones.append(
            {
                "cluster": idx,
                "code": f"Z{idx + 1}",
                "name": f"Zona {idx + 1} - Dark Store",
                "corridor": corridor,
                "latitude": lat,
                "longitude": lon,
                "peak_hour": round(peak_hour, 1),
                "peak_window": format_hour_window(peak_hour),
            }
        )
    return zones


def get_lab_analytics(artifact_dir):
    """Obtiene los datos para las gráficas animadas del Modo Científico desde metrics.json o los modelos."""
    directory = Path(artifact_dir)
    metrics_file = directory / "metrics.json"
    if metrics_file.is_file():
        return json.loads(metrics_file.read_text(encoding="utf-8"))
    zones = get_zone_catalog(directory)
    return {
        "total_clean_records": 0,
        "selected_k": len(zones),
        "k_values": [],
        "inertias": [],
        "silhouettes": [],
        "zones": zones,
        "sample_points": [],
    }


def predict(latitude, longitude, hour, artifact_dir):
    """Asigna un pedido a su Dark Store óptima y calcula distancia, ETA y ahorro frente a otras bases."""
    scaler, model = _load_artifacts(artifact_dir)
    scaled = scaler.transform([[latitude, longitude, hour]])
    cluster = int(model.predict(scaled)[0])
    distance = float(np.linalg.norm(scaled[0] - model.cluster_centers_[cluster]))

    centers = scaler.inverse_transform(model.cluster_centers_)
    center = centers[cluster]
    center_lat, center_lon, center_hour = float(center[0]), float(center[1]), float(center[2])
    distance_km = haversine_km(latitude, longitude, center_lat, center_lon)

    other_distances = [
        haversine_km(latitude, longitude, float(c[0]), float(c[1]))
        for idx, c in enumerate(centers)
        if idx != cluster
    ]
    # Ahorro geográfico frente al promedio de los almacenes alternativos.
    avg_other_km = float(np.mean(other_distances)) if other_distances else distance_km
    savings_km = max(0.0, avg_other_km - distance_km)

    corridor = describe_corridor(center_lat, center_lon)
    eta_minutes = estimate_eta_minutes(distance_km, hour)
    return {
        "cluster": cluster,
        "code": f"Z{cluster + 1}",
        "distance": distance,
        "distance_km": distance_km,
        "savings_km": savings_km,
        "eta_minutes": eta_minutes,
        "centroid": [center_lat, center_lon, center_hour],
        "corridor": corridor,
        "peak_window": format_hour_window(center_hour),
        "order_window": format_hour_window(hour),
        "profile": f"Zona {cluster + 1} - Dark Store ({corridor})",
        "action": _build_dispatch_action(distance_km, hour),
    }
