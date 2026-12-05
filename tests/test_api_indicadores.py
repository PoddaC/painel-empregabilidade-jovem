"""
test_api_indicadores.py - GET /indicadores/ibge e /indicadores/caged.

Usam os CSVs do repositorio (os mesmos do painel) e conferem que a rota
devolve os MESMOS numeros que src/indicadores*.py calculam para as telas.
"""

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.rotas import indicadores as rota
from src.data_access import carregar_caged, carregar_ibge
from src.indicadores import resumo_ibge
from src.indicadores_caged import resumo_caged


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("PAINEL_MOTOR", "regras")
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_ibge_igual_ao_painel(cliente):
    r = resumo_ibge(carregar_ibge()[0])
    d = cliente.get("/indicadores/ibge").json()
    assert d["periodo"] == r["periodo"]
    assert d["brasil"]["18 a 24 anos"] == r["brasil"]["18 a 24 anos"]
    assert d["ufs_18_24"][0] == {"uf": r["ufs"][0][0], "taxa_18_24_pct": r["ufs"][0][1]}
    assert len(d["ufs_18_24"]) == 27


def test_caged_brasil_igual_ao_painel(cliente):
    c = resumo_caged(*carregar_caged()[:2])
    d = cliente.get("/indicadores/caged").json()
    assert d["lugar"] == "Brasil" and d["janela"] == c["janela"]
    assert d["total"]["contratacoes_18_24"] == c["total"]["Brasil"]["contratacoes_18_24"]
    assert [s["secao"] for s in d["setores"]] == [s["secao"] for s in c["setores"]["Brasil"][:10]]
    assert "idade_media" not in d["total"]   # fora das telas, fora da rota


def test_caged_aceita_uf_sem_acento_e_limita(cliente):
    d = cliente.get("/indicadores/caged", params={"uf": "sao paulo", "setores": 3, "cargos": 2}).json()
    assert d["lugar"] == "São Paulo"
    assert len(d["setores"]) == 3 and len(d["cargos"]) == 2
    contratacoes = [s["contratacoes_18_24"] for s in d["setores"]]
    assert contratacoes == sorted(contratacoes, reverse=True)


def test_caged_lugar_inexistente_404_com_os_validos(cliente):
    r = cliente.get("/indicadores/caged", params={"uf": "Atlantida"})
    assert r.status_code == 404 and "Bahia" in r.json()["detail"]


def test_caged_parametro_fora_do_limite_422(cliente):
    assert cliente.get("/indicadores/caged", params={"setores": 0}).status_code == 422


def test_sem_coleta_503(cliente, monkeypatch):
    monkeypatch.setattr(rota, "carregar_caged", lambda: ([], [], "x"))
    monkeypatch.setattr(rota, "carregar_ibge", lambda: ([], "x"))
    r1, r2 = cliente.get("/indicadores/caged"), cliente.get("/indicadores/ibge")
    assert r1.status_code == 503 and "coletar_caged_micro" in r1.json()["detail"]
    assert r2.status_code == 503 and "coletar_ibge" in r2.json()["detail"]
