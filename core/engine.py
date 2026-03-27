import json
from neo4j_graphrag.retrievers import HybridCypherRetriever, Text2CypherRetriever
from neo4j_graphrag.types import RetrieverResultItem
from neo4j_graphrag.generation import RagTemplate
from .database import driver, embedder, llm, client, NEO4J_DATABASE
#from database import driver, embedder, llm, client, NEO4J_DATABASE

# --- CONFIGURACIÓN DE RECUPERADORES ---
VECTOR_INDEX = "articleTitleVectorIndex"
FULLTEXT_INDEX = "articleTitleFulltext"

RETRIEVAL_QUERY_TEMPLATE = """
RETURN 
    node.identifier AS id,
    node.title AS Title,
    node.description AS Abstract,
    score AS Score,
    collect { MATCH (node)-[:AUTHOR]->(author:Person) RETURN author.name } AS Authors,
    collect { MATCH (node)-[:KEYWORD]->(keyword:AuthorKeyword) RETURN keyword.label } AS Keywords,
    collect { MATCH (node)-[:SOURCE]->(publication:PublicationName) RETURN publication.name } AS Source
ORDER BY Score DESC
"""


def format_recommendation_context(record):
    title = record.get("Title")
    abstract = record.get("Abstract")
    score = record.get("Score", 0)
    authors = record.get("Authors", [])
    keywords = record.get("Keywords", [])
    source = record.get("Source")

    source_name = source[0] if isinstance(source, list) and source else source

    content_string = (
        f"Título: {title}. Resumen: {abstract}. "
        f"Autor(es): {', '.join(authors)}. Palabras Clave: {', '.join(keywords)}. "
        f"Publicación: {source_name}. Score: {score:.3f} ---")

    # Retornamos el contenido para el LLM Y los metadatos para el Grafo Visual
    return RetrieverResultItem(
        content=content_string,
        metadata={
            "id": record.get("id"),  # Importante para no duplicar nodos
            "Title": title,
            "Authors": authors,
            "Keywords": keywords,
            "Source": source_name
        })


# Inicialización del recuperador híbrido
hybrid_retriever = HybridCypherRetriever(
    driver=driver,
    vector_index_name=VECTOR_INDEX,
    fulltext_index_name=FULLTEXT_INDEX,
    embedder=embedder,
    retrieval_query=RETRIEVAL_QUERY_TEMPLATE,
    result_formatter=format_recommendation_context,
    neo4j_database=NEO4J_DATABASE,
)

NEO4J_SCHEMA = """ 
Node properties:
Article {identifier: STRING, title: STRING, description: STRING, datePublished: DATE, openAccess: BOOLEAN}
Person {name: STRING}
Organization {name: STRING}
AuthorKeyword {label: STRING}
PublicationName {name: STRING}
City {name: STRING}
Country {name: STRING}

Availible relationships:
(:Article)-[:AUTHOR]->(:Person)
(:Person)-[:AFFILIATION]->(:Organization)
(:Article)-[:SOURCE]->(:PublicationName)
(:Organization)-[:LOCATION]->(:City)
(:City)-[:PLACE]->(Country)

Available FullText Indexes:
- articleTitleFulltext (on Article.title)
- personNames (on Person.name)
- orgNames (on Organization.name)
"""

