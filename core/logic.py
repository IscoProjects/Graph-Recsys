from neo4j_graphrag.generation import GraphRAG
from .engine import Intent_classifier, hybrid_retriever, text2cypher_retriever, llm, hybrid_template, graph_analysis_template


def smart_search(user_query):
    decision = Intent_classifier(user_query)
    strategy = decision['strategy']
    query_text = decision.get('query_text', user_query)

    # print("Smart search")
    # print(strategy)
    # generated_cypher = "N/A"

    if strategy == "OUT_OF_SCOPE":
        return {
            "response":
            "Lo siento, la consulta está fuera de contexto. Puedo proporcionar artículos sobre Inteligencia Artificial y Salud en Latinoamérica (Ecuador, Perú, Colombia, Chile, México, Argentina) entre 2014 y 2026.",
            "used_context": [],
        }

    if strategy == "GREETING":
        return {
            "response":
            "¡Hola! Soy tu asistente experto en investigación académica sobre IA y Salud en Latinoamérica. ¿En qué puedo ayudarte hoy?",
            "used_context": []
        }

    if strategy == "EXACT_SEARCH":
        retriever = text2cypher_retriever
        current_template = graph_analysis_template
        search_kwargs = {}
        # Capturar el código cypher generado por el LLM
        # raw_result = retriever.get_search_results(query_text=query_text)
        # generated_cypher = raw_result.metadata['cypher']
        # print(generated_cypher)
    else:
        retriever = hybrid_retriever
        current_template = hybrid_template
        search_kwargs = {"retriever_config": {"top_k": 5}}

    rag = GraphRAG(retriever=retriever,
                   llm=llm,
                   prompt_template=current_template)

    result = rag.search(query_text=query_text,
                        return_context=True,
                        **search_kwargs)

    # Extraer datos para el grafo visual
    nodes = []
    edges = []
    seen_ids = set()

    # Solo generamos grafo si es búsqueda híbrida (SIMILARITY_SEARCH)
    if strategy == "SIMILARITY_SEARCH":
        for item in result.retriever_result.items:
            meta = item.metadata
            article_id = meta.get("id")
            title = meta.get("Title", "Sin Título")

            # 1. Nodo Artículo
            if article_id not in seen_ids:
                nodes.append({
                    "id": article_id,
                    "label": title[:40],
                    "color": "#FF4B4B"
                })
                seen_ids.add(article_id)

            # 2. Relaciones con Autores
            for author in meta.get("Authors", []):
                if author not in seen_ids:
                    nodes.append({
                        "id": author,
                        "label": author,
                        "color": "#1C83E1"
                    })
                    seen_ids.add(author)
                edges.append({
                    "source": author,
                    "target": article_id,
                    "label": "AUTHOR"
                })

            # 3. Relaciones con Keywords
            for kw in meta.get("Keywords", []):
                if kw not in seen_ids:
                    nodes.append({"id": kw, "label": kw, "color": "#00C04A"})
                    seen_ids.add(kw)
                edges.append({
                    "source": article_id,
                    "target": kw,
                    "label": "KEYWORD"
                })

    return {
        "response": result.answer,
        "used_context": result.retriever_result.items,
        "nodes": nodes,
        "edges": edges
    }
