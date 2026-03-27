import os
from neo4j import GraphDatabase
from neo4j_graphrag.embeddings import OpenAIEmbeddings
from neo4j_graphrag.llm import OpenAILLM
from openai import OpenAI
from core.config import *

# Inicialización de clientes básicos
driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USERNAME, NEO4J_PASSWORD))
client = OpenAI(api_key=OPEN_API_KEY)

# Inicialización de componentes de IA
embedder = OpenAIEmbeddings(model="text-embedding-3-small")
llm = OpenAILLM(model_name=OPENAI_MODEL, model_params={"temperature": 0})


def verify_connection():
    try:
        driver.verify_connectivity()
        return True
    except Exception as e:
        print(f"Error de conexión: {e}")
        return False
