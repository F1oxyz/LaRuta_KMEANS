"""Modelos ORM (SQLAlchemy) para la persistencia en MySQL."""

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class CleanTrip(db.Model):
    """Almacena el dataset histórico limpio sin etiquetas previas (aprendizaje no supervisado)."""

    __tablename__ = "historial_limpio"

    id = db.Column(db.Integer, primary_key=True)
    date_time = db.Column(db.DateTime, nullable=False, index=True)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    franja_horaria = db.Column(db.Integer, nullable=False)


class SegmentationHistory(db.Model):
    """Registra cada consulta realizada desde la plataforma web y su asignación de clúster."""

    __tablename__ = "historial_segmentacion"

    id = db.Column(db.Integer, primary_key=True)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    franja_horaria = db.Column(db.Integer, nullable=False)
    cluster = db.Column(db.Integer, nullable=False)
    profile = db.Column(db.String(120), nullable=False)
    action = db.Column(db.String(255), nullable=False)
    distance = db.Column(db.Float, nullable=False)
    centroid_latitude = db.Column(db.Float, nullable=False)
    centroid_longitude = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
