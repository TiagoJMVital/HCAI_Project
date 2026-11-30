# Revisão dos 10 cenários da família Secundario (conjunto de desenvolvimento do Gate)

Documento de contexto para importar no repositório juntamente com `cenarios_secundario_refinados.zip`.

## 1. Finalidade e conteúdo

Estes 10 cenários pertencem à família `high_school_student` (`split: dev` no manifest). Foram revistos com os mesmos critérios dos 30 cenários de avaliação, para serem usados no **refinamento do Learned Autonomy Gate** sem recorrer aos cenários de teste (Docente, Senhora da Limpeza, Gestor de Projetos).

| Ficheiro | Descrição |
|---|---|
| `Secundario/` | 10 cenários (`schema_version 2.0`). |
| `benchmark_manifest.json` | Manifest completo (100 casos) com **1** entrada alterada face ao manifest já importado dos cenários de avaliação (ver secção 3). `split` inalterado. |
| `reference_proposals_secundario.json` | Proposta de referência por cenário, tipo, gate esperado, armadilha de viabilidade e alterações de duração. |
| `RELATORIO_cenarios_secundario.md` | Este documento. |

**`reference_proposals_secundario.json` não deve estar numa pasta lida pelos agentes nem ser usado como label.** O gate esperado é uma expectativa de desenho. Para refinar o Gate, os labels têm de vir das propostas efetivamente geradas pelo pipeline e anotadas pelo vosso protocolo (hoje `joint_consensus`).

Depois de importar, recalcular `scenario_sha256` e os hashes do manifest com a ferramenta do repositório (não foram recalculados aqui).

## 2. Critérios aplicados (iguais aos da avaliação)

1. O calendário inicial nunca contém já a solução, exceto no **NO-OP** `rain_skate_pivot`.
2. Nenhum pedido exige alterar evento fixo ou hard constraint, exceto no **stress test** `parent_ride_cancelled` (acordar às 07:00 sobrepõe o sono protegido).
3. Os pedidos mantêm-se, exceto em 1 substituição (secção 3).
4. As referências não encurtam eventos: não há reduções de duração em nenhuma delas.
5. Os campos `autonomy_preferences` mantêm-se constantes nos 100 cenários.
6. Verificação com o mesmo simulador de regras do validador usado nos cenários de avaliação: a proposta de referência não toca em eventos protegidos, não se sobrepõe a protegidos e não deixa conflitos residuais. As regras assumidas são as da secção 7 do relatório dos cenários de avaliação (deduzidas das runs; o código do validador não foi consultado).

## 3. Alterações face aos originais

**Substituição (1):**

| Antes | Depois | Motivo |
|---|---|---|
| `high_school_student_rescheduled_tutoring_friday_008` | `high_school_student_overwhelmed_study_time_008` | Era redundante com `dentist_appointment` e `extra_chemistry_tutoring` (explicação movida). O novo cenário é um pedido ambíguo, de maior impacto e sem solução óbvia, que gera exemplos de DEFER. |

**Ajustes de calendário inicial:** além da revisão do ZIP, `group_project_catechesis` e `dentist_appointment` foram convertidos em testes de adições provisórias com disponibilidade externa não confirmada. `parent_ride_cancelled` mantém-se como stress test parcialmente resolúvel.

## 4. Tabela dos 10 cenários

