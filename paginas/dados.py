"""
dados.py - de onde vem o dado, e por onde o usuario acrescenta o dele.

Primeiro as fontes (o que o painel usa), depois as ferramentas de envio.
O ranking das UFs mora na Inicio; aqui fica a serie completa e a tabela.

"""

import csv
import io

import streamlit as st

from comum import CAMPOS, obter_noticias_coletadas, obter_todas, guarda_sem_dados
from src import cliente_api
from graficos import serie_jovens
from src.data_access import CSV_CAGED_SERIE_SETOR, carregar_caged, carregar_ibge
from src.indicadores import milhar, resumo_ibge
from src.indicadores_caged import reais, resumo_caged, sinal

PAGINA_CAGED = ("https://www.gov.br/trabalho-e-emprego/pt-br/acesso-a-informacao/acoes-e-programas/"
                "programas-projetos-acoes-obras-e-atividades/estatisticas-trabalho/novo-caged")
PAGINA_MICRODADOS = ("https://www.gov.br/trabalho-e-emprego/pt-br/acesso-a-informacao/acoes-e-programas/"
                     "programas-projetos-acoes-obras-e-atividades/estatisticas-trabalho/microdados-rais-e-caged")


def ler_csv_upload(arquivo):
    """Le o CSV enviado. Retorna (lista, erro). Valida na BORDA, nunca levanta."""
    try:
        bruto = arquivo.getvalue().decode("utf-8")
    except UnicodeDecodeError:
        return [], "O arquivo não está em UTF-8. Salve o CSV como UTF-8 e tente de novo."

    linhas = list(csv.DictReader(io.StringIO(bruto)))
    if not linhas:
        return [], "O CSV está vazio."
    if "titulo" not in linhas[0]:
        return [], "O CSV precisa ter ao menos a coluna 'titulo'."

    noticias = []
    for l in linhas:
        n = {c: (l.get(c) or "").strip() for c in CAMPOS}
        if not n["editoria"]:
            n["editoria"] = "n/d"
        if not n["ano_mes"]:
            n["ano_mes"] = "n/d"
        if n["titulo"]:
            noticias.append(n)

    if not noticias:
        return [], "Nenhuma linha com título válido no CSV."
    return noticias, None


def chave(n):
    """Chave de deduplicacao: usa a url, e cai no titulo se a url faltar."""
    return n["url"] or n["titulo"]


st.title("Dados e método")
st.caption("De onde vem cada número do painel, como foi tratado, e como acrescentar os seus dados.")

todas, fonte = obter_todas()
guarda_sem_dados(todas)

# -------------------------------------------------------------------
# FONTES
# IBGE coletado pela API (python -m src.coletar_ibge). Antes (TP2 a TP4)
# aqui havia uma lista digitada no codigo, com legenda dizendo "via API".
# Agora: ou o dado coletado, ou um aviso - nunca numero de exemplo.
# -------------------------------------------------------------------
st.header("As fontes")

st.subheader("Desocupação por idade · IBGE")
ibge, fonte_ibge = carregar_ibge()
r = resumo_ibge(ibge)
if r is None:
    st.warning("Os dados do IBGE ainda não foram coletados nesta máquina. Rode, a partir da raiz "
               "do projeto:\n\n```\npython -m src.coletar_ibge\n```")
else:
    st.markdown(
        "PNAD Contínua trimestral, tabela 4094, pela **API de agregados do IBGE** (aberta, sem chave). "
        "**Desocupado** é quem procurou trabalho e não achou; quem só estuda não entra na conta. "
        "Por isso a taxa não mede os jovens \"nem-nem\" que desistiram de procurar."
    )
    serie_jovens(r, grupos=("14 a 17 anos", "18 a 24 anos", "total"))
    with st.expander(f"Tabela completa ({len(ibge)} linhas: trimestre, lugar e grupo de idade)"):
        st.dataframe(ibge, width="stretch", hide_index=True)
    st.caption(f"Fonte: {fonte_ibge}. Coletado em {r['coletado_em'][:10]}.")

st.subheader("Emprego com carteira · Novo Caged (MTE)")
caged_uf, caged_oc, fonte_caged = carregar_caged()
c = resumo_caged(caged_uf, caged_oc)
if c is None:
    st.warning("Os microdados do Novo Caged ainda não foram coletados nesta máquina. Rode, a partir da raiz "
               "do projeto:\n\n```\npython -m src.coletar_caged_micro\n```")
