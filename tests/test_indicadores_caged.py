"""
test_indicadores_caged.py - as contas do Novo Caged que o painel e a conversa mostram.

Linhas feitas a mao, no formato de data_access.carregar_caged(). Os numeros DE
VERDADE quem confere e a coleta (saldo de cada mes contra a planilha do MTE).
"""

from src.fatos import linhas_caged_lugar
from src.indicadores_caged import nome_mes, reais, resumo_caged, sinal


def mes(competencia, uf, secao, contratacoes, jovens, saldo, saldo_jovem, idade_media=30, salario=1800.0):
    return {"competencia": competencia, "uf": uf, "secao": secao, "contratacoes": contratacoes,
            "desligamentos": contratacoes - saldo, "saldo": saldo, "contratacoes_14_17": 0,
            "contratacoes_18_24": jovens, "saldo_18_24": saldo_jovem, "aprendizes": 0,
            "contratacoes_pcd": 0, "soma_idade": idade_media * contratacoes, "n_idade": contratacoes,
            "soma_salario_18_24": salario * jovens, "n_salario_18_24": jovens,
            "coletado_em": "2026-12-05T10:00:00"}


UF_SECAO = [
    # Bahia, dois meses de comercio (somam) e um de construcao
    mes("2026-09", "Bahia", "Comércio", 400, 160, 20, 30, idade_media=29),
    mes("2026-10", "Bahia", "Comércio", 600, 240, 10, 20, idade_media=31),
    mes("2026-10", "Bahia", "Construção", 500, 75, 50, 5, idade_media=36),
    mes("2026-10", "Bahia", "Educação", 10, 9, 1, 1),            # pouca contratacao: fora do ranking
    mes("2026-10", "Brasil", "Comércio", 9000, 3000, 100, 200),
    mes("2026-10", "Brasil", "Construção", 6000, 900, 300, 50),
]
OCUPACOES = [
    {"uf": "Bahia", "secao": "Comércio", "ocupacao": "Vendedor de Comercio Varejista",
     "contratacoes_18_24": 300, "soma_salario": 300 * 1600.0, "n_salario": 300},
    {"uf": "Bahia", "secao": "Construção", "ocupacao": "Servente de Obras",
     "contratacoes_18_24": 70, "soma_salario": 70 * 1700.0, "n_salario": 70},
    {"uf": "Bahia", "secao": "Comércio", "ocupacao": "Servente de Obras",    # mesmo cargo em outro setor: soma
     "contratacoes_18_24": 5, "soma_salario": 5 * 1700.0, "n_salario": 5},
]


def test_sem_dados_devolve_none():
    assert resumo_caged([], []) is None


def test_janela_e_lugares():
    c = resumo_caged(UF_SECAO, OCUPACOES)
    assert c["janela"] == "set/2026 a out/2026" and c["meses"] == 2
    assert c["lugares"] == ["Brasil", "Bahia"]


def test_soma_os_meses_e_calcula_medias_por_soma():
    c = resumo_caged(UF_SECAO, OCUPACOES)
    comercio = next(s for s in c["setores"]["Bahia"] if s["secao"] == "Comércio")
    assert comercio["contratacoes"] == 1000 and comercio["contratacoes_18_24"] == 400
    assert comercio["pct_jovem"] == 40.0
    assert comercio["idade_media"] == (29 * 400 + 31 * 600) / 1000   # nao a media das medias
    assert comercio["saldo_18_24"] == 50


def test_ranking_pelas_contratacoes_de_jovens_e_minimo_de_contratacoes():
    c = resumo_caged(UF_SECAO, OCUPACOES)
    assert [s["secao"] for s in c["setores"]["Bahia"]] == ["Comércio", "Construção"]  # Educacao saiu


def test_total_do_lugar_inclui_todos_os_setores():
    c = resumo_caged(UF_SECAO, OCUPACOES)
    assert c["total"]["Bahia"]["contratacoes"] == 1510   # inclusive a Educacao, que saiu do ranking


def test_cargos_somam_entre_setores():
    c = resumo_caged(UF_SECAO, OCUPACOES)
    cargos = c["cargos"]["Bahia"]
    assert cargos[0][0] == "Vendedor de Comercio Varejista"
    assert cargos[1][:2] == ("Servente de Obras", 75)


def test_formatos():
    assert nome_mes("2026-10") == "out/2026"
    assert reais(1901.4) == "R$ 1.901" and reais(None) == "—"
    assert sinal(161244) == "+161.244" and sinal(-6400) == "-6.400"


def test_fatos_da_conversa_trazem_o_que_a_checagem_confere():
    """As porcentagens dos fatos tem de estar escritas como a checagem procura (virgula e %)."""
    c = resumo_caged(UF_SECAO, OCUPACOES)
    texto = "\n".join(linhas_caged_lugar(c, "Bahia"))
    assert "40,0%" in texto and "Comércio 400 jovens contratados" in texto and "saldo de jovens +50" in texto
    assert "Vendedor de Comercio Varejista" in texto
    assert linhas_caged_lugar(c, "Acre") == ["- Acre: sem dados do Novo Caged no painel."]
