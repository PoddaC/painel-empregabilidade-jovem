"""
planejar.py - decisao A: planejar um programa. Em que estado, e PARA O QUE qualificar.

A pergunta do projeto desde o TP1 ("quais setores devem ser priorizados na
qualificacao de jovens?"), respondida com o Novo Caged: no estado escolhido,
os setores que mais contrataram jovens de 18 a 24 anos, os cargos de entrada
e quais setores crescem E contratam jovem. O painel aponta o setor; o curso,
quem escolhe e a ONG (Project Charter, secao 1).

Le so arquivos do repositorio (sem a API): funciona no link publicado.
"""

import streamlit as st

from comum import escolher_lugar
from graficos import dispersao_setores, setores_jovens
from src.data_access import carregar_caged, carregar_ibge
from src.indicadores import milhar, pct, resumo_ibge
from src.indicadores_caged import reais, resumo_caged

st.title("Planejar um programa")
st.caption("Em que setores e cargos o emprego com carteira mais contratou jovens de 18 a 24 anos, "
           "estado por estado. O painel aponta o setor; o curso, quem escolhe é a sua organização.")

caged_uf, caged_oc, fonte_caged = carregar_caged()
c = resumo_caged(caged_uf, caged_oc)
ibge, _ = carregar_ibge()
r = resumo_ibge(ibge)

if c is None:
    st.warning("Os microdados do Novo Caged ainda não foram coletados. Rode: `python -m src.coletar_caged_micro`")
    st.stop()

col_sel, _ = st.columns([1, 2])
with col_sel:
    lugar = escolher_lugar(c["lugares"])
t = c["total"][lugar]
setores = c["setores"].get(lugar, [])
cargos = c["cargos"].get(lugar, [])

# --- 1. o estado em quatro numeros ---------------------------------------
taxa = None
if r:
    taxa = r["brasil"]["18 a 24 anos"] if lugar == "Brasil" else dict(r["ufs"]).get(lugar)
m = st.columns(4)
m[0].metric("Desocupação · 18 a 24 anos", pct(taxa),
            help=f"IBGE, {r['periodo'] if r else ''}: procurou trabalho e não achou.")
m[1].metric("Jovens de 18 a 24 contratados", milhar(t["contratacoes_18_24"]),
            help=f"Contratações com carteira de jovens de 18 a 24 anos, de {c['janela']}.")
m[2].metric("Jovens nas contratações", pct(t["pct_jovem"]),
            help="De cada 100 contratações com carteira (todas as idades), quantas foram de 18 a 24 anos.")
m[3].metric("Salário médio de admissão · 18 a 24", reais(t["salario_jovem"]),
            help="Média do salário de admissão dos jovens contratados, nos 12 meses.")

if setores and cargos:
    s0, c0 = setores[0], cargos[0]
    um_em = round(100 / s0["pct_jovem"]) if s0["pct_jovem"] else None
    st.markdown(
        f"Em **{lugar}**, de {c['janela']}, **{milhar(t['contratacoes_18_24'])} jovens de 18 a 24 anos** foram "
        f"contratados com carteira. Quem mais contratou foi **{s0['secao']}**: {milhar(s0['contratacoes_18_24'])} "
        f"jovens" + (f", cerca de 1 em cada {um_em} contratados do setor" if um_em else "") + ". "
        f"O cargo que mais recebeu jovens foi **{c0[0]}**, com salário médio de admissão de {reais(c0[2])}."
    )

# --- 2. onde os jovens entram, e em que cargos ---------------------------
st.subheader("Onde os jovens estão entrando")
col_s, col_c = st.columns([3, 2], gap="large")
with col_s:
    st.markdown("**Setores que mais contrataram jovens de 18 a 24 anos**")
    if setores:
        setores_jovens(setores, n=6)
    else:
        st.caption("Sem setores com contratações suficientes neste estado.")
with col_c:
    st.markdown("**Cargos de entrada** · os que mais contrataram jovens")
    if cargos:
        st.dataframe(
            [{"Cargo": nome, "Jovens contratados": n, "Salário médio": reais(sal)} for nome, n, sal in cargos[:8]],
            hide_index=True, width="stretch",
            column_config={"Jovens contratados": st.column_config.NumberColumn(format="localized")})
        st.caption("Os cargos são uma pista para escolher o curso: vendedor e repositor apontam para varejo, "
                   "auxiliar de escritório para rotinas administrativas, e assim por diante.")

# --- 3. cresce e contrata jovem ------------------------------------------
st.subheader("Cresce e contrata jovem")
st.markdown(
    "Cada ponto é um setor. Para a **direita**, mais vagas abertas em 12 meses (todas as idades); para "
    "**cima**, mais jovens de 18 a 24 entre os contratados. Em **laranja**, os setores que **crescem e "
    "contratam jovem acima da média** do estado: onde um curso tem mais chance de virar emprego."
)
media = t["pct_jovem"]
if setores:
    dispersao_setores(setores, media)
    quadrante = sorted((s for s in setores if s["saldo"] > 0 and s["pct_jovem"] > media),
                       key=lambda s: s["contratacoes_18_24"], reverse=True)
    nomes = ", ".join(f"**{s['secao']}** ({pct(s['pct_jovem'])})" for s in quadrante[:4]) or "nenhum setor"
    st.markdown(f"Em {lugar}, a média é de **{pct(media)}** de jovens nas contratações. "
                f"Crescem e contratam jovem acima disso: {nomes}.")

st.divider()
c1, c2 = st.columns(2)
with c1:
    st.page_link("paginas/orientar.py", label="Tem um jovem específico em mente? Orientar um jovem", icon="🧭")
with c2:
    st.page_link("paginas/conversa.py", label="Quer perguntar do seu jeito? Pergunte à IA", icon="💬")
st.caption(
    f"Fonte: {fonte_caged}, microdados de {c['janela']}, sem ajustes; desocupação: IBGE. O Caged cobre só "
    "emprego com carteira e mostra onde houve contratações: não diz quem é o melhor candidato nem garante vaga. "
    "Setores com poucas contratações no estado ficam de fora."
)
