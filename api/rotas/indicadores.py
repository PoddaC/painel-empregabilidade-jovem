"""
api/rotas/indicadores.py - IBGE e Novo Caged por rota: os MESMOS numeros do painel.

O painel le estes dados direto dos CSVs (assim o link publicado, onde a API
nao roda, mostra tudo). Estas rotas existem para OUTROS programas: quem
quiser os numeros sem abrir o painel pede aqui. Os calculos sao os mesmos
(src/indicadores.py e src/indicadores_caged.py): a rota so empacota.

Sem coleta nesta maquina: 503 com o comando que coleta. "Nao coletado" nao e
"nenhum dado" - um 200 vazio enganaria o cliente (o mesmo criterio de /noticias).
"""

import unicodedata

from fastapi import APIRouter, HTTPException, Query, status

from api.erros import erro
from api.modelos import IndicadoresCaged, IndicadoresIBGE
from src.data_access import FONTE_CAGED, FONTE_IBGE, carregar_caged, carregar_ibge
from src.indicadores import resumo_ibge
from src.indicadores_caged import resumo_caged

router = APIRouter(prefix="/indicadores", tags=["indicadores"])


def _norm(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().strip()


@router.get(
    "/ibge", response_model=IndicadoresIBGE,
    summary="Desocupação dos jovens (IBGE): Brasil e UFs, último trimestre",
    response_description="A desocupação do Brasil por grupo de idade e o ranking das UFs para 18 a 24 anos.",
    responses={503: erro("O IBGE ainda não foi coletado nesta máquina.")},
)
def ibge():
    """PNAD Contínua, tabela 4094, coletada pela API do IBGE (`python -m src.coletar_ibge`)."""
    linhas, _ = carregar_ibge()
    r = resumo_ibge(linhas)
    if r is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="O IBGE ainda nao foi coletado nesta maquina. Rode: python -m src.coletar_ibge")
    return {"fonte": FONTE_IBGE, "periodo": r["periodo"], "brasil": r["brasil"],
            "ufs_18_24": [{"uf": uf, "taxa_18_24_pct": t} for uf, t in r["ufs"]],
            "coletado_em": r["coletado_em"]}


@router.get(
    "/caged", response_model=IndicadoresCaged,
    summary="Onde os jovens são contratados (Novo Caged): setores e cargos de um lugar",
    response_description="O total, os setores (do que mais contratou jovens de 18 a 24 para o que menos) e os cargos.",
    responses={404: erro("O lugar pedido não existe nos dados (a mensagem lista os válidos)."),
               503: erro("Os microdados do Caged ainda não foram coletados nesta máquina.")},
)
def caged(
    uf: str = Query("Brasil", min_length=2, max_length=40,
                    description="'Brasil' ou o nome de uma UF, com ou sem acento (ex.: 'Bahia', 'sao paulo')."),
    setores: int = Query(10, ge=1, le=21, description="Quantos setores devolver."),
    cargos: int = Query(10, ge=1, le=30, description="Quantos cargos devolver."),
):
    """Microdados do Novo Caged (MTE), últimos 12 meses, sem ajustes (`python -m src.coletar_caged_micro`)."""
    uf_secao, ocupacoes, _ = carregar_caged()
    c = resumo_caged(uf_secao, ocupacoes)
    if c is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="Os microdados do Caged ainda nao foram coletados nesta maquina. "
                                   "Rode: python -m src.coletar_caged_micro")
    lugar = next((l for l in c["lugares"] if _norm(l) == _norm(uf)), None)
    if lugar is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            detail=f"Lugar '{uf}' nao encontrado. Validos: {', '.join(c['lugares'])}.")
    return {
        "fonte": FONTE_CAGED, "janela": c["janela"], "lugar": lugar,
        "total": c["total"][lugar],
        "setores": c["setores"].get(lugar, [])[:setores],
        "cargos": [{"cargo": n, "contratacoes_18_24": q, "salario_medio": sal}
                   for n, q, sal in c["cargos"].get(lugar, [])[:cargos]],
        "coletado_em": c["coletado_em"],
    }