EXAMPLES = [
    # Caso Autor
    """USER INPUT: 'Artículos publicados por el autor Piedra Ríos'
    QUERY: CALL db.index.fulltext.queryNodes('personNames', 'Piedra Ríos') YIELD node, score
    WITH node AS p, score AS Score
    MATCH (a:Article)-[:AUTHOR]->(p)
    MATCH (a)-[:AUTHOR]->(all_authors:Person)
    RETURN a.title AS Title, a.description AS Abstract, collect(DISTINCT all_authors.name) AS Authors, Score 
    ORDER BY Score DESC LIMIT 5""",

    # Caso Universidad
    """USER INPUT: '¿Qué temas investigan en la Universidad de Cuenca?'
    QUERY: CALL db.index.fulltext.queryNodes('orgNames', 'Universidad de Cuenca') YIELD node, score
    WITH node AS o, score AS Score
    MATCH (o)<-[:AFFILIATION]-(p:Person)<-[:AUTHOR]-(a:Article)
    MATCH (a)-[:AUTHOR]->(all_authors:Person)
    RETURN a.title AS Title, a.description AS Abstract, collect(DISTINCT all_authors.name) AS Authors, Score 
    ORDER BY Score DESC LIMIT 5""",

    # Caso País
    """USER INPUT: 'Artículos de autores en Ecuador'
    QUERY: MATCH (c:Country) WHERE c.name CONTAINS 'Ecuador'
    MATCH (c)<-[:PLACE]-(:City)<-[:LOCATION]-(o:Organization)<-[:AFFILIATION]-(p:Person)<-[:AUTHOR]-(a:Article)
    MATCH (a)-[:AUTHOR]->(all_authors:Person)
    RETURN a.title AS Title, a.description AS Abstract, collect(DISTINCT all_authors.name) AS Authors
    LIMIT 5""",

    # Caso Fecha
    """USER INPUT: 'Investigaciones del año 2023'
    QUERY: MATCH (a:Article) WHERE a.datePublished.year = 2023
    MATCH (a)-[:AUTHOR]->(all_authors:Person)
    RETURN a.title AS Title, a.description AS Abstract, collect(DISTINCT all_authors.name) AS Authors 
    ORDER BY rand() LIMIT 5"""

    # Caso País y Tema
    """USER INPUT: 'Recomiéndame autores de Colombia que hayan publicado sobre COVID-19 Pandemic'
    QUERY: MATCH (c:Country) WHERE c.name CONTAINS 'Colombia'
    MATCH (c)<-[:PLACE]-(:City)<-[:LOCATION]-(o:Organization)<-[:AFFILIATION]-(p:Person)<-[:AUTHOR]-(a:Article)
    WHERE a.title CONTAINS 'COVID-19' OR a.description CONTAINS 'COVID-19'
    WITH a, collect(DISTINCT p.name) AS Authors
    RETURN a.title AS Title, a.description AS Abstract, Authors
    LIMIT 5"""
]

#Inicializar el recuperador lógico
text2cypher_retriever = Text2CypherRetriever(driver=driver,
                                             llm=llm,
                                             neo4j_schema=NEO4J_SCHEMA,
                                             examples=EXAMPLES,
                                             neo4j_database=NEO4J_DATABASE)


# --- CLASIFICADOR ---
def Intent_classifier(user_query):
    system_prompt = """
    Eres un experto en clasificación de intenciones para un sistema GraphRAG de artículos científicos. Tu objetivo es categorizar la consulta requiere del usuario para elegir la ruta de procesamiento adecuada.

    CONTEXTO DEL SISTEMA: Artículos sobre Inteligencia Artificial y Salud en Latinoamérica (Ecuador, Perú, Colombia, Chile, México, Argentina) entre 2014 y 2026.

    TAREA: Analiza la consulta del usuario, identifica las entidades y su categoría o label y en función de esta información, elige la estrategia de búsqueda adecuada.

    REGLAS DE CLASIFICACIÓN:
    1. GREETING:
       - Se activa ante saludos, presentaciones o cortesía inicial.
       - Ejemplos: "Hola", "Buenos días", "Hola, ¿quién eres?", "Qué tal".

    1. EXACT_SEARCH (Búsqueda Lógica/Cypher):
       - Se activa cuando el usuario menciona ENTIDADES ESPECÍFICAS presentes en el grafo:
         * Nombres de personas (Authors).
         * Instituciones o Universidades (affiliations).
         * Países o Ciudades específicos (Country).
         * Años específicos (datePublished).
       - Ejemplo: "¿Qué publicó Juan Pérez?", "Estudios de Aguilera, Maria José", "Investigaciones de la Universidad de Cuenca", "Publicaciones de Chile", "Artículos de 2022", "Temas de investigación de la Universidad Central".

    2. SIMILARITY_SEARCH (Búsqueda Semántica):
       - Se activa cuando la consulta se basa en CONCEPTOS, TEMAS GENERALES (sin entidades específicas),  PROBLEMAS o ÁREAS DE ESTUDIO.
       - No busca un nodo específico, sino artículos cuyo contenido sea similar al texto.
       - Ejemplo: "Uso de redes neuronales para detectar cáncer", "IA aplicada a la telemedicina", "Algoritmos de salud pública", "Estudios similares a odontología y ML".

    3. OUT_OF_SCOPE:
       - Temas ajenos a la IA y Salud (clima, política general, recetas, etc.) o charlas triviales (hola, ¿quién eres?).
       - Nota: Si la pregunta es sobre IA o Salud pero NO menciona entidades ni temas específicos (ej. "dame artículos"), clasifica como SIMILARITY_SEARCH por defecto.

    RESPONDE ÚNICAMENTE EN FORMATO JSON:
    {
      "strategy": "GREETING" | "SIMILARITY_SEARCH" | "EXACT_SEARCH" | "OUT_OF_SCOPE",
      "query_text": "La consulta original limpia",
      "reasoning": "Breve explicación técnica de la elección"
    }
    """

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{
            "role": "system",
            "content": system_prompt
        }, {
            "role": "user",
            "content": user_query
        }],
        response_format={"type": "json_object"},
        temperature=0)
    return json.loads(response.choices[0].message.content)


