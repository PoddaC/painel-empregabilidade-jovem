# Relatório Final (TDSP: Exit Report) — Painel de Empregabilidade Jovem

> O fechamento do projeto: o problema, o que foi entregue, o que os dados
> mostram, o que ficou de fora e como continuar.

**Painel publicado:** <https://painel-empregabilidade-jovem-enrrdpvyb5o7qedmt3c3vi.streamlit.app> · **Código:** <https://github.com/PoddaC/painel-empregabilidade-jovem>

## 1. O problema e a solução

**Problema:** ONGs e financiadores de programas de primeiro emprego decidem onde
e para o quê qualificar jovens sem dado sobre onde o jovem mais procura emprego
e não acha (ODS 8, metas 8.5, 8.6 e 8.b; o S do ESG).

**Solução:** um painel e uma API que:
1. coletam dado real: desocupação por idade e UF (API do IBGE), contratações com
   carteira por UF, setor, idade e cargo (Novo Caged, planilhas e microdados do
   MTE) e notícias de emprego com texto integral (raspagem da Agência Brasil);
2. mostram **para o quê qualificar**: em que setores e cargos o jovem de 18 a 24
   anos foi contratado em cada estado, e com que salário de admissão; e, para
   **um jovem específico**, cruzam o perfil (escolaridade, deficiência,
   restrições) com essas contratações;
3. classificam as notícias com um modelo de linguagem **local** (tendência e setor);
4. respondem perguntas em português por um assistente com **memória**, que só
   usa números calculados pelo painel e tem cada resposta conferida;
5. mostram o ciclo inteiro, da coleta ao insight, na página "Do dado ao insight".

## 2. O que os dados mostram (IBGE: 3º trimestre de 2026; Caged: nov/2025 a out/2026)

- **O jovem procura e não acha mais que a média:** desocupação de **11,1%** de
  18 a 24 anos e **21,5%** de 14 a 17, contra **5,2%** em todas as idades
  (cerca de 2 e 4 vezes).
- **A diferença entre estados é grande:** de **4,7%** (Santa Catarina) a **18,3%**
  (Sergipe), para 18 a 24 anos. Um programa nacional uniforme não atende igual
  a todos. As três maiores taxas são de Sergipe, Pernambuco e Rio de Janeiro.
- **A tendência é de queda:** de 14,2% (2º tri. 2024) para 11,1% (3º tri. 2026)
  entre 18 e 24 anos no Brasil. Na Bahia, caiu 4,8 pontos percentuais em um ano.
- **O emprego com carteira cresceu puxado pelos jovens:** em 12 meses, 27,7% das
  26,2 milhões de contratações foram de 18 a 24 anos, e o saldo dos jovens
  (+836.696) superou o saldo total (+716.590). Na indústria, o saldo total foi
  negativo (−6.400), mas o dos jovens foi positivo (+115.405).
- **O comércio é a porta de entrada:** 34,7% das contratações do setor são de
  jovens (27,7% no total), e foram 2.121.021 jovens contratados no setor em 12
  meses. Construção abre muita vaga, mas pouca para jovem (18,6%).
- **Os cargos de entrada são concretos:** vendedor de comércio varejista (434 mil
  jovens contratados), alimentador de linha de produção (424 mil), auxiliar de
  escritório (348 mil), atendente de loja e operador de caixa. Por estado o
  quadro muda: na Bahia aparecem servente de obras e operador de telemarketing,
  com salário de admissão menor (R$ 1.400 a R$ 1.800).
- **O noticiário é otimista:** 26 das 42 notícias. Combina com a queda, mas
  notícia boa no agregado não é vaga para quem tem 18 anos. Por isso o painel
  mostra os dois lado a lado.

## 3. O que foi entregue

| Entrega | Onde |
|---|---|
| Painel Streamlit (7 páginas) | `app.py`, `paginas/` |
| API FastAPI documentada | `api/`, `/docs` |
| Coletas (raspagem, API do IBGE, textos) | `src/coletar*.py` |
| Analisador com modelo local | `src/analisador_llm.py`, `POST /processar_texto` |
| Conversa com memória e conferência dos números | `src/fatos.py`, `src/memoria.py`, `src/llm_api.py`, `src/checagem.py`, `POST /conversa` |
| Novo Caged: coleta das planilhas e dos microdados | `src/coletar_caged.py`, `src/coletar_caged_micro.py` |
| "Orientar um jovem" (perfil × Caged) | `src/perfil.py`, `prompts/perfil_beneficiario.txt`, página Orientar um jovem |
| "Planejar um programa": setores, cargos e "cresce e contrata jovem" | `src/indicadores_caged.py`, página Planejar um programa |
| IBGE e Caged por rota (`GET /indicadores/ibge`, `GET /indicadores/caged`) | `api/rotas/indicadores.py`, `tests/test_api_indicadores.py` |
| Menu pelas decisões de quem usa | `app.py`: Para decidir · Como foi feito · Laboratório de IA local |
| Leitura do gráfico pela IA, ao lado do ranking | `src/leitura.py`, `prompts/leitura_ranking.txt`, página Início |
| Testes automáticos | `tests/` (`pytest`) |
| Medições reproduzíveis | `src/bancada.py`, `src/teste_memoria.py`, `src/evidencias.py` |
| Documentação TDSP | `docs/` e `prompts/` |

