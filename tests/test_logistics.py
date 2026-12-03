"""Pruebas automatizadas de La Ruta: preprocesamiento, K-Means, endpoints JSON y vistas Flask."""

from datetime import datetime, timezone

import pandas as pd
import pytest

from app import create_app
from app.models import CleanTrip, SegmentationHistory, db
from app.services import clean_dataframe, haversine_km, train_dataframe


def test_cleaning_excludes_invalid_rows_base_and_derives_hour():
    """Verifica que la limpieza elimine nulos, fuera de rango y la etiqueta previa Base."""
    raw = pd.DataFrame(
        {
            "Date/Time": ["4/1/2014 13:11:00", "bad", "4/1/2014 02:00:00", "4/1/2014 01:00:00"],
            "Lat": [40.75, 40.75, 41.2, 40.7],
            "Lon": [-73.98, -73.98, -73.98, None],
            "Base": ["B02512", "B02512", "B02512", "B02512"],
        }
    )

    cleaned = clean_dataframe(raw)

    assert list(cleaned.columns) == ["date_time", "latitude", "longitude", "franja_horaria"]
    assert len(cleaned) == 1
    assert cleaned.iloc[0].franja_horaria == 13
    assert cleaned.iloc[0].franja_horaria in range(24)


def test_haversine_km_returns_realistic_nyc_distance():
    """Comprueba que el cálculo geodésico devuelva una distancia coherente en Manhattan."""
    km = haversine_km(40.7484, -73.9857, 40.7060, -74.0088)
    assert 4.5 <= km <= 5.5


@pytest.fixture()
def trained_app(tmp_path):
    """Construye una instancia Flask de prueba con artefactos entrenados y base aislada."""
    data = pd.DataFrame(
        {
            "date_time": pd.date_range("2014-04-01", periods=12, freq="h"),
            "latitude": [40.70, 40.71, 40.72, 40.73, 40.74, 40.75, 40.80, 40.81, 40.82, 40.83, 40.84, 40.85],
            "longitude": [-74.02, -74.01, -74.00, -73.99, -73.98, -73.97, -73.94, -73.93, -73.92, -73.91, -73.90, -73.89],
            "franja_horaria": [0, 1, 2, 3, 4, 5, 12, 13, 14, 15, 16, 17],
        }
    )
    artifact_dir = tmp_path / "artifacts"
    train_dataframe(data, artifact_dir, k_values=[2, 3], sample_size=12)
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.db'}",
            "ARTIFACT_DIR": str(artifact_dir),
            "CARTO_API_KEY": "test-carto-token",
        }
    )
    with app.app_context():
        db.create_all()
    return app


def test_index_renders_la_ruta_presets_lab_and_safe_chart_route(trained_app):
    """Valida que La Ruta renderice ejemplos, Modo Científico y proteja artefactos joblib."""
    client = trained_app.test_client()

    page = client.get("/")
    assert page.status_code == 200
    assert b"La Ruta" in page.data
    assert b"test-carto-token" in page.data
    assert "¿A dónde va este pedido?".encode("utf-8") in page.data
    assert "Seleccionar el punto en el mapa".encode("utf-8") in page.data
    assert "Simulación de entrega".encode("utf-8") in page.data
    assert b"cluster-zoom-in" in page.data
    assert b"Z2 Azul" in page.data
    assert "Entrega corporativa en Midtown".encode("utf-8") in page.data
    assert "Centros de distribución descubiertos".encode("utf-8") in page.data

    font_resp = client.get("/fonts/ragick.otf")
    assert font_resp.status_code == 200
    assert len(font_resp.data) > 10_000

    lab = client.get("/api/lab-data")
    assert lab.status_code == 200
    lab_payload = lab.get_json()
    assert lab_payload["selected_k"] in (2, 3)
    assert len(lab_payload["inertias"]) == 2
    assert len(lab_payload["sample_points"]) == 12

    map_img = client.get("/artifacts/geographic_map.png")
    assert map_img.status_code == 200
    assert map_img.mimetype == "image/png"

    blocked = client.get("/artifacts/scaler.joblib")
    assert blocked.status_code == 404


def test_api_assign_persists_mysql_entry_and_returns_savings_and_eta(trained_app):
    """Verifica el despacho JSON instantáneo con ETA, ahorro logístico y registro en base."""
    client = trained_app.test_client()

    response = client.post(
        "/api/assign",
        json={"latitude": 40.7484, "longitude": -73.9857, "hour": 9},
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["result"]["eta_minutes"] >= 5
    assert payload["result"]["savings_km"] >= 0
    assert payload["entry"]["profile"].startswith("Zona ")

    bad = client.post(
        "/api/assign",
        json={"latitude": 43.0, "longitude": -73.9857, "hour": 9},
    )
    assert bad.status_code == 400
    assert bad.get_json()["ok"] is False


def test_prediction_persists_history_and_reports_centroid_and_km(trained_app):
    """Confirma que el formulario clásico POST también persista y reporte distancia."""
    client = trained_app.test_client()

    response = client.post(
        "/",
        data={"latitude": "40.75", "longitude": "-73.98", "hour": "13"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Zona" in response.data
    assert b"Distancia al centroide" in response.data
    assert b"km" in response.data
    with trained_app.app_context():
        entry = SegmentationHistory.query.one()
        assert entry.cluster >= 0
        assert entry.created_at is not None
        assert entry.created_at.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc)
        assert entry.profile.startswith("Zona ")
        assert entry.distance >= 0


def test_prediction_rejects_coordinates_outside_nyc_and_preserves_input(trained_app):
    """Verifica el rechazo de coordenadas fuera de rango conservando el formulario y el historial."""
    client = trained_app.test_client()
    client.post("/", data={"latitude": "40.75", "longitude": "-73.98", "hour": "13"})

    response = client.post(
        "/", data={"latitude": "42.1234", "longitude": "-73.98", "hour": "13"}
    )

    assert response.status_code == 400
    assert "límites operativos de NYC".encode("utf-8") in response.data
    assert b"42.1234" in response.data
    assert b"40.7500" in response.data


def test_train_cli_inserts_clean_trips_in_batches(tmp_path, monkeypatch):
    """Comprueba que el comando de entrenamiento inserte registros limpios por lotes."""
    csv_path = tmp_path / "sample.csv"
    pd.DataFrame(
        {
            "Date/Time": [f"4/1/2014 {h:02d}:00:00" for h in range(6)],
            "Lat": [40.71, 40.72, 40.73, 40.78, 40.79, 40.80],
            "Lon": [-74.00, -74.01, -73.98, -73.95, -73.94, -73.93],
            "Base": ["B02512"] * 6,
        }
    ).to_csv(csv_path, index=False)

    db_path = tmp_path / "cli.db"
    artifact_dir = tmp_path / "artifacts"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setattr("app.config.Config.SQLALCHEMY_DATABASE_URI", f"sqlite:///{db_path}")
    monkeypatch.setattr("app.config.Config.BATCH_INSERT_SIZE", 2)
    monkeypatch.setattr(
        "sys.argv",
        ["train.py", "--csv", str(csv_path), "--artifacts", str(artifact_dir)],
    )

    from scripts.train import main

    main()

    app = create_app({"SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}"})
    with app.app_context():
        assert CleanTrip.query.count() == 6
