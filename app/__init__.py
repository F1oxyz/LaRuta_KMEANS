"""Fábrica principal de la aplicación web Flask 'La Ruta' y definición de endpoints."""

from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request, send_from_directory

from .config import Config, ROOT_DIR
from .models import SegmentationHistory, db
from .services import (
    CHART_FILES,
    EXAMPLE_ORDERS,
    NYC_LATITUDE,
    NYC_LONGITUDE,
    format_hour_window,
    get_lab_analytics,
    get_zone_catalog,
    haversine_km,
    predict,
)


def create_app(test_config=None):
    """Crea y configura la instancia Flask junto con SQLAlchemy y las rutas de despacho."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    db.init_app(app)

    def _process_order(raw_lat, raw_lon, raw_hour):
        """Valida coordenadas y hora, ejecuta la predicción K-Means y registra en MySQL."""
        try:
            latitude = float(raw_lat)
            longitude = float(raw_lon)
            hour = int(raw_hour)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "Ingrese coordenadas numéricas válidas y seleccione una franja horaria."
            ) from exc

        if not (
            NYC_LATITUDE[0] <= latitude <= NYC_LATITUDE[1]
            and NYC_LONGITUDE[0] <= longitude <= NYC_LONGITUDE[1]
            and 0 <= hour <= 23
        ):
            raise ValueError(
                "Las coordenadas o la hora están fuera de los límites operativos de NYC "
                f"(latitud {NYC_LATITUDE[0]} a {NYC_LATITUDE[1]}, "
                f"longitud {NYC_LONGITUDE[0]} a {NYC_LONGITUDE[1]}, "
                "hora de 0 a 23)."
            )

        result = predict(latitude, longitude, hour, app.config["ARTIFACT_DIR"])
        entry = SegmentationHistory(
            latitude=latitude,
            longitude=longitude,
            franja_horaria=hour,
            cluster=result["cluster"],
            profile=result["profile"],
            action=result["action"],
            distance=result["distance"],
            centroid_latitude=float(result["centroid"][0]),
            centroid_longitude=float(result["centroid"][1]),
        )
        db.session.add(entry)
        db.session.commit()
        return result, entry

    @app.template_filter("history_km")
    def history_km_filter(entry):
        """Calcula en plantilla la distancia en kilómetros de un registro histórico."""
        return haversine_km(
            entry.latitude,
            entry.longitude,
            entry.centroid_latitude,
            entry.centroid_longitude,
        )

    @app.template_filter("hour_label")
    def hour_label_filter(hour):
        """Formatea la hora entera (0-23) en texto legible para la interfaz."""
        return format_hour_window(hour)

    @app.route("/fonts/ragick.otf")
    def brand_font():
        """Sirve la tipografía de identidad 'Ragick' para el logotipo y pantalla inicial."""
        font_dir = (ROOT_DIR / "otros").resolve()
        if not (font_dir / "ragick.otf").is_file():
            abort(404)
        return send_from_directory(font_dir, "ragick.otf")

    @app.route("/artifacts/<path:filename>")
    def artifact_image(filename):
        """Sirve únicamente las gráficas PNG autorizadas desde la carpeta de artefactos."""
        if filename not in CHART_FILES:
            abort(404)
        directory = Path(app.config["ARTIFACT_DIR"]).resolve()
        if not (directory / filename).is_file():
            abort(404)
        return send_from_directory(directory, filename)

    @app.route("/api/lab-data", methods=["GET"])
    def api_lab_data():
        """Entrega las métricas de entrenamiento y muestra de puntos para las gráficas animadas."""
        return jsonify(get_lab_analytics(app.config["ARTIFACT_DIR"]))

    @app.route("/api/assign", methods=["POST"])
    def api_assign():
        """Procesa un pedido vía JSON/Fetch y devuelve ruta óptima y registro persistido en MySQL."""
        payload = request.get_json(silent=True) or request.form
        try:
            result, entry = _process_order(
                payload.get("latitude", ""),
                payload.get("longitude", ""),
                payload.get("hour", "13"),
            )
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

        return jsonify(
            {
                "ok": True,
                "result": {
                    "cluster": result["cluster"],
                    "code": result["code"],
                    "profile": result["profile"],
                    "corridor": result["corridor"],
                    "action": result["action"],
                    "distance": round(result["distance"], 4),
                    "distance_km": round(result["distance_km"], 2),
                    "savings_km": round(result["savings_km"], 2),
                    "eta_minutes": result["eta_minutes"],
                    "order_window": result["order_window"],
                    "peak_window": result["peak_window"],
                    "centroid": [
                        round(float(result["centroid"][0]), 5),
                        round(float(result["centroid"][1]), 5),
                        round(float(result["centroid"][2]), 2),
                    ],
                },
                "entry": {
                    "id": entry.id,
                    "latitude": round(entry.latitude, 4),
                    "longitude": round(entry.longitude, 4),
                    "franja_horaria": entry.franja_horaria,
                    "hour_label": format_hour_window(entry.franja_horaria),
                    "profile": entry.profile,
                    "action": entry.action,
                    "distance": round(entry.distance, 3),
                    "distance_km": round(
                        haversine_km(
                            entry.latitude,
                            entry.longitude,
                            entry.centroid_latitude,
                            entry.centroid_longitude,
                        ),
                        2,
                    ),
                    "centroid_latitude": round(entry.centroid_latitude, 5),
                    "centroid_longitude": round(entry.centroid_longitude, 5),
                    "created_at": (
                        entry.created_at.strftime("%Y-%m-%d %H:%M:%S")
                        if entry.created_at
                        else "Reciente"
                    ),
                },
            }
        )

    @app.route("/", methods=["GET", "POST"])
    def index():
        """Renderiza la aplicación principal 'La Ruta' y soporta envíos directos de formulario."""
        result = error = None
        status_code = 200
        form_values = {
            "latitude": "",
            "longitude": "",
            "hour": "13",
        }

        if request.method == "POST":
            form_values = {
                "latitude": request.form.get("latitude", "").strip(),
                "longitude": request.form.get("longitude", "").strip(),
                "hour": request.form.get("hour", "13").strip(),
            }
            try:
                result, _ = _process_order(
                    form_values["latitude"],
                    form_values["longitude"],
                    form_values["hour"],
                )
            except (KeyError, TypeError, ValueError) as exc:
                error = str(exc)
                status_code = 400

        history = (
            SegmentationHistory.query.order_by(SegmentationHistory.created_at.desc())
            .limit(20)
            .all()
        )
        artifact_dir = Path(app.config["ARTIFACT_DIR"])
        zones = get_zone_catalog(artifact_dir)
        lab_data = get_lab_analytics(artifact_dir)
        hours = [(h, format_hour_window(h)) for h in range(24)]

        return (
            render_template(
                "index.html",
                result=result,
                error=error,
                history=history,
                form_values=form_values,
                examples=EXAMPLE_ORDERS,
                zones=zones,
                lab_data=lab_data,
                hours=hours,
                bounds={"lat": NYC_LATITUDE, "lon": NYC_LONGITUDE},
                charts_ready=(artifact_dir / "geographic_map.png").is_file(),
                carto_api_key=app.config.get("CARTO_API_KEY", ""),
            ),
            status_code,
        )

    return app