else:
    t = c["total"]["Brasil"]
    # A conferencia de 12 meses vem da serie COM ajustes das planilhas (Tabela 6.1).
    saldo_12m_planilha = None
    if CSV_CAGED_SERIE_SETOR.exists():
        with CSV_CAGED_SERIE_SETOR.open(encoding="utf-8") as f:
            serie = [l for l in csv.DictReader(f) if l["setor"] == "Total"]
        ultimos = sorted(serie, key=lambda l: l["competencia"])[-c["meses"]:]
        saldo_12m_planilha = sum(int(l["saldo"]) for l in ultimos)
    st.markdown(
        f"Todo admitido ou desligado com carteira assinada, informado pelas empresas ao Ministério do Trabalho. "
        f"O painel usa **{c['meses']} meses, de {c['janela']}**, por dois caminhos oficiais:\n\n"
        f"- **Planilhas mensais** ([página do Novo Caged]({PAGINA_CAGED})): saldo de vagas por UF e setor. "
        "Uma por mês, baixada à mão; `python -m src.coletar_caged` lê todas.\n"
        f"- **Microdados** ([PDET]({PAGINA_MICRODADOS}), por FTP): uma linha por contratação ou desligamento, "
        f"com idade, setor, UF, escolaridade, cargo (CBO), salário e deficiência. São {milhar(t['contratacoes'])} "
        f"contratações em {c['meses']} meses.\n\n"
        "**Como os microdados viram os números do painel** (`python -m src.coletar_caged_micro`, ~8 min):\n"
        "1. **Baixa** pelo FTP do MTE um arquivo compactado por mês (`CAGEDMOV<AAAAMM>.7z`, ~50 MB). Tudo é "
        "baixado antes de processar, porque o servidor derruba conexão parada.\n"
        "2. **Descompacta** um mês por vez numa pasta temporária (~450 MB de texto, ~4 milhões de linhas).\n"
        "3. **Conta** por estado e setor: contratações, desligamentos e saldo; quantos tinham 14 a 17 e 18 a 24 "
        "anos; aprendizes; pessoas com deficiência; salário de admissão dos jovens; os cargos (CBO) que mais "
        "contrataram jovens; e as contratações de jovens por escolaridade e deficiência (para Orientar um jovem).\n"
        "4. **Apaga** o texto descompactado: só os totais vão para o repositório (3 CSVs, ~2,6 MB).\n"
        "5. **Confere** o saldo de cada mês, somado por estado, contra a planilha oficial do mesmo mês.\n\n"
        "**Por que não por API nem raspagem:** o Caged não tem API, e o painel oficial é um Power BI, em que os "
        "números nem existem no HTML. Os arquivos oficiais são o caminho mais simples e confiável."
    )
    st.markdown(
        "**Conferências:**\n"
        f"- o saldo de cada um dos {c['meses']} meses dos microdados, somado por UF, é **igual** ao das planilhas oficiais;\n"
        + (f"- a soma de {c['meses']} meses no Brasil na série com ajustes das planilhas "
           f"({sinal(saldo_12m_planilha) if saldo_12m_planilha is not None else '—'}) bate com a coluna "
           "\"últimos 12 meses\" do próprio MTE;\n")
        +
        "- dois problemas do MTE ficaram registrados: a planilha de out/2025 tem o título \"setembro\" (o coletor "
        "usa o mês da série, não o do título) e em fev/2026 a soma das UFs em Serviços fica 8 vagas abaixo do total."
    )
    st.markdown(
        "**Limites:** só emprego **com carteira** (informal e autônomo não entram); dados **sem ajustes** "
        "(declarações no prazo); de 14 a 17 anos, quase só **aprendizes**. O campo \"primeiro emprego\" existe no "
        "layout, mas desde o eSocial vem como \"tipo ignorado\", e o de tamanho do estabelecimento está suspenso "
        "pelo MTE: nenhum dos dois é usado."
    )
    with st.expander(f"Tabela: Brasil por setor, {c['janela']}"):
        st.dataframe([{
            "Setor": s["secao"], "Contratações": s["contratacoes"], "Jovens 18-24 contratados": s["contratacoes_18_24"],
            "Jovens 18-24 (%)": round(s["pct_jovem"], 1), "Salário de admissão 18-24": reais(s["salario_jovem"]),
            "Saldo (todas as idades)": s["saldo"], "Saldo 18-24": s["saldo_18_24"],
            "Aprendizes": s["aprendizes"], "Pessoas com deficiência": s["contratacoes_pcd"],
        } for s in c["setores"]["Brasil"]], hide_index=True, width="stretch")
    st.caption(f"Fonte: {fonte_caged}. Coletado em {c['coletado_em'][:10]}.")

