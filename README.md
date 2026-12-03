# La Ruta — Optimización Geográfica de Centros de Distribución (Logística Urbana)

Aplicación web interactiva desarrollada con **K-Means, MySQL y Flask** bajo el paradigma estricto de **Aprendizaje No Supervisado**. Calcula matemáticamente las ubicaciones óptimas para instalar centros de acopio (*Dark Stores*) en Nueva York a partir de coordenadas históricas reales y asigna cada nuevo pedido al almacén más conveniente con ruteo vial en vivo.

## Inicio rápido

1. Sincronizar el entorno virtual y las dependencias con `uv`:

   ```bash
   uv sync
   ```

2. Crear la base de datos vacía en MySQL y configurar `.env`:

   ```bash
   mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS logistics CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
   cp .env.example .env
   ```

   Editar `.env` con las credenciales reales de MySQL (`DATABASE_URL=mysql+pymysql://usuario:clave@localhost:3306/logistics`).

3. Limpiar el dataset, entrenar K-Means, exportar artefactos y poblar MySQL:

   ```bash
   uv run python scripts/train.py --csv uber-raw-data-apr14.csv
   ```

4. Iniciar **La Ruta**:

   ```bash
   uv run flask --app app:create_app run --port 5001
   ```

   Abrir <http://127.0.0.1:5001> en el navegador.

## Experiencia de usuario y arquitectura

| Área | Implementación |
|------|----------------|
| **Diseño en pantalla única (`100vh`)** | Pantalla inicial de bienvenida con identidad tipográfica `Ragick` (`otros/ragick.otf`) + interfaz en `Lexend`, navbar central redondeado con selector deslizable (`Inicio`, `Registro`, `Datos`), botón independiente Sol/Luna arriba a la izquierda y card horizontal dividida en dos tonos de verde pastel. |
| **Selección en mapa y simulación bajo demanda** | En el lado izquierdo, el formulario (`¿A dónde va este pedido?`) permite abrir un mapa con zonas sombreadas activas por defecto para llenar coordenadas con un clic; al presionar `Calcular` se conserva el formulario y en el lado derecho se muestran las métricas, la ruta punteada por calles de NYC y el botón `Simulación de entrega`. |
| **Modo Científico (Laboratorio K-Means)** | Accesible desde el icono de matraz en la barra lateral: muestra gráficas animadas en tiempo real del **Método del Codo**, **Coeficiente de Silueta** y **Clústeres/Centroides** (`artifacts/metrics.json`), con una explicación sencilla arriba y sustento técnico avanzado desplegable abajo. |
| **Persistencia dual en MySQL** | `historial_limpio` almacena los viajes depurados sin etiquetas previas (en lotes de `10,000` filas) e `historial_segmentacion` guarda cada consulta web permitiendo **repetir el recorrido** en el mapa con un clic. |
| **Artefactos de Machine Learning** | `StandardScaler` (`artifacts/scaler.joblib`) y `KMeans` (`artifacts/modelo_kmeans.joblib`) exportados con `joblib` y cacheados en memoria desde `app/services.py`. |

## Ejecución de pruebas automatizadas

```bash
uv run pytest -q
```
