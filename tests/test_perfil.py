"""
test_perfil.py - o modo "orientar um beneficiario", sem chamar o modelo online.

Os fatos saem de linhas feitas a mao, no formato de caged_micro_perfil.csv e
caged_micro_ocupacoes.csv. O modelo e trocado por um falso: o que se testa e o
que o PYTHON entrega a ele e o que a tela recebe de volta.
"""

import pytest

from src import llm_api
from src import perfil as p


def linha(uf, secao, faixa, esc, defic, n, salario=1600.0):
    return {"uf": uf, "secao": secao, "faixa_idade": faixa, "escolaridade": esc, "deficiencia": defic,
            "contratacoes": n, "soma_salario": salario * n, "n_salario": n}


LINHAS = [
    linha("Sergipe", "Comércio", "18 a 24 anos", "Médio completo", "Sem deficiência", 1200),
    linha("Sergipe", "Construção", "18 a 24 anos", "Médio completo", "Sem deficiência", 300, 1700.0),
    linha("Sergipe", "Comércio", "18 a 24 anos", "Médio completo", "Física", 8),
    linha("Sergipe", "Comércio", "18 a 24 anos", "Fundamental completo", "Sem deficiência", 400),
    linha("Sergipe", "Comércio", "14 a 17 anos", "Fundamental completo", "Sem deficiência", 90, 900.0),
    linha("Bahia", "Comércio", "18 a 24 anos", "Médio completo", "Sem deficiência", 9999),   # outro estado
]
OCUPACOES = [
    {"uf": "Sergipe", "secao": "Comércio", "ocupacao": "Vendedor de Comercio Varejista",
     "contratacoes_18_24": 500, "soma_salario": 500 * 1640.0, "n_salario": 500, "janela": "2025-11 a 2026-10"},
    {"uf": "Sergipe", "secao": "Construção", "ocupacao": "Servente de Obras",
     "contratacoes_18_24": 250, "soma_salario": 250 * 1630.0, "n_salario": 250, "janela": "2025-11 a 2026-10"},
    {"uf": "Sergipe", "secao": "Comércio", "ocupacao": "Faxineiro (Desativado em 2010)",
     "contratacoes_18_24": 20, "soma_salario": 20 * 1500.0, "n_salario": 20, "janela": "2025-11 a 2026-10"},
]
PERFIL = {"uf": "Sergipe", "idade": 21, "escolaridade": "Médio completo", "deficiencia": "Física",
          "restricoes": ["mobilidade", "atendimento"]}


def test_faixa_de_idade():
    assert p.faixa_de(16) == "14 a 17 anos" and p.faixa_de(18) == "18 a 24 anos"


def test_fatos_so_do_estado_da_faixa_e_da_escolaridade():
    f = p.fatos_do_perfil(PERFIL, LINHAS, OCUPACOES)
    assert "Estado: Sergipe" in f
    assert "não a soma dos setores abaixo): 1.908." in f   # sem a Bahia e sem os de 14 a 17
    assert "Com escolaridade Médio completo: 1.508 contratados" in f
    assert "Comércio 1.208" in f and "Construção 300" in f               # ordem: do maior para o menor
    assert f.index("Comércio 1.208") < f.index("Construção 300")


def test_fatos_trazem_as_restricoes_declaradas_em_texto():
    f = p.fatos_do_perfil(PERFIL, LINHAS, OCUPACOES)
    assert "mobilidade reduzida" in f and "pouco atendimento ao público" in f


def test_deficiencia_com_poucos_casos_avisa():
    f = p.fatos_do_perfil(PERFIL, LINHAS, OCUPACOES)
    assert "deficiência física contratados no estado: 8 (poucos casos: leia como indício)" in f


def test_deficiencia_sem_nenhum_caso_diz_nenhum():
    f = p.fatos_do_perfil({**PERFIL, "deficiencia": "Visual"}, LINHAS, OCUPACOES)
    assert "deficiência visual contratados no estado: nenhum no período" in f


def test_cargos_dos_setores_do_perfil_com_nome_limpo():
    f = p.fatos_do_perfil(PERFIL, LINHAS, OCUPACOES)
    assert "Vendedor de Comercio Varejista 500" in f and "Servente de Obras 250" in f
    assert "Faxineiro 20" in f and "Desativado" not in f


def test_adolescente_nao_recebe_cargos_de_18_a_24():
    f = p.fatos_do_perfil({**PERFIL, "idade": 16, "escolaridade": "Fundamental completo",
                           "deficiencia": None, "restricoes": []}, LINHAS, OCUPACOES)
    assert "Jovens de 14 a 17 anos contratados no estado" in f and "abaixo): 90." in f
    assert "só tem os cargos de 18 a 24 anos" in f
    assert "Restrições declaradas: nenhuma." in f


def test_prompt_proibe_excluir_e_prometer():
    texto = p.instrucoes("FATOS")
    assert '"não serve"' in texto and "não garantem vaga" in texto and "⚠️" in texto
    assert texto.rstrip().endswith("FATOS")


def test_gerar_confere_os_numeros(monkeypatch):
    monkeypatch.setattr(p, "_dados", lambda: (tuple(LINHAS), tuple(OCUPACOES)))
    lido = {}

    def falso(instrucoes, mensagens, max_tokens=700):
        lido["instrucoes"] = instrucoes
        return {"texto": "Em Sergipe, 1.508 jovens com médio completo foram contratados; 12,5% inventado.",
                "provedor": "falso", "modelo": "teste", "segundos": 0.1}

    monkeypatch.setattr(llm_api, "completar", falso)
    d = p.gerar(PERFIL)
    assert "de nov/2025 a out/2026" in d["fatos"]
    assert d["fatos"] in lido["instrucoes"]           # o modelo leu exatamente os fatos mostrados
    assert d["numeros_sem_fonte"] == ["12,5%"]        # e a checagem pegou o numero de fora


def test_gerar_sem_provedor_levanta(monkeypatch):
    monkeypatch.setattr(p, "_dados", lambda: (tuple(LINHAS), tuple(OCUPACOES)))

    def fora(*a, **k):
        raise llm_api.LLMIndisponivel({"groq": "sem chave"})

    monkeypatch.setattr(llm_api, "completar", fora)
    with pytest.raises(llm_api.LLMIndisponivel):
        p.gerar(PERFIL)
