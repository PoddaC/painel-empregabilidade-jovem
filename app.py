"""
app.py - roteador do Painel de Empregabilidade Jovem.

    streamlit run app.py

Cada pagina vive em paginas/; o que e compartilhado vive em comum.py.
O arquivo principal continua sendo este, entao nada muda no deploy.
"""

import sys
from pathlib import Path

# A RAIZ do projeto no caminho de import, para que as paginas achem o
# comum.py e o pacote src/. Quem normalmente faz isso e o proprio Streamlit,
# mas o comportamento varia entre versoes - entao a gente nao depende dele.
RAIZ = Path(__file__).resolve().parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import streamlit as st

st.set_page_config(page_title="Empregabilidade Jovem", layout="wide")

# ESTADO DE SESSAO: criado aqui no roteador, que roda a cada rerun ANTES da
# pagina escolhida. Assim qualquer pagina ja encontra o estado de pe.
if "enviadas" not in st.session_state:
    st.session_state.enviadas = []
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0

# Uma pergunta, uma pagina. O menu deixa de ser a listagem de uma pasta e
# vira codigo: titulo, icone e secoes sao decisao nossa - e cada pagina
# ganha um endereco proprio, que da para mandar por link.
# Secoes por DECISAO, nao por fonte de dado (revisao de 05/12/2026):
# - "Para decidir": o caminho de quem usa - onde agir, planejar um programa,
#   orientar um jovem, perguntar;
# - "Como foi feito": o metodo e as fontes, para quem quer auditar;
# - "Laboratorio de IA local": as noticias raspadas e o modelo que roda na
#   maquina (Etapas 4 e 8 do curso) - fora do caminho de quem decide.
pagina = st.navigation({
    "Para decidir": [
        st.Page("paginas/inicio.py", title="Início: onde agir", icon="🏠", default=True),
        st.Page("paginas/planejar.py", title="Planejar um programa", icon="🎯"),
        st.Page("paginas/orientar.py", title="Orientar um jovem", icon="🧭"),
        st.Page("paginas/conversa.py", title="Pergunte à IA", icon="💬"),
    ],
    "Como foi feito": [
        st.Page("paginas/ciclo.py", title="Do dado ao insight", icon="🔄"),
        st.Page("paginas/dados.py", title="Dados e método", icon="🗂️"),
    ],
    "Laboratório de IA local": [
        st.Page("paginas/noticias.py", title="Notícias", icon="📰"),
        st.Page("paginas/analise.py", title="Temas das notícias", icon="📊"),
        st.Page("paginas/analisador.py", title="Analisador (IA local)", icon="🤖"),
    ],
})

pagina.run()  # roda a pagina escolhida - e SO ela