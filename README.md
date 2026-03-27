# Graph RAG con Neo4j + Streamlit + LLM (OpenAI)

Sistema de recomendación basado en **Graph Retrieval-Augmented Generation (Graph RAG)** que integra **Neo4j**, **OpenAI** y **Streamlit** para consultas inteligentes sobre un grafo de conocimiento.

---

## 🚀 Características

- 🔗 Integración con base de datos **Neo4j (grafo)**
- 🤖 Uso de modelos de **OpenAI (LLM + embeddings)**
- 🌐 Interfaz web interactiva con **Streamlit**
- 🧩 Arquitectura modular (`core/`)
- 🔐 Manejo seguro de variables de entorno

---

## 📁 Estructura del proyecto

```
GRAPH_RAG/
│── core/
│   │── config.py
│   │── ...
│── data/
│   │── neo4j/
│   │   │── cypher/
│   │   │   │── export.cypher
│── app.py
│── requirements.txt
│── .env.example
│── README.md
```

---

## ⚙️ Requisitos

- Python 3.10+
- Neo4j Desktop 2
- Cuenta en OpenAI (API Key)

---

## 🧪 Instalación paso a paso

### 1. Clonar el repositorio

```bash
git clone https://github.com/tu-usuario/Graph-Recsys.git
```

---

### 2. Crear entorno virtual

```bash
python -m venv -nombre-venv
```

Activar:

```bash
# Windows
venv\Scripts\activate

# Linux / Mac
source venv/bin/activate
```

---

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

---

## 🔐 Configuración de variables de entorno

### 1. Crear archivo `.env`

Copia el archivo de ejemplo:

```bash
cp .env.example .env
```

### 2. Completar valores

```env
NEO4J_URI=neo4j://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=tu_password
NEO4J_DATABASE=graph

OPENAI_API_KEY=tu_api_key
OPENAI_MODEL=gpt-4o
```

---

## 🗄️ Configuración de Neo4j

### 1. Crear base de datos

En Neo4j Desktop:

- Crear DB llamada: `graph`
- Usuario: `neo4j`
- Contraseña: la que definiste en `.env`

---

### 2. Importar datos del grafo

Ubícate en la carpeta:

```bash
data/neo4j/cypher/
```

Ejecuta:

```bash
cypher-shell -u neo4j -p tu_password < export.cypher
```

---

### 3. Verificar

En Neo4j Browser:

```cypher
MATCH (n) RETURN n LIMIT 25;
```

---

## ▶️ Ejecutar la aplicación

```bash
streamlit run app.py
```

Luego abre en el navegador:

```
http://localhost:8501
```

---

## 🧠 Tecnologías utilizadas

- Python
- Streamlit
- Neo4j
- OpenAI API

---

## 🔒 Seguridad

- ❌ No se suben credenciales (`.env`)
- ✅ Uso de `.env.example` para configuración
- 🔐 Manejo seguro de API Keys

---

## 📌 Notas importantes

- Asegúrate de que Neo4j esté en ejecución antes de iniciar la app

---

## 👨‍💻 Autor

Proyecto desarrollado como parte de investigación en **Inteligencia Artificial aplicada a grafos y sistemas de recomendación**.

---

## 📄 Licencia

MIT License
