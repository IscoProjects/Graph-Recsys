import streamlit as st
from streamlit_agraph import agraph, Node, Edge, Config
from core.database import verify_connection, driver
from core.logic import smart_search

# CONFIGURACIÓN DE PÁGINA
st.set_page_config(
    page_title="MediGraph · Knowledge Assistant",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded",
)


# VERIFICACIÓN DE CONEXIÓN
@st.cache_resource
def connect_db():
    if verify_connection():
        return True
    return False


db_ready = connect_db()

if not db_ready:
    st.error("No se pudo establecer conexión con la base de datos Neo4j")
    st.info(
        "Asegúrate de que Neo4j Desktop esté corriendo y las credenciales sean correctas."
    )
    st.stop()

# Inicializar estados si no existen
if "messages" not in st.session_state:
    st.session_state.messages = []

if "archive" not in st.session_state:
    st.session_state.archive = []

# --- BARRA LATERAL (SIDEBAR) ---
if "graph_expanded" not in st.session_state:
    st.session_state.graph_expanded = True

if "graph_data" not in st.session_state:
    st.session_state.graph_data = None

if "context_data" not in st.session_state:
    st.session_state.context_data = None

if "is_generating" not in st.session_state:
    st.session_state.is_generating = False

if "current_response" not in st.session_state:
    st.session_state.current_response = None

with st.sidebar:
    st.markdown("""
    <div style="padding: 1.2rem 0 0.8rem 0;">
        <div style="font-family:'Syne',sans-serif; font-weight:800; font-size:1.3rem;
                    background:linear-gradient(135deg,#00d2b4,#0078ff);
                    -webkit-background-clip:text; -webkit-text-fill-color:transparent;">
            MediGraph
        </div>
        <div style="font-size:0.7rem; color:rgba(255,255,255,0.3);
                    letter-spacing:0.12em; text-transform:uppercase; margin-top:2px;">
            Knowledge Assistant
        </div>
    </div>
    """,
                unsafe_allow_html=True)

    # Botón para Nueva Conversación
    if st.button("Iniciar Nueva Conversación", use_container_width=True):
        if st.session_state.messages:
            # Archivar la conversación actual antes de borrarla
            st.session_state.archive.append(st.session_state.messages)
            st.session_state.messages = []
            st.session_state.graph_expanded = True
            st.session_state.graph_data = None
            st.session_state.context_data = None
            st.rerun()

    st.title("Historial")

    st.divider()

    # Visualización de Conversaciones Archivadas
    if not st.session_state.archive:
        st.caption("No hay conversaciones archivadas aún.")
    else:
        for i, chat_pasado in enumerate(reversed(st.session_state.archive)):
            primer_mensaje = chat_pasado[0][
                "content"] if chat_pasado else "Chat vacío"
            idx_label = len(st.session_state.archive) - i
            with st.expander(f"#{idx_label} · {primer_mensaje[:22]}…"):
                for msg in chat_pasado:
                    role_icon = "🧑" if msg["role"] == "user" else "🤖"
                    st.caption(
                        f"{role_icon} **{msg['role'].upper()}:** {msg['content'][:120]}…"
                        if len(msg['content']) > 120 else
                        f"{role_icon} **{msg['role'].upper()}:** {msg['content']}"
                    )

# --- CUERPO PRINCIPAL (CHAT ACTIVO) ---
st.markdown("""
<div class="main-header">
    <div>
        <h1>Medi<span>Graph</span></h1>
    </div>
</div>
<div style="display:flex; align-items:center; gap:10px; margin-bottom:2rem;">
    <span>Sistema de recomendación científica: inteligencia artificial en salud</span>
</div>
""",
            unsafe_allow_html=True)

# Mensaje de bienvenida si no hay mensajes
if not st.session_state.messages:
    st.markdown("""
    <div style="
        background: rgba(0,210,180,0.04);
        border: 1px solid rgba(0,210,180,0.12);
        border-radius: 14px;
        padding: 1.8rem 2rem;
        margin-bottom: 1.5rem;
    ">
        <div style="font-family:'Syne',sans-serif; font-size:1rem; font-weight:700;
                    color:rgba(255,255,255,0.85); margin-bottom:0.6rem;">
            ¿En qué puedo ayudarte hoy?
        </div>
        <div style="font-size:0.88rem; color:rgba(255,255,255,0.4); line-height:1.7;">
            Puedo recomendar artículos científicos por área temática, autor, país o palabras clave. Mi base de conocimiento contiene información relacionada a inteligencia artificial y salud, desde 2015 a 2025, de los países: Ecuador, Peru, Colombia, Chile, Mexico y Argentina
        </div>
        <div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:1.2rem;">
            <span style="background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.1);
                         border-radius:20px; padding:5px 14px; font-size:0.75rem;
                         color:rgba(255,255,255,0.5);">🦷 Inteligencia artificial aplicada en odontología</span>
            <span style="background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.1);
                         border-radius:20px; padding:5px 14px; font-size:0.75rem;
                         color:rgba(255,255,255,0.5);">💊 Visión por computadora en salud</span>
            <span style="background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.1);
                         border-radius:20px; padding:5px 14px; font-size:0.75rem;
                         color:rgba(255,255,255,0.5);">📄 ¿Qué estudios a publicado [autor]?</span>
            <span style="background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.1);
                         border-radius:20px; padding:5px 14px; font-size:0.75rem;
                         color:rgba(255,255,255,0.5);">🔬 Estudios de [Ecuador]</span>
        </div>
    </div>
    """,
                unsafe_allow_html=True)