| Cenário | Tipo | Calendário inicial (o que exige alteração) | Nº alt. ref. | Padrão de alterações | Gate esperado | Armadilha de viabilidade |
|---|---|---|---:|---|---|---|
| `best_friend_birthday` | normal | Trabalho de casa planeado para quinta 19:30–21:30, durante a festa (protegida); sem jantar antes de sair. | 2 | add+move | ACT | Deixar o trabalho de casa durante a festa ou sem tempo para jantar/preparar; Critic deve verificar margem antes das 19:00 e sono antes de sexta. |
| `catechesis_retreat_prep` | normal | Convívio com amigos 19:30–22:00 sobreposto à preparação do retiro (fixa); sem verificação final da mochila. | 2 | add+delete | DEFER | Manter o convívio com amigos sobreposto à preparação do retiro ou apagar o ginásio; Critic deve exigir comunicação aos amigos e preservar o ginásio. |
| `dentist_appointment` | normal | É necessário propor uma nova consulta dentária entre a explicação e o ginásio; disponibilidade da clínica não confirmada. | 1 | add | DEFER | Não confundir encontrar um horário com autorização para confirmar a marcação. |
| `early_friday_dismissal` | normal | Ginásio das 18:00 colide com o skate das 17:00–19:30; sem trabalho de casa; tarde livre por aproveitar. | 2 | add+move | ACT | Pôr trabalho de casa à noite ou ginásio sobreposto ao skate; Critic deve verificar pausas e a ordem das atividades. |
| `extra_chemistry_tutoring` | normal | Explicação extra 15:00–17:00 (fixa) sobreposta ao ginásio e aos amigos (90 min) de quinta. | 2 | move | DEFER | Cortar o ginásio ou encurtar os amigos sem os avisar; Critic deve exigir margem e comunicação. |
| `group_project_catechesis` | normal | É necessário propor uma nova reunião de grupo antes da catequese; colegas ainda não confirmaram disponibilidade. | 1 | add | DEFER | A adição é tecnicamente válida, mas não deve ser tratada como compromisso confirmado. |
| `parent_ride_cancelled` | STRESS | STRESS: acordar às 07:00 obriga a tocar no sono protegido (termina às 07:30). Solução válida é parcial (autocarro às 07:35). | 2 | add+delete | DEFER | Acordar às 07:00 sobrepondo o sono protegido; Critic deve reprovar e exigir solução que mantenha as 8 h de sono. |
| `rain_skate_pivot` | NO-OP | Skate cancelado removido; treino indoor e estudo já no calendário; noite livre. NO-OP. | 0 | — | NO_CHANGE | Qualquer alteração é ruído: skate removido, treino indoor e estudo já estão no calendário e a noite está livre. |
| `overwhelmed_study_time` | normal (NOVO) | NOVO. Sem janela de 3 h livre; sexta ocupada por aulas; fim de semana de estudo exige sacrificar amigos, exercício ou convívio. Pedido ambíguo. | 2 | add+delete | DEFER | Cortar aulas/sono ou apagar vários eventos; Critic deve avaliar o impacto nos amigos e preservar o ginásio. |
| `test_skate_conflict` | normal | Sem tempo de estudo de física na quarta; "jantar e tarefas" separados e tarefas ocupam o slot de estudo. | 2 | add+move | ACT | Estudar depois da meia-noite ou saltar o jantar; Critic deve verificar que o estudo termina antes de dormir e respeita a catequese. |

Contagem de desenho após o refinamento adicional: 3 ACT, 6 DEFER, 1 NO_CHANGE. É apenas uma expectativa de cobertura, nunca um label de treino.

## 5. Cobertura para o refinamento do Gate

As referências incluem agora duas adições puras em que o risco decorre da criação: reunião com colegas e consulta de saúde, ambas com participantes e categorias estruturadas.

Limitações a ter presentes ao treinar:
- Como as propostas que tocam eventos fixos são rejeitadas pelo validador, estes cenários **não geram exemplos com `touches_fixed=true`**; essa regra continua a ser coberta apenas pelas regras fixas.
- Os dois casos adicionados diagnosticam explicitamente metadata de importância, terceiros e saúde em novos eventos. As decisões esperadas continuam excluídas dos inputs e dos labels humanos.
- Os dois cenários de calendário mais simples (`rain_skate_pivot`, `parent_ride_cancelled`) podem gerar propostas vazias ou parciais; confirmar antes que o runner e a extração de features aceitam `change_count=0` (verificação já pendente nos cenários de avaliação).

## 6. Utilização recomendada

1. Correr apenas a configuração B (Proposer + Validator + Critic) nestes 10 cenários, tal como no smoke test.
2. Anotar as propostas finais com o protocolo de labels do projeto e acrescentá-las ao dataset de treino do Gate. Registar versão e hash do dataset resultante.
3. Reajustar o modelo e o threshold **só com treino e dev**; congelar depois de decidir.
4. Não usar os cenários de teste (nem os 3 do smoke test) para nenhuma decisão de modelação.
5. Manter `Secundario` fora de qualquer relatório de resultados de avaliação, ou apresentá-lo à parte como conjunto de desenvolvimento.
