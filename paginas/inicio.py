"""
inicio.py - a porta de entrada: as duas decisoes no alto, os dados logo abaixo.

Quem abre o painel le o problema em UMA frase (o jovem procura e nao acha
mais que a media, e isso varia muito entre estados), escolhe uma de duas
decisoes - planejar um programa (estado inteiro) ou orientar um jovem (um
perfil) - e, abaixo, encontra os numeros e o ranking que sustentam a escolha. Antes daqui havia tambem a serie no tempo, o Caged e tres
atalhos na mesma tela: informacao demais de uma vez (revisao de 05/12/2026).
A serie foi para "Dados e metodo"; o Caged, para "Planejar um programa".
"""

import streamlit as st

from comum import chaves_dos_secrets, sem_formula
from graficos import metricas_jovens, ranking_ufs
from src import leitura, llm_api
from src.data_access import carregar_caged, carregar_ibge
from src.indicadores import pct, resumo_ibge
from src.indicadores_caged import resumo_caged


# Cache por 24 h, compartilhado entre visitantes: os fatos so mudam quando o
# IBGE e coletado de novo (a cada trimestre), entao nao ha por que pagar uma
# chamada ao modelo a cada visita. Se o modelo falhar, a excecao NAO e
# guardada no cache - a proxima visita tenta de novo.
@st.cache_data(ttl=24 * 3600, show_spinner=False)
def leitura_do_ranking(fatos):
    return leitura.gerar(fatos)


def mostrar_leitura(r):
    st.subheader("O que o gráfico diz")
    chaves_dos_secrets()
    fatos = leitura.fatos_do_ranking(r)
    try:
        with st.spinner("O assistente está lendo o gráfico..."):
            d = leitura_do_ranking(fatos)
    except llm_api.LLMIndisponivel:
        st.caption("A leitura escrita pelo assistente está indisponível agora "
                   "(sem chave do modelo online ou o serviço não respondeu). O gráfico vale igual.")
        return
    with st.container(border=True):
        st.markdown(sem_formula(d["texto"]))
        if d["numeros_sem_fonte"]:
            st.warning("Estes números não estão nos dados do painel: "
                       + ", ".join(d["numeros_sem_fonte"]) + ". Confira no gráfico.", icon="⚠️")
        st.caption(f"Escrito por IA ({d['provedor']} · {d['modelo']}) a partir dos números do gráfico"
                   + ("" if d["numeros_sem_fonte"] else " · números conferidos ✓"))
    with st.expander("O que o assistente leu"):
        st.code(fatos, language=None)


def porta(pagina, titulo, texto, icone, rotulo):
    """Uma das duas decisoes do painel, em destaque."""
    with st.container(border=True):
        st.markdown(f"### {icone} {titulo}")
        st.markdown(texto)
        st.page_link(pagina, label=rotulo, icon="➡️")


st.title("Painel de Empregabilidade Jovem")
st.caption("Para ONGs de empregabilidade juvenil e quem as financia: **onde** agir e **para o quê** "
           "qualificar jovens. ODS 8 (metas 8.5, 8.6 e 8.b).")

ibge, fonte_ibge = carregar_ibge()
r = resumo_ibge(ibge)
caged_uf, caged_oc, fonte_caged = carregar_caged()
c = resumo_caged(caged_uf, caged_oc)

# --- 1. as duas decisoes, logo no alto ---
st.subheader("O que você quer decidir?")
p1, p2 = st.columns(2, gap="large")
with p1:
    porta("paginas/planejar.py", "Planejar um programa",
          "Escolha um estado e veja **para o quê qualificar**: os setores que mais contratam jovens, "
          "os cargos de entrada e quais crescem e contratam jovem.",
          "🎯", "Planejar um programa")
with p2:
    porta("paginas/orientar.py", "Orientar um jovem",
          "Descreva o perfil de **um** jovem (estado, idade, escolaridade, restrições) e veja onde jovens "
          "assim foram contratados e o que cada cargo costuma exigir. Sem nome, nada é gravado.",
          "🧭", "Orientar um jovem")
st.page_link("paginas/conversa.py", label="Prefere perguntar do seu jeito? Pergunte à IA, só com os dados do painel",
             icon="💬")

st.divider()

# --- 2. os dados que sustentam a escolha: onde agir ---
if r is None:
    st.warning("Os dados do IBGE ainda não foram coletados. Rode: `python -m src.coletar_ibge`")
else:
    st.subheader("Onde agir")
    metricas_jovens(r)
    jovens, total = r["brasil"]["18 a 24 anos"], r["brasil"]["total"]
    maior, menor = r["ufs"][0], r["ufs"][-1]
    vezes = f"{jovens / total:.1f}".replace(".", ",")
    st.markdown(
        f"No {r['periodo']}, o jovem de 18 a 24 anos ficou desocupado **{vezes} vezes** mais que a "
        f"média ({pct(jovens)} contra {pct(total)}). Entre os estados, vai de **{pct(menor[1])}** em "
        f"{menor[0]} a **{pct(maior[1])}** em {maior[0]}: um programa nacional uniforme não atende "
        "igual a todos."
    )
    col_uf, col_txt = st.columns([1, 1], gap="large")
    with col_uf:
        st.caption(f"Desocupação de 18 a 24 anos, por UF, {r['periodo']}. Em laranja, os estados acima do Brasil.")
        ranking_ufs(r)
    with col_txt:
        mostrar_leitura(r)

with st.expander("Sobre o painel: o problema e para quem ele é"):
    st.markdown(
        """
**O problema.** Organizações de empregabilidade juvenil e quem as financia precisam
decidir **onde** e **para o quê** qualificar jovens, e costumam decidir sem dado.
O painel aponta o estado e o setor; o curso, quem escolhe é a organização.

**As perguntas que o painel responde.**
1. **Onde o desemprego jovem é maior?** Por estado e faixa de idade (IBGE): nesta página.
2. **Para o quê qualificar?** Os setores e cargos que mais contratam jovens com carteira, por estado (Novo Caged): em *Planejar um programa*. Para **um** jovem: em *Orientar um jovem*.
3. **E se eu quiser perguntar do meu jeito?** O assistente responde em português, só com os números do painel, e lembra da conversa.

**Para quem.** Coordenação e analistas de ONGs de empregabilidade; a direção ou o
financiador (inclusive a área de ESG de empresas) que aprova um programa; e, ao fim
da linha, jovens de 14 a 24 anos.

**Como foi feito.** Os dados, o método e o laboratório de IA local (notícias lidas por
um modelo que roda na máquina) estão nas seções do menu ao lado.
"""
    )

st.caption(f"Fontes: {fonte_ibge} · {fonte_caged}")