## 4. As decisões, todas por medição

| Decisão | Evidência |
|---|---|
| Qwen2.5-1.5B para classificar | Bancada de 42 notícias (`bancada_resultados.md`) |
| Setor como "experimental" | Nenhum modelo superou a linha de base em setor |
| Modelo online para conversar, não o local | 14,4 s por classificação na CPU (`bancada_resultados_cpu.md`) |
| Groq como principal, Gemini como reserva | Gemini com 503 em todas as tentativas; Groq em 1,2 s |
| Memória de notas como padrão | Teste de 10 perguntas: 10/10, menos tokens que inteira e resumo, sem chamada extra |
| Caged por arquivo oficial, não por raspagem | O painel oficial é Power BI (números fora do HTML); planilhas e microdados são o degrau 1 |
| Microdados, além das planilhas | Só eles têm idade, cargo e salário; o saldo de cada mês confere com a planilha |
| Idade e setor calculados, não estimados pela IA | Estimar com um modelo seria inventar número; KPI "sem número inventado" |
| Setores ordenados por **jovens contratados**, sem idade média na tela | A idade média dos contratados mistura quem entra com quem só troca de empresa; não respondia "para o quê qualificar". O primeiro emprego não é separável no Caged |
| Menu por decisão, não por fonte de dado | Com três fontes, a Início juntava 8 blocos: "um Power BI no Streamlit". Agora a Início aponta onde agir e abre as duas decisões |
| Notícias e Analisador no "Laboratório", não removidos | São a raspagem (Etapa 4) e o LLM local atrás do `POST /processar_texto` (Etapa 8); fora do caminho de quem decide, mas funcionando |
| O painel aponta o setor; o curso é escolha da ONG | A divisão do TP1; indicar cursos por área e município exigiria outra base e tiraria da ONG uma decisão dela |
| Perfil por formulário de campos fechados, não por texto livre | Na conversa livre, o assistente sugeriu servente de obras a um jovem com pouca mobilidade; deficiência é dado sensível (LGPD) |
| A IA descreve o cargo e marca conflito (⚠️), sem excluir ninguém | Não há dado que ligue personalidade a cargo; "não serve" seria invenção e exclusão. Quem decide é a equipe |
| "Primeiro emprego" fora do painel | Desde o eSocial vem como "tipo ignorado": nenhuma admissão com o código em out/2026 |
| Sem repetição automática nas chamadas online | Biblioteca do Google presa 10 min repetindo um 503 |

## 5. Limitações

- **Setor** das notícias é experimental (abaixo da linha de base).
- **42 notícias** é um acervo pequeno; o tom do noticiário é um indício, não uma
  medida do mercado.
- **O Caged** cobre só emprego com carteira, sem ajustes; de 14 a 17 anos, quase
  só aprendizes. Mostra onde abriu vaga, não garante vaga a ninguém. A planilha do
  mês é baixada à mão.
- **Desocupação** mede quem procura e não acha; não mede os "nem-nem" que
  desistiram de procurar.
- Nas **UFs**, a amostra de jovens é menor e a estimativa oscila mais; dois
  trimestres antigos vieram só com o Brasil.
- A **conversa** depende de um provedor externo e do seu limite gratuito.

## 6. Próximos passos

1. **Cargos por escolaridade e deficiência:** hoje o perfil cruza escolaridade
   e deficiência com os **setores**; os **cargos** vêm de todos os jovens de 18 a
   24 do estado. Guardar os cargos também por escolaridade deixaria a sugestão
   mais fina.
2. **O modelo local extraindo o perfil:** o texto livre sobre o beneficiário
   seria lido pelo Qwen **na máquina**, e só os campos, sem dado identificável,
   iriam ao modelo online. Exige uma bancada nova (descrições com gabarito).
3. **Coleta mensal automática** do Caged (planilha e microdados) e das notícias,
   somando as novas sem apagar as antigas.
4. **Taxa "nem-nem"** do IBGE (outra tabela da PNAD), que é a medida exata da meta 8.6.
5. **Teste de memória com mais sequências**, inclusive perguntas sobre o Caged e
   fora do escopo.

## 7. Como rodar

Ver o `README.md`: o **caminho rápido** (sem GPU e sem baixar modelo, com
`PAINEL_MOTOR=regras`), o caminho completo com o modelo local, as chaves no
`.env` (modelo em `.env.example`) e os comandos de medição.