# Template para Búsqueda Híbrida
hybrid_template = RagTemplate(
    template=
    """Eres un asesor experto en investigación científica. Tu objetivo es ayudar al usuario a encontrar información relevante.

    TAREA: Basándote ÚNICAMENTE en el Context proporcionado, genera una recomendación explicativa en español.

    INSTRUCCIONES CRÍTICAS:
    1. Unicamente si el Context está totalmente vacío (no tiene información de artículos, autores, etc.) y no se pueda utilizar para contestar la pregunta del usuario, responde amablemente que no se a encontrado información y sugiere otros términos o un área temática distinta.
    2. Si el Context tiene artículos, pero NO se relacionan directamente con el tema específico consultado por el usuario. sugiérelos aclarando que no se ha encontrado estudios específicos sobre [Tema] pero se recomienda estos artículos relacionados que podrían ser de su interés.
    3. Si el Context tiene artículos que responden exactamente a la pregunta, preséntalos con entusiasmo.
    4. Debes procesar y mostrar todos los artículos proporcionados en el Context.

    FORMATO DE PRESENTACIÖN DE CADA ARTÍCULO:
    **n. Título:** [Título completo]
    **Resumen:** [Máximo 80 palabras detallando el aporte del estudio]
    **Explicación y relevancia:** [Si es exacto, explica por qué este aestudio responde a la consulta del usuario. Si es relacionado, justifica la conexión. Ej: "Aunque no trata de Psicología infantil, este estudio sobre IA en pediatría ofrece un marco tecnológico similar."]
    **Autores:** [Autor 1; Autor 2;]
    **Score de similitud:** [Valor con 2 decimales]

    Context:
    {context}

    Question:
    {query_text}

    Examples:
    {examples}

    Respuesta Proactiva:
    """)

# Template para Text2Cypher
graph_analysis_template = RagTemplate(
    template=
    """Eres un sistema recomendador experto que analiza grafos de conocimiento académico.

    TAREA: Utiliza la información del Context (extraída directamente del grafo) para dar una respuesta estructurada.

    INSTRUCCIONES CRÍTICAS:
    1. Si no se encontraron resultados en el grafo, responde: "No he encontrado registros exactos para la consulta sobre [contexto] en mi base de datos actual. Por favor, verifica el nombre o intenta una búsqueda temática más amplia."
    2. Si hay información, comienza con una corta introducción a la solicitud.
    3. Presenta cada artículo siguiendo el siguiente esquema:
        **n. Título:** [Título]
        **Resumen:** [Máximo 80 palabras basado en el Abstract]
        **Autores:** [Autor 1; Autor 2;]
    4. **Dato Adicional:** [Menciona el score si existe"].
    

    Context: 
    {context}

    Question: 
    {query_text}

    Examples:
    {examples}

    Respuesta:
    """)
