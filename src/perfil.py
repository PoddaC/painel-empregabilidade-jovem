"""
perfil.py - orientar UM beneficiario: o perfil dele cruzado com o Novo Caged.

Quem atende o jovem preenche campos FECHADOS (UF, idade, escolaridade,
deficiencia, restricoes declaradas). O Python calcula, nos microdados do Caged,
onde jovens com esse perfil foram contratados no estado e os cargos que mais
contrataram; o modelo online so redige (prompts/perfil_beneficiario.txt), e
src/checagem.py confere os numeros. A mesma regra da Conversa e da leitura da
Inicio: numero vem do dado, nunca do modelo.

Por que um formulario e nao a conversa livre: perguntado em texto ("qual a
melhor opcao para um jovem com pouca mobilidade em Sergipe?"), o assistente
listava os cargos que mais contratam no estado, inclusive servente de obras.
Os fatos da conversa nao descreviam a pessoa. Aqui descrevem.

O que o modelo NAO faz: dizer que o jovem "nao serve" para um trabalho. Ele
descreve o que o cargo costuma exigir e marca o que conflita com o que foi
declarado. Quem decide e a equipe, com o jovem.

Privacidade: deficiencia e dado sensivel (LGPD). Os campos sao fechados, nao
ha nome nem texto livre, e o perfil nao e gravado em lugar nenhum: vai ao
provedor de IA so o bloco de fatos abaixo.
"""

from functools import lru_cache

from src import llm_api
from src.checagem import numeros_sem_fonte
from src.data_access import BASE, carregar_caged, carregar_caged_perfil
from src.indicadores_caged import limpar_cargo, nome_mes, reais

PROMPT = BASE / "prompts" / "perfil_beneficiario.txt"
PEDIDO = "Monte a orientação para este perfil."

ESCOLARIDADES = ["Fundamental incompleto", "Fundamental completo", "Médio completo",
                 "Superior incompleto ou mais"]
DEFICIENCIAS = ["Física", "Auditiva", "Visual", "Intelectual", "Múltipla"]
RESTRICOES = {
    "atendimento": "prefere pouco atendimento ao público e pouca comunicação falada",
    "mobilidade": "mobilidade reduzida: pouco deslocamento e pouco tempo em pé",
    "esforco": "evitar esforço físico pesado",
}

POUCOS_CASOS = 30   # menos contratacoes que isso: o texto avisa que e so um indicio
SETORES = 4         # quantos setores entram nos fatos
CARGOS_POR_SETOR = 3


def _milhar(n):
    return f"{n:,}".replace(",", ".")


def faixa_de(idade):
    return "14 a 17 anos" if idade <= 17 else "18 a 24 anos"


@lru_cache(maxsize=1)
def _dados():
    _, ocupacoes, _ = carregar_caged()
    return tuple(carregar_caged_perfil()), tuple(ocupacoes)


def _soma_por_setor(linhas):
    """[(setor, contratacoes, salario medio)] do maior para o menor."""
    por = {}
    for l in linhas:
        s = por.setdefault(l["secao"], [0, 0.0, 0])
        s[0] += l["contratacoes"]
        s[1] += l["soma_salario"]
        s[2] += l["n_salario"]
    return sorted(((sec, n, soma / k if k else None) for sec, (n, soma, k) in por.items()),
                  key=lambda x: x[1], reverse=True)