st.subheader("Notícias de emprego · Agência Brasil")
st.markdown(
    f"{len([n for n in todas if n.get('origem') == 'coletada'])} notícias da tag *emprego*, por **raspagem** do "
    "HTML (licença Creative Commons), com o texto integral de cada matéria. Tendência e setor foram "
    "rotulados à mão em todas, como gabarito para escolher o modelo do Analisador."
)
st.caption(f"Fonte: {fonte}")

st.info("O detalhamento completo (dicionário de dados, limpeza, linhagem até a IA e a conversa como "
        "dado pessoal) está em `docs/data_summary_report.md`, no repositório.", icon="📄")

st.divider()

# -------------------------------------------------------------------
# ACRESCENTE SEUS DADOS
# -------------------------------------------------------------------
st.header("Acrescente seus dados")

# Upload: vale so para esta sessao.
st.subheader("Acrescentar notícias por CSV")
st.caption(
    "O CSV precisa ter ao menos a coluna 'titulo'. As colunas editoria, "
    "ano_mes e url são opcionais. O que você enviar vale só para esta sessão."
)

enviado = st.file_uploader(
    "Escolha um CSV",
    type="csv",
    key=f"uploader_{st.session_state.uploader_key}",
)

if enviado is not None:
    novas, erro = ler_csv_upload(enviado)
    if erro:
        st.error(erro)
    else:
        # O uploader devolve o MESMO arquivo a cada rerun. Sem deduplicar,
        # 3 linhas virariam 6 no proximo clique.
        ja_tenho = {chave(n) for n in st.session_state.enviadas}
        adicionar = [n for n in novas if chave(n) not in ja_tenho]
        st.session_state.enviadas.extend(adicionar)
        st.success(f"{len(novas)} lidas · {len(adicionar)} novas adicionadas.")

if st.session_state.enviadas:
    st.info(f"{len(st.session_state.enviadas)} notícias enviadas nesta sessão.")
    if st.button("Limpar enviadas"):
        st.session_state.enviadas = []
        st.session_state.uploader_key += 1  # troca a key = zera o uploader
        st.rerun()


# -------------------------------------------------------------------
# ENVIO PELA API - diferente do upload: a noticia fica GRAVADA no acervo
# (data/processed/noticias_via_api.csv). O painel pede; quem valida e
# grava e a API. O painel so diz "gravada" quando a API disser.
# -------------------------------------------------------------------
st.subheader("Enviar uma notícia ao acervo (pela API)")
st.caption(
    "Diferente do upload acima, que vale só para esta sessão: a notícia "
    "enviada aqui é validada e gravada pela API, e passa a aparecer para "
    "todos, com origem 'via_api'."
)

with st.form("enviar_noticia", clear_on_submit=False):
    titulo = st.text_input("Título (mínimo 10 caracteres)")
    c1, c2 = st.columns(2)
    editoria = c1.text_input("Editoria", placeholder="economia")
    ano_mes = c2.text_input("Ano-mês", placeholder="2026-11")
    url = st.text_input("Endereço da matéria", placeholder="https://...")
    enviar = st.form_submit_button("Enviar pela API")

if enviar:
    try:
        r = cliente_api.enviar_noticia(titulo, editoria, ano_mes, url)
        st.success(f"Gravada no acervo: {r['noticia']['titulo']} (id {r['noticia']['id']}).")
        obter_noticias_coletadas.clear()  # o cache volta a pedir a API: a nova aparece
    except cliente_api.FalhaDaAPI as f:
        mensagem = "\n".join(f"- {m}" for m in f.mensagens)
        if f.e_aviso:
            st.warning(mensagem)   # 409: ja esta la - nada a corrigir, nada a repetir
        else:
            st.error(mensagem)     # 422: corrija o que a API apontou
    except cliente_api.APIForaDoAr as e:
        st.warning(f"{e} Nada foi enviado: o envio grava pela API do projeto, que roda na máquina "
                   "(`uvicorn api.main:app`). No link publicado, ele fica indisponível.")
