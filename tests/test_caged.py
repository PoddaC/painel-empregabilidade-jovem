"""
test_caged.py - o leitor das planilhas do Novo Caged, sem planilha.

As tuplas abaixo imitam as linhas que o openpyxl devolve das abas do
"3-tabelas_<mes> de <ano>.xlsx" do MTE (coluna A vazia, nome na B, numeros
da C em diante). O que a planilha traz DE VERDADE so a coleta confere:
python -m src.coletar_caged.
"""

import pytest

from src.coletar_caged import (competencia, competencia_do_titulo, inteiro, ler_serie,
                               ler_tabela4, nivel_da_localidade, setor_curto,
                               ultima_competencia)


def test_setor_curto_pega_so_os_grupamentos():
    assert setor_curto("Total") == "Total"
    assert setor_curto("Agricultura, pecuária, produção florestal, pesca e aquicultura") == "Agropecuária"
    assert setor_curto("Indústria geral") == "Indústria"
    assert setor_curto("Construção") == "Construção"
    assert setor_curto("Comércio; reparação de veículos automotores e motocicletas") == "Comércio"
    assert setor_curto("Serviços") == "Serviços"
    # secoes e subgrupos ficam de fora
    assert setor_curto("Indústrias de Transformação") is None
    assert setor_curto("Serviços domésticos") is None
    assert setor_curto("Não identificado***") is None


def test_competencia_dos_rotulos_e_do_titulo():
    assert competencia("Outubro/2026") == "2026-10"
    assert competencia("Março/2025") == "2025-03"
    assert competencia("Acumulado do Ano (2026) - com ajustes") is None
    assert competencia_do_titulo("TABELA 4 - SALDO ... EM SETEMBRO DE 2025 - SEM AJUSTES") == "2025-09"
    assert competencia_do_titulo("TABELA 4 - sem mes") is None


def test_inteiro_trata_o_traco_como_zero():
    assert inteiro(-236) == -236
    assert inteiro(12.0) == 12
    assert inteiro("-") == 0
    assert inteiro(None) is None
    assert inteiro("texto") is None


SERIE = [
    (None, "TABELA 7.1 - EVOLUÇÃO MENSAL ... - SÉRIE COM AJUSTES"),
    (),
    (None, "Região e UF", "Setembro/2026", None, None, None, None,
     "Outubro/2026", None, None, None, None, "Acumulado do Ano (2026) - com ajustes", None),
    (None, None, "Estoque", "Admissões", "Desligamentos", "Saldos", "Variação Relativa (%)",
     "Estoque", "Admissões", "Desligamentos", "Saldos", "Variação Relativa (%)", "Admissões", "Saldos"),
    (None, "Brasil", 100, 50, 40, 10, 0.1, 103, 30, 27, 3, 0.03, 999, 999),
    (None, "Norte", 20, 5, 5, "-", 0.0, 21, 4, 3, 1, 0.05, 9, 9),
    (None, "Sergipe", 7, 2, 1, 1, 0.1, 7, 1, 1, "-", 0.0, 9, 9),
    (None, "Não identificado", "-", "-", "-", "-", None, "-", "-", "-", "-", None, 0, 0),
    (None, "Fonte: Novo Caged – MTE."),
    (None, "* nota de rodapé", 1, 2, 3),
]


def test_ler_serie_separa_os_meses_e_ignora_acumulado_e_rodape():
    linhas = ler_serie(SERIE)
    brasil = {l["competencia"]: l for l in linhas if l["nome"] == "Brasil"}
    assert set(brasil) == {"2026-09", "2026-10"}  # o 'Acumulado' nao vira mes
    assert brasil["2026-10"] == {"nome": "Brasil", "competencia": "2026-10", "estoque": 103,
                                 "admissoes": 30, "desligamentos": 27, "saldo": 3}
    norte_set = next(l for l in linhas if l["nome"] == "Norte" and l["competencia"] == "2026-09")
    assert norte_set["saldo"] == 0  # '-' e zero
    assert not any(l["nome"].startswith("*") for l in linhas)  # parou no 'Fonte'


def test_ler_serie_respeita_o_limite_de_mes():
    assert {l["competencia"] for l in ler_serie(SERIE, ate="2026-09")} == {"2026-09"}


def test_ultima_competencia_vem_da_serie():
    assert ultima_competencia(SERIE) == "2026-10"


def test_ler_serie_sem_cabecalho_para_com_frase():
    with pytest.raises(ValueError, match="cabecalho"):
        ler_serie([(None, "outra coisa"), (None, None)])


def test_nivel_da_localidade():
    assert nivel_da_localidade("Brasil") == "Brasil"
    assert nivel_da_localidade("Centro-Oeste") == "Grande Região"
    assert nivel_da_localidade("Sergipe") == "UF"
    assert nivel_da_localidade("Não identificado") is None


