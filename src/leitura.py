"""
leitura.py - a leitura do ranking das UFs, escrita pelo modelo online e
mostrada AO LADO do grafico, na Inicio.

A mesma regra da Conversa, em escala menor:
- o Python calcula os fatos do grafico (maiores, menores, Brasil, um ano antes);
- o modelo so redige 3 frases a partir deles (prompts/leitura_ranking.txt);
- src/checagem.py confere se algum numero da resposta veio de fora.

O grafico e o texto leem o MESMO dicionario (src/indicadores.resumo_ibge),
entao o que o modelo descreve e o que a pessoa ve sao os mesmos numeros.
"""

from src import llm_api
from src.checagem import numeros_sem_fonte
from src.data_access import BASE
from src.indicadores import pct

PROMPT = BASE / "prompts" / "leitura_ranking.txt"
PEDIDO = "Escreva a leitura do gráfico de desocupação dos jovens de 18 a 24 anos por estado."


def _lista(pares):
    return "; ".join(f"{uf} {pct(t)}" for uf, t in pares)


def fatos_do_ranking(r, quantos=3):
    """O bloco de texto que o modelo le. Numeros no formato da tela (11,1%)."""
    ufs = r["ufs"]
    jovens, total = r["brasil"]["18 a 24 anos"], r["brasil"]["total"]
    antes = r["brasil_antes"]["18 a 24 anos"]
    acima = [u for u in ufs if u[1] > jovens]
    linhas = [
        f"Trimestre: {r['periodo']}. Grupo de idade do gráfico: 18 a 24 anos. Fonte: IBGE, PNAD Contínua.",
        f"Brasil, 18 a 24 anos: {pct(jovens)}.",
        f"Brasil, todas as idades: {pct(total)}.",
    ]
    if antes is not None:
        linhas.append(f"Brasil, 18 a 24 anos, um ano antes: {pct(antes)}.")
    linhas += [
        f"Estados acima do Brasil: {len(acima)} de {len(ufs)}.",
        f"Maiores taxas: {_lista(ufs[:quantos])}.",
        f"Menores taxas: {_lista(ufs[-quantos:][::-1])}.",
    ]
    return "\n".join(linhas)


def instrucoes(fatos):
    # replace, e nao format: o prompt pode ter chaves no texto
    return PROMPT.read_text(encoding="utf-8").replace("{fatos}", fatos)


def gerar(fatos):
    """
    Devolve {"texto", "provedor", "modelo", "segundos", "numeros_sem_fonte"}.
    Levanta llm_api.LLMIndisponivel se nenhum provedor responder.
    """
    r = llm_api.completar(instrucoes(fatos), [{"papel": "user", "texto": PEDIDO}], max_tokens=400)
    return {"texto": r["texto"], "provedor": r["provedor"], "modelo": r["modelo"],
            "segundos": r["segundos"], "numeros_sem_fonte": numeros_sem_fonte(r["texto"], fatos)}
