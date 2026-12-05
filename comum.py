"""
comum.py - o que mais de uma pagina usa.

"""

import streamlit as st

from src import cliente_api
from src.data_access import carregar_noticias, id_da_noticia

CAMPOS = ["titulo", "editoria", "ano_mes", "url"]


def sem_formula(texto):
    """
    O Markdown do Streamlit le o que esta entre dois '$' como formula (LaTeX):
    "R$ 1.653 ... R$ 1.631" virava letra de codigo. Escapa o '$' do texto que
    o modelo escreveu antes de mostrar.
    """
    return (texto or "").replace("$", r"\$")


def chaves_dos_secrets():
    """
    No Streamlit Cloud as chaves do modelo online vem dos secrets; copia para o
    ambiente, onde src/llm_api le. Usado pela Conversa e pela leitura da Inicio.
    """
    import os
    try:
        for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "PAINEL_LLM_ORDEM", "PAINEL_GROQ_MODELO", "PAINEL_GEMINI_MODELO"):
            if k in st.secrets:
                os.environ.setdefault(k, str(st.secrets[k]))
    except Exception:  # sem secrets.toml (rodando local): o .env ja foi lido por llm_api
        pass


# -------------------------------------------------------------------
# CACHE com prazo de 30 s: se a API cair ou voltar, o painel percebe.
# Pede os dados a API; se ela nao responder, le o disco e avisa.
# -------------------------------------------------------------------
@st.cache_data(ttl=30, show_spinner=False)
def obter_noticias_coletadas():
    """Devolve (lista, fonte, via) - via e 'api' ou 'disco'."""
    try:
        return cliente_api.listar_noticias(), "API do projeto (GET /noticias)", "api"
    except (cliente_api.APIForaDoAr, cliente_api.FalhaDaAPI):
        noticias, fonte = carregar_noticias()
        lidas = [{**n, "id": id_da_noticia(n), "origem": "coletada",
                  "tem_texto": bool(n.get("arquivo_texto"))} for n in noticias]
        return lidas, fonte + ", lida dos arquivos do projeto", "disco"


def obter_todas():
    """
    Devolve (lista, fonte) com o acervo e as enviadas pelo usuario nesta
    sessao, cada linha marcada com sua origem (coletada, via_api, enviada).

    A origem importa: dado sem procedencia ninguem audita - e e isso que o
    Data Summary Report cobra.
    """
    noticias, fonte, via = obter_noticias_coletadas()
    enviadas = [{**n, "origem": "enviada"} for n in st.session_state.enviadas]
    if via == "api":
        st.sidebar.caption("Dados: via API do projeto")
    else:
        # Vale para os dois casos: o link publicado (onde a API nao roda) e a
        # maquina de quem esqueceu de ligar a API.
        st.sidebar.caption(
            "Rodando sem a API do projeto: tudo funciona, menos o Analisador "
            "(IA local), que precisa de `uvicorn api.main:app` na máquina."
        )
    return noticias + enviadas, fonte


def guarda_sem_dados(todas):
    """Se nao ha dado nenhum, nao adianta desenhar o resto da pagina."""
    if not todas:
        st.warning(
            "Ainda não há notícias coletadas. Rode a coleta no terminal, "
            "a partir da raiz do projeto:\n\n"
            "```\npython -m src.coletar\n```"
        )
        st.stop()


def filtros_sidebar(todas):
    """
    Os filtros na BARRA LATERAL, porque sao compartilhados: a tabela, a nuvem
    e as estatisticas olham todas o mesmo recorte.

    O detalhe que faz o filtro ATRAVESSAR as paginas: o valor NAO mora numa
    chave de widget. O Streamlit limpa o estado dos widgets quando voce troca
    de pagina - entao um selectbox com key='f_editoria' volta ao padrao na
    pagina seguinte (medido: escolhi 'cultura', fui para a Analise, e voltou
    para '(todas)').

    Por isso o valor vive numa chave COMUM do session_state, que o Streamlit
    nao limpa, e o widget e semeado a partir dela com index=/value=.
    """
    st.sidebar.header("Filtros")

    editorias = sorted({n["editoria"] for n in todas})
    opcoes = ["(todas)"] + editorias

    # GUARDA: a editoria guardada pode nao existir mais na lista - por exemplo
    # se o usuario enviou um CSV e depois limpou as enviadas.
    if st.session_state.get("filtro_editoria") not in opcoes:
        st.session_state["filtro_editoria"] = "(todas)"

    escolhida = st.sidebar.selectbox(
        "Editoria",
        opcoes,
        index=opcoes.index(st.session_state["filtro_editoria"]),
    )
    st.session_state["filtro_editoria"] = escolhida

    busca = st.sidebar.text_input(
        "Buscar no título",
        value=st.session_state.get("filtro_busca", ""),
        placeholder="ex: desemprego, vagas...",
    )
    st.session_state["filtro_busca"] = busca

    filtradas = todas
    if escolhida != "(todas)":
        filtradas = [n for n in filtradas if n["editoria"] == escolhida]
    if busca.strip():
        termo = busca.lower().strip()
        filtradas = [n for n in filtradas if termo in n["titulo"].lower()]

    st.sidebar.caption(f"{len(filtradas)} de {len(todas)} notícias no recorte.")
    return filtradas


def escolher_lugar(lugares, rotulo="Estado"):
    """
    O estado (ou o Brasil) que a Inicio e a "Do dado ao insight" mostram do
    Novo Caged. Mesmo truque dos filtros acima: o valor mora numa chave COMUM
    do session_state, para a escolha atravessar as paginas.
    """
    if st.session_state.get("lugar_caged") not in lugares:
        st.session_state["lugar_caged"] = "Brasil"
    escolhido = st.selectbox(rotulo, lugares, index=lugares.index(st.session_state["lugar_caged"]))
    st.session_state["lugar_caged"] = escolhido
    return escolhido