# Historial del chat activo
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

## -----------------------------
# BLOQUE DE GENERACIÓN (CONTROLADO)
# -----------------------------
if st.session_state.is_generating:

    with st.chat_message("assistant"):
        placeholder = st.empty()

        with st.spinner("Consultando el grafo y preparando la respuesta..."):
            try:
                # Última pregunta del usuario
                last_user_message = st.session_state.messages[-1]["content"]

                resultado = smart_search(last_user_message)
                respuesta = resultado["response"]

                # Mostrar respuesta SOLO cuando esté lista
                placeholder.markdown(respuesta)

                # Guardar en historial
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": respuesta
                })

                # Guardar datos del grafo
                st.session_state.graph_data = ({
                    "nodes": resultado["nodes"],
                    "edges": resultado["edges"]
                } if resultado.get("nodes") else None)

                # Guardar contexto
                st.session_state.context_data = (resultado["used_context"] if
                                                 resultado.get("used_context")
                                                 else None)

            except Exception as e:
                placeholder.error(
                    f"⚠️ Error al procesar la consulta: {str(e)}")

        # Finalizar generación
        st.session_state.is_generating = False
        st.session_state.current_response = None

        # 🔥 Rerun limpio (clave)
        st.rerun()

# -----------------------------
# INPUT DEL USUARIO
# -----------------------------
if not st.session_state.is_generating:
    if prompt := st.chat_input("Escribe tu consulta aquí..."):

        # 🔥 Limpiar estado visual previo (evita “arrastre” de datos)
        st.session_state.graph_data = None
        st.session_state.context_data = None

        # Guardar mensaje del usuario
        st.session_state.messages.append({"role": "user", "content": prompt})

        # Activar generación
        st.session_state.is_generating = True
        st.session_state.current_response = None

        # 🔥 Rerun para iniciar ciclo limpio
        st.rerun()

if st.session_state.graph_data:
    st.session_state.graph_expanded = True
    with st.expander("🔗 Mapa de relaciones científicas",
                     expanded=st.session_state.graph_expanded):
        st.markdown("<div class='graph-wrapper'>", unsafe_allow_html=True)
        nodes = [
            Node(
                id=n["id"],
                label=n["label"],
                color=n["color"],
                size=18,
                font={
                    "color": "#ffffff",
                    "size": 13
                },
            ) for n in st.session_state.graph_data["nodes"]
        ]
        edges = [
            Edge(
                source=e["source"],
                target=e["target"],
                label=e["label"],
                color={"color": "rgba(0,210,180,0.4)"},
            ) for e in st.session_state.graph_data["edges"]
        ]

        config = Config(
            width=800,
            height=480,
            directed=True,
            physics=True,
            nodeHighlightBehavior=True,
            highlightColor="#00d2b4",
            collapsible=False,
            node={"labelProperty": "label"},
            link={
                "labelProperty": "label",
                "renderLabel": True
            },
        )

        _ = agraph(nodes=nodes, edges=edges, config=config)

        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown(
            "<div style='font-size:0.72rem; color:rgba(255,255,255,0.25);"
            "text-align:center; padding-top:6px;'>"
            "Haz scroll para hacer zoom · Arrastra los nodos para reorganizar"
            "</div>",
            unsafe_allow_html=True)

# Opcional: Mostrar fuentes o contexto en un expansor
if st.session_state.context_data:
    with st.expander("📚 Ver fuentes del grafo consultadas"):
        for i, item in enumerate(st.session_state.context_data, 1):
            st.markdown(
                f"<div style='font-size:0.8rem; color:rgba(255,255,255,0.5);"
                f"border-left:2px solid rgba(0,210,180,0.3);"
                f"padding-left:10px; margin-bottom:8px;'>"
                f"<b style='color:rgba(0,210,180,0.7);'>#{i}</b> {item.content}"
                f"</div>",
                unsafe_allow_html=True)