def _tabela4(linhas_de_dados, titulo="... EM OUTUBRO DE 2026 - SEM AJUSTES"):
    return [
        (None, f"TABELA 4 - SALDO POR UNIDADE DA FEDERAÇÃO {titulo}"),
        (None, "Grupamento de Atividades Econômicas e Seção CNAE 2.0", "Unidade da Federação"),
        (None, None, "Rondônia", "Sergipe", "Não identificado", "Total"),
        *linhas_de_dados,
        (None, "Fonte: Novo Caged – MTE."),
    ]


# Uma Tabela 4 em miniatura, com as 21 secoes. Rondonia: +1 em cada secao (21);
# Sergipe: +2 em cada (42); o resto zero. Os grupamentos e subgrupos ficam no
# meio, como na planilha de verdade.
from src.coletar_caged import SECOES_OFICIAIS  # noqa: E402

GRUPO_DA_SECAO = {
    "Indústrias Extrativas": "Indústria geral",
    "Transporte, armazenagem e correio": "Serviços",
}


def _linhas_completas(total_servicos=None):
    dados = [(None, "Total", 21, 42, "-", 63)]
    for oficial in SECOES_OFICIAIS:
        if oficial in GRUPO_DA_SECAO:  # o grupamento vem antes da 1a secao dele
            nome = GRUPO_DA_SECAO[oficial]
            rond, serg = (4, 8) if nome == "Indústria geral" else (13, 26)
            tot = rond + serg if (nome != "Serviços" or total_servicos is None) else total_servicos
            dados.append((None, nome, rond, serg, "-", tot))
        if oficial == "Informação e Comunicação":
            dados.append((None, "Informação, comunicação e atividades financeiras, imobiliárias, "
                                "profissionais e administrativas", 5, 10, "-", 15))  # subgrupo
        dados.append((None, oficial, 1, 2, "-", 3))
    # setor nao identificado: faz parte do Total, entao entra na conferencia
    dados.append((None, "Não identificado", 1, "-", "-", 1))
    dados[0] = (None, "Total", 22, 42, "-", 64)
    return dados


def test_tabela4_sai_uma_linha_por_secao_com_o_grupamento():
    comp, linhas, diferencas = ler_tabela4(_tabela4(_linhas_completas()))
    assert comp == "2026-10"
    assert diferencas == []
    assert len(linhas) == 21 * 2  # 21 secoes x 2 UFs (o 'Nao identificado' fica de fora)
    assert {l["uf"] for l in linhas} == {"Rondônia", "Sergipe"}
    logistica = next(l for l in linhas if l["uf"] == "Sergipe" and l["secao"] == "Logística e transporte")
    assert logistica == {"uf": "Sergipe", "grupamento": "Serviços", "secao": "Logística e transporte",
                         "secao_oficial": "Transporte, armazenagem e correio", "saldo": 2}
    mineracao = next(l for l in linhas if l["secao"] == "Mineração e petróleo")
    assert mineracao["grupamento"] == "Indústria"
    # agropecuaria, construcao e comercio sao grupamento e secao ao mesmo tempo
    agro = next(l for l in linhas if l["secao"] == "Agropecuária")
    assert agro["grupamento"] == "Agropecuária"


def test_tabela4_avisa_quando_a_soma_das_ufs_nao_bate_com_o_total():
    _, _, diferencas = ler_tabela4(_tabela4(_linhas_completas(total_servicos=999)))
    assert diferencas == ["Serviços: UFs somam 39, Total diz 999"]


def test_tabela4_avisa_secao_que_sumiu():
    sem_educacao = [l for l in _linhas_completas() if l[1] != "Educação"]
    _, _, diferencas = ler_tabela4(_tabela4(sem_educacao))
    assert "secoes nao encontradas: ['Educação']" in diferencas
    assert any(d.startswith("Sergipe: secoes somam 40") for d in diferencas)


def test_tabela4_com_titulo_errado_nao_quebra():
    comp, linhas, _ = ler_tabela4(_tabela4(_linhas_completas(), titulo="... SEM MES"))
    assert comp is None and linhas  # o mes vem da serie, no main()


def test_secao_curta_ignora_grupamento_e_subgrupo():
    from src.coletar_caged import secao_curta
    assert secao_curta("Atividades Administrativas e Serviços Complementares") == "Apoio administrativo e terceirização"
    assert secao_curta("Indústria geral") is None
    assert secao_curta("Outros serviços") is None  # subgrupo, nao a secao 'Outras Atividades de Servicos'
    assert secao_curta("Construção") == "Construção"
