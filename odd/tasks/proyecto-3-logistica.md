# Proyecto 3: Logística Urbana — Optimización Geográfica de Centros de Distribución

Registro de desarrollo (ODD) para la actividad de segmentación logística no supervisada.

## Especificaciones

- S1: El alcance corresponde exclusivamente al Proyecto 3 (Logística y Transporte Urbano).
- S2: Persistencia obligatoria en MySQL con dos tablas (`historial_limpio` e `historial_segmentacion`).
- S3: Preprocesamiento sin etiquetas previas (eliminación de `Base`), filtrado geográfico en NYC y escalamiento mediante `StandardScaler`.
- S4: Selección y justificación matemática de `K` utilizando Método del Codo (Inercia) y Coeficiente de Silueta.
- S5: Exportación de artefactos serializados como `scaler.joblib` y `modelo_kmeans.joblib` consumidos desde Flask.
- S6: Interfaz web en Flask + Bootstrap 5 íntegramente en español, minimalista en paleta verde (`Lexend`, sin emojis, sin serif y sin insignias artificiales), orientada a usuarios no técnicos con ubicaciones reales de ejemplo, distancia real en kilómetros (Haversine) y mapa de cobertura.

## Tareas

- T1 | Estado: completada | Limpieza de datos en `app/services.py` (`clean_csv`, `clean_dataframe`) eliminando valores nulos, filtrando límites operativos de NYC, excluyendo `Base` y derivando `franja_horaria` (`0..23`).
- T2 | Estado: completada | Modelos SQLAlchemy para MySQL (`historial_limpio` con inserción por lotes de `10,000` filas e `historial_segmentacion` para cada consulta web).
- T3 | Estado: completada | Entrenamiento determinista con `StandardScaler` + `KMeans`, justificación por Codo y Silueta, y exportación de `scaler.joblib` y `modelo_kmeans.joblib`.
- T4 | Estado: completada | Configuración estandarizada con `uv` (`pyproject.toml`, `uv.lock`, `app/config.py`, `.env.example`, `.gitignore` y caché de artefactos en memoria).
- T5 | Estado: completada | Rediseño minimalista en español (`app/templates/index.html`, `app/static/css/styles.css`, `app/static/js/simulator.js`), gráficas en paleta verde con etiquetas en español y suite automatizada documentada en `tests/test_logistics.py`.
- T6 | Estado: completada | Evolución a la experiencia interactiva **"La Ruta"** en pantalla única (`100vh`) con estética redondeada verde pastel + modo oscuro, mapa interactivo de Nueva York (Leaflet + clic en calle + buscador Nominatim) sincronizado con el formulario, animación de motocicleta calle por calle (OSRM + respaldo vial), repetición de rutas desde el historial MySQL y Modo Científico con gráficas animadas en tiempo real (`artifacts/metrics.json`).
