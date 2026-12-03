"""Configuración central de la aplicación Flask y conexión a MySQL."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Directorio raíz del proyecto para resolver rutas relativas de forma segura.
ROOT_DIR = Path(__file__).resolve().parent.parent

# Carga las variables definidas en .env priorizándolas sobre variables previas de la terminal.
load_dotenv(ROOT_DIR / ".env", override=True)


class Config:
    """Parámetros predeterminados de ejecución, persistencia y artefactos ML."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-urban-logistics-secret")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "mysql+pymysql://root:password@localhost:3306/logistics",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Verifica conexiones activas antes de cada consulta para evitar desconexiones en MySQL.
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }
    ARTIFACT_DIR = str(ROOT_DIR / "artifacts")
    # Tamaño de lote para inserciones masivas sin exceder max_allowed_packet en MySQL.
    BATCH_INSERT_SIZE = 10_000
    # Clave de CARTO Basemaps leída desde .env para autenticar mosaicos en Leaflet.
    CARTO_API_KEY = os.environ.get("CARTO_API_KEY", "")
