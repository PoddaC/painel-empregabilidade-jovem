"""
test_caged_micro.py - as contas do coletor de microdados do Novo Caged, sem FTP.

O DataFrame abaixo imita algumas linhas de um CAGEDMOV<AAAAMM>.txt (mesmos nomes
de coluna, com acento, como vem do MTE). O arquivo DE VERDADE so a coleta confere:
python -m src.coletar_caged_micro (que compara o saldo de cada mes com a planilha).
"""

import pandas as pd
import pytest

from src.coletar_caged_micro import (com_brasil, competencia, contar_mes, contar_ocupacoes,
                                     contar_perfil, meses_anteriores, preparar, somar,
                                     top_ocupacoes, ultimo_mes_publicado)

# (uf, secao, saldo, idade, grau de instrucao, deficiencia, aprendiz, salario, cbo)
LINHAS = [
    (29, "G", 1, 19, 7, 0, 0, 1600.0, 521110),     # BA comercio: jovem, medio, vendedor
    (29, "G", 1, 22, 7, 1, 0, 1700.0, 521110),     # BA comercio: jovem com deficiencia fisica
    (29, "G", 1, 16, 6, 0, 1, 900.0, 411005),      # BA comercio: aprendiz de 16
    (29, "G", 1, 40, 9, 0, 0, 3000.0, 141410),     # BA comercio: adulto
    (29, "G", -1, 45, 7, 0, 0, 2500.0, 521110),    # BA comercio: desligamento adulto
    (29, "G", -1, 20, 7, 0, 0, 1500.0, 784205),    # BA comercio: desligamento jovem
    (29, "F", 1, 30, 4, 0, 0, 99999.0, 717020),    # BA construcao: salario absurdo (fora da media)
    (35, "H", 1, 23, 8, 0, 0, 2100.0, 782510),     # SP logistica: jovem, superior incompleto
    (99, "G", 1, 21, 7, 0, 0, 1650.0, 521110),     # UF nao identificada: so no Brasil
    (35, "Z", 1, 30, 7, 0, 0, 2000.0, 521110),     # secao nao identificada: fora de tudo
]


@pytest.fixture
def mes():
    df = pd.DataFrame(LINHAS, columns=["uf", "seção", "saldomovimentação", "idade",
                                       "graudeinstrução", "tipodedeficiência",
                                       "indicadoraprendiz", "salário", "cbo2002ocupação"])
    df.insert(0, "competênciamov", 202610)
    return preparar(df)


def linha(tabela, uf, secao_letra):
    t = tabela[(tabela["uf"] == uf) & (tabela["secao_letra"] == secao_letra)]
    assert len(t) == 1
    return t.iloc[0]


def test_meses_e_competencia():
    assert meses_anteriores("202602", 3) == ["202512", "202601", "202602"]
    assert competencia("202610") == "2026-10"


def test_ultimo_mes_publicado_ignora_arquivos_soltos():
    anos = ["2020", "2026", "Leia-me.txt", "Legado"]
    assert ultimo_mes_publicado(anos, lambda ano: ["202609", "202610"]) == "202610"
    with pytest.raises(ValueError):
        ultimo_mes_publicado(["Leia-me.txt"], lambda ano: [])


def test_preparar_reclama_de_coluna_que_sumiu():
    with pytest.raises(ValueError, match="colunas"):
        preparar(pd.DataFrame({"uf": [29]}))


def test_contar_mes_na_bahia(mes):
    t = contar_mes(mes)
    ba = linha(t, "Bahia", "G")
    assert ba["secao"] == "Comércio"
    assert (ba["contratacoes"], ba["desligamentos"], ba["saldo"]) == (4, 2, 2)
    assert ba["contratacoes_18_24"] == 2 and ba["contratacoes_14_17"] == 1
    assert ba["saldo_18_24"] == 1            # 2 jovens entraram, 1 saiu
    assert ba["aprendizes"] == 1 and ba["contratacoes_pcd"] == 1
    assert ba["soma_idade"] == 19 + 22 + 16 + 40 and ba["n_idade"] == 4
    assert ba["soma_salario_18_24"] == 3300.0 and ba["n_salario_18_24"] == 2


def test_salario_absurdo_conta_a_vaga_mas_nao_a_media(mes):
    obra = linha(contar_mes(mes), "Bahia", "F")
    assert obra["contratacoes"] == 1
    assert obra["n_salario_18_24"] == 0      # e de 30 anos, e o salario esta fora da faixa


def test_brasil_inclui_uf_nao_identificada_e_exclui_secao_z(mes):
    t = contar_mes(mes)
    assert "Não identificada" not in set(t["uf"])
    assert not (t["secao_letra"] == "Z").any()
    br = linha(t, "Brasil", "G")
    assert br["contratacoes"] == 5           # 4 da Bahia + 1 da UF 99
    assert br["contratacoes_18_24"] == 3


def test_ocupacoes_dos_jovens(mes):
    oc = top_ocupacoes(contar_ocupacoes(mes), {521110: "Vendedor de Comercio Varejista"})
    ba = oc[(oc["uf_nome"] == "Bahia") & (oc["secao"] == "G")]
    assert list(ba["ocupacao"]) == ["Vendedor de Comercio Varejista"]   # o aprendiz de 16 nao entra
    assert int(ba["contratacoes_18_24"].iloc[0]) == 2
    br = oc[(oc["uf_nome"] == "Brasil") & (oc["secao"] == "G")]
    assert int(br["contratacoes_18_24"].iloc[0]) == 3


def test_ocupacao_sem_nome_vira_codigo(mes):
    oc = top_ocupacoes(contar_ocupacoes(mes), {})
    assert "CBO 782510" in set(oc["ocupacao"])


def test_perfil_separa_idade_escolaridade_e_deficiencia(mes):
    pf = contar_perfil(mes)
    ba = pf[(pf["uf_nome"] == "Bahia") & (pf["secao"] == "G")]
    chaves = {(r.faixa_idade, r.escolaridade, r.deficiencia): r.contratacoes for r in ba.itertuples()}
    assert chaves == {
        ("18 a 24 anos", "Médio completo", "Sem deficiência"): 1,
        ("18 a 24 anos", "Médio completo", "Física"): 1,
        ("14 a 17 anos", "Fundamental completo", "Sem deficiência"): 1,
    }


def test_somar_junta_meses(mes):
    dois = somar([contar_perfil(mes), contar_perfil(mes)],
                 ["uf_nome", "secao", "faixa_idade", "escolaridade", "deficiencia"])
    um = contar_perfil(mes)
    assert dois["contratacoes"].sum() == 2 * um["contratacoes"].sum()


def test_com_brasil_soma_as_ufs():
    t = pd.DataFrame({"uf_nome": ["Bahia", "Sergipe", "Não identificada"], "secao": ["G"] * 3,
                      "n": [2, 3, 1]})
    out = com_brasil(t, ["uf_nome", "secao"])
    assert dict(zip(out["uf_nome"], out["n"])) == {"Bahia": 2, "Sergipe": 3, "Brasil": 6}
