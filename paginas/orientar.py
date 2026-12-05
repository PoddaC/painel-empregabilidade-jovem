"""
orientar.py - decisao B: orientar UM jovem. O perfil dele cruzado com o Novo Caged.

Campos fechados (UF, idade, escolaridade, deficiencia, restricoes declaradas),
nada de nome nem texto livre, e o perfil nao e gravado. O Python calcula os
fatos (src/perfil.py); o modelo online descreve o que cada cargo costuma
exigir e marca com ⚠️ o que conflita com o declarado, sem dizer que o jovem
"nao serve" (prompts/perfil_beneficiario.txt). Quem decide e a equipe.
"""

import streamlit as st

from comum import chaves_dos_secrets, sem_formula
from src import llm_api
from src import perfil as perfil_mod
from src.fatos import UFS

st.title("Orientar um jovem")
st.caption(
    "Descreva o perfil de **um** jovem e o painel cruza com as contratações do Novo Caged no estado. "
    "O assistente descreve o que cada cargo costuma exigir e marca o que conflita com o que foi declarado. "
    "**Quem decide é a equipe, com o jovem.**"
)

ufs = sorted(UFS.values())
lugar = st.session_state.get("lugar_caged")
with st.form("perfil_beneficiario"):
    c1, c2, c3 = st.columns(3)
    uf = c1.selectbox("Estado", ufs, index=ufs.index(lugar) if lugar in ufs else 0)
    idade = c2.number_input("Idade", min_value=14, max_value=24, value=19, step=1)
    escolaridade = c3.selectbox("Escolaridade", perfil_mod.ESCOLARIDADES, index=2)
    c4, c5 = st.columns([1, 2])
    deficiencia = c4.selectbox("Deficiência", ["Nenhuma"] + perfil_mod.DEFICIENCIAS)
    restricoes = c5.multiselect(
        "Restrições ou preferências declaradas pelo jovem", list(perfil_mod.RESTRICOES),
        format_func=lambda k: perfil_mod.RESTRICOES[k][:1].upper() + perfil_mod.RESTRICOES[k][1:])
    st.caption("Sem nome e sem texto livre. O perfil **não é gravado**: ao serviço de IA vai só o bloco "
               "de números calculado a partir dele (dá para ver abaixo, depois de enviar).")
    enviar = st.form_submit_button("Cruzar com os dados", type="primary")

if enviar:
    p = {"uf": uf, "idade": int(idade), "escolaridade": escolaridade,
         "deficiencia": None if deficiencia == "Nenhuma" else deficiencia, "restricoes": restricoes}
    chaves_dos_secrets()
    try:
        with st.spinner("Calculando o perfil nos dados e consultando o assistente..."):
            st.session_state.perfil_resultado = perfil_mod.gerar(p)
    except llm_api.LLMIndisponivel as e:
        st.warning("O assistente está indisponível agora ("
                   + "; ".join(f"{pr}: {m}" for pr, m in e.motivos.items()) + ").")

d = st.session_state.get("perfil_resultado")
if d:
    with st.container(border=True):
        st.markdown(sem_formula(d["texto"]))
        if d["numeros_sem_fonte"]:
            st.warning("Estes números não estão nos dados do painel: "
                       + ", ".join(d["numeros_sem_fonte"]) + ". Confira antes de usar.", icon="⚠️")
        st.caption(f"{d['provedor']} · {d['modelo']} · {d['segundos']:.1f} s"
                   + ("" if d["numeros_sem_fonte"] else " · números conferidos ✓")
                   + " · a descrição do dia a dia de cada cargo é típica, não vem dos dados")
    with st.expander("O que o assistente leu"):
        st.code(d["fatos"], language=None)
    if st.button("Limpar o perfil"):
        st.session_state.pop("perfil_resultado", None)
        st.rerun()

st.divider()
st.page_link("paginas/planejar.py", label="Ver o estado inteiro: Planejar um programa", icon="🎯")
st.caption("Fonte: Novo Caged (Ministério do Trabalho), microdados dos últimos 12 meses. Deficiência é dado "
           "sensível (LGPD): por isso os campos são fechados e nada é guardado.")