def fatos_do_perfil(perfil, linhas_perfil, ocupacoes, janela="nos últimos 12 meses"):
    """
    perfil: {"uf", "idade", "escolaridade", "deficiencia" (ou None), "restricoes": [chaves de RESTRICOES]}
    Devolve o bloco de texto que o modelo le. Funcao pura (recebe os dados): testavel.
    """
    uf, faixa = perfil["uf"], faixa_de(perfil["idade"])
    esc, defic = perfil["escolaridade"], perfil.get("deficiencia")
    daqui = [l for l in linhas_perfil if l["uf"] == uf and l["faixa_idade"] == faixa]
    out = [
        f"Fonte: Novo Caged (Ministério do Trabalho), contratações com carteira, {janela}. Estado: {uf}.",
        f"Perfil (campos fechados, preenchidos pela equipe): {perfil['idade']} anos (faixa de {faixa}); "
        f"escolaridade: {esc}; deficiência: {defic or 'nenhuma declarada'}.",
    ]
    restr = [RESTRICOES[r] for r in perfil.get("restricoes", []) if r in RESTRICOES]
    out.append("Restrições declaradas: " + ("; ".join(restr) if restr else "nenhuma") + ".")

    total = sum(l["contratacoes"] for l in daqui)
    out.append(f"- Jovens de {faixa} contratados no estado, de todas as escolaridades e setores "
               f"(é o total do estado, não a soma dos setores abaixo): {_milhar(total)}.")

    mesma_esc = [l for l in daqui if l["escolaridade"] == esc]
    setores = _soma_por_setor(mesma_esc)[:SETORES]
    n_esc = sum(l["contratacoes"] for l in mesma_esc)
    if setores:
        out.append(f"- Com escolaridade {esc}: {_milhar(n_esc)} contratados. Setores que mais contrataram: "
                   + "; ".join(f"{s} {_milhar(n)} (salário médio de admissão {reais(sal)})"
                               for s, n, sal in setores) + ".")
    else:
        out.append(f"- Com escolaridade {esc}: nenhuma contratação de {faixa} no estado no período.")

    if defic:
        com_def = [l for l in daqui if l["deficiencia"] == defic]
        n_def = sum(l["contratacoes"] for l in com_def)
        if n_def:
            aviso = " (poucos casos: leia como indício)" if n_def < POUCOS_CASOS else ""
            out.append(f"- Jovens de {faixa} com deficiência {defic.lower()} contratados no estado: "
                       f"{_milhar(n_def)}{aviso}. Setores: "
                       + "; ".join(f"{s} {_milhar(n)}" for s, n, _ in _soma_por_setor(com_def)[:SETORES]) + ".")
        else:
            out.append(f"- Jovens de {faixa} com deficiência {defic.lower()} contratados no estado: nenhum no período.")

    if faixa == "18 a 24 anos":
        nomes = {s for s, _, _ in setores}
        for setor in [s for s, _, _ in setores]:
            cargos = sorted((o for o in ocupacoes if o["uf"] == uf and o["secao"] == setor),
                            key=lambda o: o["contratacoes_18_24"], reverse=True)[:CARGOS_POR_SETOR]
            if cargos:
                out.append(f"- Cargos que mais contrataram jovens de 18 a 24 anos no setor {setor}: "
                           + "; ".join(f"{limpar_cargo(o['ocupacao'])} {_milhar(o['contratacoes_18_24'])} "
                                       f"(salário médio {reais(o['soma_salario'] / o['n_salario'] if o['n_salario'] else None)})"
                                       for o in cargos) + ".")
        if not nomes:
            out.append("- Cargos: sem dados para este recorte.")
    else:
        out.append("- Cargos: o painel só tem os cargos de 18 a 24 anos; de 14 a 17, quase todas as "
                   "contratações com carteira são de aprendizes.")
    return "\n".join(out)


def instrucoes(fatos):
    return PROMPT.read_text(encoding="utf-8").replace("{fatos}", fatos)


def gerar(perfil):
    """
    Devolve {"texto", "provedor", "modelo", "segundos", "numeros_sem_fonte", "fatos"}.
    Levanta llm_api.LLMIndisponivel se nenhum provedor responder.
    """
    linhas, ocupacoes = _dados()
    janela = "nos últimos 12 meses"
    if ocupacoes:
        inicio, fim = ocupacoes[0]["janela"].split(" a ")
        janela = f"de {nome_mes(inicio)} a {nome_mes(fim)}"
    fatos = fatos_do_perfil(perfil, linhas, ocupacoes, janela)
    r = llm_api.completar(instrucoes(fatos), [{"papel": "user", "texto": PEDIDO}], max_tokens=700)
    return {"texto": r["texto"], "provedor": r["provedor"], "modelo": r["modelo"],
            "segundos": r["segundos"], "numeros_sem_fonte": numeros_sem_fonte(r["texto"], fatos),
            "fatos": fatos}
