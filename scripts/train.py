"""Script de línea de comandos para limpiar el CSV, entrenar K-Means y poblar MySQL."""

import argparse
import sys
from pathlib import Path

# Asegura que el paquete raíz 'app' sea importable al ejecutar el script directamente.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app
from app.models import CleanTrip, db
from app.services import clean_csv, train_dataframe


def main():
    """Ejecuta el flujo completo de preprocesamiento, entrenamiento y carga por lotes."""
    parser = argparse.ArgumentParser(
        description="Entrena el modelo K-Means de logística urbana y carga datos limpios en MySQL."
    )
    parser.add_argument(
        "--csv",
        default="uber-raw-data-apr14.csv",
        help="Ruta al archivo CSV histórico de viajes.",
    )
    parser.add_argument(
        "--artifacts",
        default="artifacts",
        help="Directorio donde se guardarán scaler.joblib, modelo_kmeans.joblib y las gráficas.",
    )
    args = parser.parse_args()

    cleaned = clean_csv(args.csv)
    report = train_dataframe(cleaned, args.artifacts)

    app = create_app({"ARTIFACT_DIR": args.artifacts})
    batch_size = app.config["BATCH_INSERT_SIZE"]
    with app.app_context():
        db.create_all()
        db.session.query(CleanTrip).delete()
        db.session.commit()
        # Inserta en bloques para evitar exceder el límite de paquete en MySQL.
        for start in range(0, len(cleaned), batch_size):
            chunk = cleaned.iloc[start : start + batch_size].to_dict("records")
            db.session.bulk_insert_mappings(CleanTrip, chunk)
            db.session.commit()

    print(f"Registros limpios cargados: {len(cleaned)}")
    print(f"Número óptimo de clústeres (K): {report['k']}")


if __name__ == "__main__":
    main()
