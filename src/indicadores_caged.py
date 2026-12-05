"""
indicadores_caged.py - os numeros do Novo Caged que as paginas e a conversa usam.

So calculo, nada de tela (como src/indicadores.py faz com o IBGE). Recebe as
linhas de data_access.carregar_caged() e devolve um dicionario pronto.

O que o Caged responde no painel: ONDE e em que SETOR o emprego com carteira
abriu vagas nos ultimos 12 meses, e quanto disso foi para jovens de 18 a 24
anos. Medias (salario) saem de soma / quantidade, para que juntar meses e UFs
nao erre.

Os setores sao ordenados pelas CONTRATACOES de jovens de 18 a 24 anos (as
entradas), nao pela idade media dos contratados: essa media mistura o jovem
que entra com o adulto que so troca de empresa no mesmo setor, e confundia
quem lia (decisao de 05/12/2026). A idade continua calculada, mas nenhuma
tela a mostra.

Cuidado de leitura, repetido nas telas: o Caged mostra onde abriu vaga e quem
foi contratado. Nao diz quem e o melhor candidato nem garante vaga a ninguem.
"""

MESES = {1: "jan", 2: "fev", 3: "mar", 4: "abr", 5: "mai", 6: "jun",
         7: "jul", 8: "ago", 9: "set", 10: "out", 11: "nov", 12: "dez"}

# Setor com menos contratacoes que isso, no lugar, fica fora dos rankings e do
# grafico: com poucas contratacoes, a fatia de jovens oscila demais.
MINIMO_CONTRATACOES = {"Brasil": 5000, "UF": 300}


def limpar_cargo(nome):
    """'Faxineiro (Desativado em 2010)' -> 'Faxineiro': tira a nota de CBO antiga do nome."""
    import re
    return re.sub(r"\s*\(desativad[oa][^)]*\)", "", nome or "", flags=re.IGNORECASE).strip()


def nome_mes(competencia):
    """'2026-10' -> 'out/2026'."""
    ano, mes = competencia.split("-")
    return f"{MESES[int(mes)]}/{ano}"


def _media(soma, n):
    return soma / n if n else None


def _setor(soma):
    """Uma linha de setor ja somada nos 12 meses -> os indicadores dele."""
    return {
        "secao": soma["secao"],
        "contratacoes": soma["contratacoes"],
        "contratacoes_18_24": soma["contratacoes_18_24"],
        "contratacoes_14_17": soma["contratacoes_14_17"],
        "pct_jovem": 100 * soma["contratacoes_18_24"] / soma["contratacoes"] if soma["contratacoes"] else None,
        "idade_media": _media(soma["soma_idade"], soma["n_idade"]),
        "salario_jovem": _media(soma["soma_salario_18_24"], soma["n_salario_18_24"]),
        "saldo": soma["saldo"],
        "saldo_18_24": soma["saldo_18_24"],
        "aprendizes": soma["aprendizes"],
        "contratacoes_pcd": soma["contratacoes_pcd"],
    }


SOMAVEIS = ("contratacoes", "desligamentos", "saldo", "contratacoes_14_17", "contratacoes_18_24",
            "saldo_18_24", "aprendizes", "contratacoes_pcd", "soma_idade", "n_idade",
            "soma_salario_18_24", "n_salario_18_24")


def resumo_caged(uf_secao, ocupacoes):
    """
    Devolve None (sem dados) ou:
      janela        'nov/2025 a out/2026'
      meses         12
      lugares       ['Brasil', 'Acre', ...]  (Brasil primeiro, UFs em ordem alfabetica)
      total         {lugar: indicadores do lugar inteiro}
      setores       {lugar: [indicadores por setor], de quem mais contratou jovens de 18 a 24 para quem menos]}
                    (so setores com contratacoes suficientes: MINIMO_CONTRATACOES)
      cargos        {lugar: [(cargo, contratacoes de 18 a 24, salario medio), ...]}
      coletado_em
    """
    if not uf_secao:
        return None
    competencias = sorted({l["competencia"] for l in uf_secao})
    somas = {}
    for l in uf_secao:
        chave = (l["uf"], l["secao"])
        s = somas.setdefault(chave, {"secao": l["secao"], **{c: 0 for c in SOMAVEIS}})
        for c in SOMAVEIS:
            s[c] += l[c]

    totais = {}
    for (lugar, _), s in somas.items():
        t = totais.setdefault(lugar, {"secao": "Todos os setores", **{c: 0 for c in SOMAVEIS}})
        for c in SOMAVEIS:
            t[c] += s[c]

    setores = {}
    for (lugar, _), s in somas.items():
        minimo = MINIMO_CONTRATACOES["Brasil" if lugar == "Brasil" else "UF"]
        if s["contratacoes"] >= minimo:
            setores.setdefault(lugar, []).append(_setor(s))
    for lugar in setores:
        setores[lugar].sort(key=lambda x: x["contratacoes_18_24"], reverse=True)

    cargos = {}
    por_cargo = {}
    for o in ocupacoes:
        c = por_cargo.setdefault((o["uf"], o["ocupacao"]), [0, 0.0, 0])
        c[0] += o["contratacoes_18_24"]
        c[1] += o["soma_salario"]
        c[2] += o["n_salario"]
    for (lugar, cargo), (n, soma_sal, n_sal) in por_cargo.items():
        cargos.setdefault(lugar, []).append((limpar_cargo(cargo), n, _media(soma_sal, n_sal)))
    for lugar in cargos:
        cargos[lugar].sort(key=lambda x: x[1], reverse=True)

    lugares = ["Brasil"] + sorted(l for l in totais if l != "Brasil")
    return {
        "janela": f"{nome_mes(competencias[0])} a {nome_mes(competencias[-1])}",
        "meses": len(competencias),
        "lugares": lugares,
        "total": {l: _setor(t) for l, t in totais.items()},
        "setores": setores,
        "cargos": cargos,
        "coletado_em": uf_secao[0]["coletado_em"],
    }


def reais(x):
    """1901.4 -> 'R$ 1.901'."""
    return "—" if x is None else "R$ " + f"{x:,.0f}".replace(",", ".")


def sinal(n):
    """161244 -> '+161.244'."""
    return f"{n:+,}".replace(",", ".")

