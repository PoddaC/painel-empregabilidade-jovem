# Prompts do painel

Os prompts ficam aqui, fora do código, para serem lidos, versionados e
justificados como qualquer outro artefato. O código só preenche os campos
entre chaves.

## `conversa_sistema.txt` (página Conversa, `POST /conversa`)

| Trecho | Por quê |
|---|---|
| Papel e público ("quem pergunta trabalha com programas de emprego para jovens") | Define o tom e o nível: resposta para quem decide, não para estatístico. |
| "No máximo 4 frases" | Respostas longas escondem o número que importa e gastam tokens do plano gratuito. |
| Regra 1: só os números de FATOS, sem calcular | É a regra central contra invenção. O Python calcula, o modelo redige. A página confere a regra depois (`src/checagem.py`). |
| Regra 2: lugar, grupo e período junto do número | Um "11,1%" sozinho não diz nada; com a referência, a resposta pode ser conferida. O período muda com a fonte: trimestre no IBGE, 12 meses no Caged. |
| Regra 3: dizer que não tem o dado | Sem essa saída, o modelo tende a completar com algo plausível. |
| Regra 4: "e em São Paulo?" continua a conversa | É o que a memória precisa resolver; a regra diz ao modelo onde olhar (mensagens e NOTAS). |
| Regra 5: sem conselho de carreira nem política; o Caged não é promessa de vaga | Mantém o assistente no escopo dos dados. A frase sobre o Caged entrou na entrega final: "o comércio contratou mais jovens" não pode virar "faça um curso de vendas que você consegue emprego". |
| Regra 6: pergunta sobre UMA pessoa vai para o perfil | Na conversa livre, "a melhor opção para um jovem com pouca mobilidade em Sergipe" virou uma lista de cargos com servente de obras. Os fatos da conversa descrevem estados, não pessoas. |
| `{notas}` | Só na memória de notas: a lista de lugares e grupos que a pessoa já citou, anotada pelo Python. |
| `{fatos}` | O bloco de `src/fatos.py`: IBGE (Brasil + os lugares em foco + ranking das UFs), Novo Caged (Brasil + os estados em foco: total, 3 setores e 3 cargos dos jovens) e as notícias. |

## `perfil_beneficiario.txt` (página "Orientar um jovem")

| Trecho | Por quê |
|---|---|
| "Quem decide é ela, junto com o jovem" | O assistente apoia a equipe; não escolhe pelo jovem. |
| Formato: retrato, 3 a 5 cargos, frase final | Cada cargo numa linha, com número e salário dos FATOS, e o dia a dia depois de " · ": fica fácil separar o que é dado do que é descrição. |
| ⚠️ no conflito, cargos sem conflito primeiro | Mostra o atrito com o que foi declarado sem tirar o cargo da lista: a decisão continua com quem atende. |
| Regra 2: nunca "não serve", "não pode", "deve evitar" | Não há dado que ligue perfil a cargo; dizer que alguém não serve seria inventar e excluir. Empresas adaptam funções. |
| Regra 3: nada além do perfil, nada de saúde ou capacidade | Deficiência é dado sensível; o modelo não deve tirar conclusões sobre a pessoa. |
| Regra 4: não prometer emprego | O Caged mostra onde houve contratações, não garante vaga. |
| Regra 5: dizer "poucos casos" | Com deficiência e por estado, os números podem ser pequenos (ex.: 8 contratações); o Python marca e o modelo repete. |
| Frase final: a descrição do dia a dia é típica | É o único trecho que não vem dos dados, e a tela diz isso. |

## `conversa_resumo.txt` (memória de resumo)

Uma chamada **a mais** ao modelo, que resume as mensagens que saíram da
janela. Pede para guardar lugares, grupos e números na ordem, porque é isso
que a conversa precisa reencontrar depois.

## `leitura_ranking.txt` (Início, ao lado do gráfico das UFs)

| Trecho | Por quê |
|---|---|
| Papel de "legenda de um gráfico" e o público | O texto complementa o que a pessoa já está vendo; não é uma resposta solta. |
| Uma função para cada uma das 3 frases | Sem isso, o modelo repete o ranking inteiro. Com o roteiro, a leitura sai sempre com maior/menor, Brasil e a consequência para quem planeja. |
| Regra 1: só os números de FATOS, sem calcular | A mesma regra central da Conversa, conferida depois por `src/checagem.py`. "Diferença de 13,6 pontos" seria um número calculado pelo modelo, e vira aviso. |
| Regra 3: não recomendar um estado | A decisão é de quem lê; o painel mostra o dado. |
| `{fatos}` | O bloco de `src/leitura.py`, feito do mesmo dicionário que desenha o gráfico. |

## O prompt do Analisador

Fica em `src/analisador_llm.py` e `src/tarefas.py` (TP4): pergunta + opções
com definição + notícia, e a resposta é a **letra** de maior probabilidade.
