"""
test_leitura.py - a leitura do ranking na Inicio, sem internet.

Um modelo FALSO responde: o teste confere os fatos (que o grafico e o texto
usam os mesmos numeros) e a checagem (numero de fora vira aviso).
"""

import pytest

from src import leitura, llm_api
from src.indicadores import resumo_ibge

R = {
    "periodo": "2026-T3", "periodo_codigo": "202603",
    "brasil": {"18 a 24 anos": 11.1, "14 a 17 anos": 21.5, "total": 5.2},
    "brasil_antes": {"18 a 24 anos": 12.3, "14 a 17 anos": 21.2, "total": 5.6},
    "ufs": [("Sergipe", 18.3), ("Pernambuco", 17.9), ("Rio de Janeiro", 16.7),
            ("São Paulo", 10.9), ("Mato Grosso", 5.8), ("Santa Catarina", 4.7)],
    "serie": [], "coletado_em": "2026-11-25",
}


def falso(texto):
    def completar(instrucoes, mensagens, max_tokens=700):
        falso.recebido = instrucoes
        return {"texto": texto, "provedor": "falso", "modelo": "falso-1",
                "tokens_entrada": 1, "tokens_saida": 1, "segundos": 0.01, "tentativas": {}}
    return completar


def test_fatos_tem_os_numeros_do_grafico():
    f = leitura.fatos_do_ranking(R)
    assert "2026-T3" in f
    assert "Sergipe 18,3%" in f and "Santa Catarina 4,7%" in f   # maior e menor
    assert "11,1%" in f and "5,2%" in f and "12,3%" in f          # Brasil, todas as idades, um ano antes
    assert "Estados acima do Brasil: 3 de 6" in f


def test_menores_da_menor_para_cima():
    f = leitura.fatos_do_ranking(R)
    assert "Menores taxas: Santa Catarina 4,7%; Mato Grosso 5,8%; São Paulo 10,9%" in f


def test_prompt_recebe_os_fatos(monkeypatch):
    monkeypatch.setattr(llm_api, "completar", falso("Em 2026-T3, Sergipe tem 18,3%."))
    leitura.gerar(leitura.fatos_do_ranking(R))
    assert "{fatos}" not in falso.recebido
    assert "Sergipe 18,3%" in falso.recebido


def test_resposta_so_com_numeros_dos_fatos(monkeypatch):
    monkeypatch.setattr(llm_api, "completar", falso("Sergipe tem 18,3% e Santa Catarina 4,7%."))
    d = leitura.gerar(leitura.fatos_do_ranking(R))
    assert d["numeros_sem_fonte"] == []


def test_numero_inventado_vira_aviso(monkeypatch):
    monkeypatch.setattr(llm_api, "completar", falso("A diferença é de 13,6 pontos, e Sergipe tem 18,3%."))
    d = leitura.gerar(leitura.fatos_do_ranking(R))
    assert d["numeros_sem_fonte"] == ["13,6"]


def test_sem_provedor_levanta(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(llm_api.LLMIndisponivel):
        leitura.gerar(leitura.fatos_do_ranking(R))


def test_com_os_dados_reais_do_repositorio():
    from src.data_access import carregar_ibge
    r = resumo_ibge(carregar_ibge()[0])
    f = leitura.fatos_do_ranking(r)
    assert r["ufs"][0][0] in f and r["ufs"][-1][0] in f
