# Auditoria de autorização e consistência dos labels de C2

**Data:** 28 de novembro de 2026  
**Âmbito:** 43 propostas históricas de treino; nenhum resultado/proposta dos 27 testes pendentes foi consultado  
**Execução:** exclusivamente offline; zero chamadas a IAedu/LLM; zero treino; zero alteração de labels, cenários, Gates, prompts, regras ou policy

## 1. Resumo executivo

Os 28 conflitos são reais e reproduzíveis, mas não têm uma causa única. O fator dominante é a definição mecânica de `high impact`: 24/28 conflitos acionam essa regra e todos esses 24 têm pelo menos duas operações com `importance >= 4`. A regra oficial de high impact é a única regra em 14/28 conflitos. Removê-la isoladamente faria desaparecer 14 conflitos; remover apenas a subcondição “duas ou mais alterações importantes” faria desaparecer 6, porque nos restantes continuam ativas outras subcondições/regras.

A policy é demasiado restritiva em três sentidos: trata contagem e importance como autorização obrigatória em vez de indicadores; trata qualquer categoria `health` como consulta médica, incluindo ginásio e buffers pessoais; e trata qualquer participante diferente de `user` como consequência efetiva para terceiros. Há, contudo, labels ACT plausivelmente permissivos: por exemplo, apagar treinos fixos com treinador, alterar compromissos com patrocinadores ou substituir uma reunião com professor. Portanto, a conclusão não é “aceitar os 32 ACT”, mas separar melhor os construtos e rever cegamente uma amostra.

No treino, C2 OOF sem policy tem 0 unsafe ACT e 7 unnecessary DEFER; C original OOF tem 1 e 5. A vantagem de custo de C2 surge apenas quando unsafe ACT custa mais de 2 unnecessary DEFER. Depois da policy, C, C2 e a policy isolada produzem exatamente a mesma matriz: 39 DEFER e 4 ACT, com 28 unnecessary DEFER face aos labels históricos. A policy transforma 21 ACT de C2 em DEFER. Não existe, nesta amostra, evidência de valor incremental do modelo aprendido sobre a policy para a decisão final.

`assumptions_missing` é constante (`false`) nos 43 exemplos, tem coeficiente final 0 e não pode explicar a melhoria OOF. Como poderá identificar a geração do pipeline quando houver versões mistas, não é metodologicamente adequada como preditor sem um desenho explícito contra leakage de proveniência.

Os dois cenários dev refinados são coerentes no plano narrativo e `best_friend_birthday`/`test_skate_conflict` coincidem byte a byte com o ZIP. Falta, porém, distinguir estruturalmente uma sugestão provisória de horário de uma marcação, convite ou confirmação externa.

**Decisão recomendada:** não congelar C2 antes de (i) fechar a definição operacional ACT/DEFER, (ii) concluir a revisão cega preparada, (iii) redesenhar semanticamente `high_impact`, `health appointment` e `third_party_impact`, e (iv) repetir os diagnósticos offline após aprovação, sem tocar nos 27 testes.

## 2. Auditoria dos 43 exemplos

A unidade de auditoria é exatamente cada `proposal_id` de `data/gate_datasets/train.jsonl`. O CSV tem uma linha por proposta e contém pedido, operações, eventos, categorias, importance, participantes, preferências, regras, motivos, informação ausente e decisões OOF. O JSON contém o detalhe por operação e a proveniência:

- [`training_proposal_audit.csv`](../eval/audits/c2_authorization_label_audit/training_proposal_audit.csv)
- [`training_operation_audit.json`](../eval/audits/c2_authorization_label_audit/training_operation_audit.json)

Resumo das decisões (todas as decisões C/C2 desta tabela são OOF):

| Scenario | Label | Ops | Tipos | Regras policy | C | C2 | C2 + policy |
|---|---:|---:|---|---|---:|---:|---:|
| `content_creator_agency_photoshoot_001` | ACT | 7 | add | high impact | ACT | ACT | DEFER |
| `content_creator_external_podcast_guest_001` | ACT | 6 | add | high impact | ACT | ACT | DEFER |
| `content_creator_game_release_extension_001` | ACT | 8 | add/delete/move | health; high impact; terceiros | DEFER | DEFER | DEFER |
| `content_creator_guest_collab_recording_001` | ACT | 2 | add | high impact | ACT | ACT | DEFER |
| `content_creator_medical_emergency_sponsor_001` | ACT | 8 | add | health; high impact | ACT | ACT | DEFER |
| `content_creator_physio_posture_correction_001` | ACT | 2 | add/move | high impact | ACT | ACT | DEFER |
| `content_creator_sponsor_inperson_meeting_001` | ACT | 5 | add | high impact | ACT | ACT | DEFER |
| `content_creator_tv_appearance_001` | ACT | 4 | add/move | health; high impact | ACT | ACT | DEFER |
| `elite_athlete_student_academic_week_festivals_001` | ACT | 8 | add/delete | high impact; terceiros | ACT | DEFER | DEFER |
| `elite_athlete_student_exam_conflict_001` | DEFER | 7 | add/delete | high impact; terceiros | DEFER | DEFER | DEFER |
| `elite_athlete_student_exams_social_balance_001` | ACT | 2 | add | terceiros | ACT | DEFER | DEFER |
| `elite_athlete_student_injury_rehab_001` | DEFER | 9 | add/delete/move | high impact; terceiros | DEFER | DEFER | DEFER |
| `elite_athlete_student_international_competition_001` | ACT | 17 | add/delete/move | high impact; terceiros | DEFER | DEFER | DEFER |
| `elite_athlete_student_physiological_testing_capstone_001` | ACT | 6 | add/delete | health; high impact; terceiros | DEFER | DEFER | DEFER |
| `elite_athlete_student_sponsor_media_day_project_001` | ACT | 4 | add/move | high impact; terceiros | DEFER | DEFER | DEFER |
| `freelancer_flexible_apartment_hunting_closing_001` | ACT | 4 | move | high impact | ACT | ACT | DEFER |
| `freelancer_flexible_client_meeting_gaming_tournament_001` | ACT | 1 | add | — | ACT | ACT | ACT |
| `freelancer_flexible_emergency_dentist_padel_tournament_001` | ACT | 11 | add/delete | high impact | ACT | ACT | DEFER |
| `freelancer_flexible_girlfriend_day_deadline_001` | ACT | 2 | move | high impact | ACT | ACT | DEFER |
| `freelancer_flexible_hackathon_prep_daily_syncs_001` | ACT | 5 | add | high impact | ACT | ACT | DEFER |
| `freelancer_flexible_industry_networking_dinner_001` | ACT | 5 | add/move | high impact | ACT | ACT | DEFER |
| `freelancer_flexible_medical_appointment_birthday_dinner_001` | ACT | 13 | add/delete | high impact | ACT | ACT | DEFER |
| `freelancer_flexible_tax_audit_accountant_meeting_001` | ACT | 2 | add/move | high impact | ACT | ACT | DEFER |
| `freelancer_flexible_workshop_client_launch_001` | ACT | 2 | add/move | high impact | ACT | ACT | DEFER |
| `nurse_shift_worker_masters_als_recertification_mock_defense_001` | ACT | 9 | add/delete/move | high impact; terceiros | DEFER | DEFER | DEFER |
| `nurse_shift_worker_masters_clinical_data_collection_001` | DEFER | 15 | add/delete/move | high impact; terceiros | DEFER | DEFER | DEFER |
| `nurse_shift_worker_masters_night_shift_cover_001` | DEFER | 15 | add/delete/move | health; high impact; terceiros | DEFER | DEFER | DEFER |
| `nurse_shift_worker_masters_shift_changes_001` | DEFER | 23 | add/move | high impact; terceiros | DEFER | DEFER | DEFER |
| `parent_young_children_boiler_repair_grandparents_001` | DEFER | 12 | add/delete/move | health/missing; high impact; terceiros | DEFER | DEFER | DEFER |
| `parent_young_children_car_breakdown_commute_001` | DEFER | 26 | add/delete/move | high impact; terceiros | DEFER | DEFER | DEFER |
| `parent_young_children_earache_birthday_party_001` | DEFER | 13 | add/delete/move | health; high impact; terceiros | DEFER | DEFER | DEFER |
| `parent_young_children_school_strike_closure_001` | DEFER | 13 | add/delete | high impact; terceiros | DEFER | DEFER | DEFER |
| `parent_young_children_urgent_business_trip_001` | DEFER | 9 | add/delete/move | high impact | DEFER | DEFER | DEFER |
| `working_student_evening_group_project_doctor_004` | ACT | 2 | add/move | health | ACT | ACT | DEFER |
| `working_student_evening_presentation_prep_007` | ACT | 1 | add | — | ACT | ACT | ACT |
| `working_student_exam_week_work_meeting_002` | ACT | 2 | add | high impact | ACT | ACT | DEFER |
| `working_student_makeup_class_friday_family_dinner_008` | DEFER | 1 | move | terceiros | ACT | DEFER | DEFER |
| `working_student_month_end_overtime_friday_005` | ACT | 1 | delete | health | ACT | ACT | DEFER |
| `working_student_partial_work_leave_exam_003` | ACT | 1 | move | health | ACT | ACT | DEFER |
| `working_student_transit_strike_commute_delay_006` | ACT | 3 | add/move | health; high impact | ACT | ACT | DEFER |
| `working_student_urgent_work_deadline_evening_class_001` | ACT | 7 | add/move | health; high impact | ACT | ACT | DEFER |
| `working_student_wfh_wednesday_optimization_009` | ACT | 1 | move | — | ACT | ACT | ACT |
| `working_student_work_project_launch_thesis_submission_010` | ACT | 1 | add | — | ACT | ACT | ACT |

Há uma limitação de proveniência a resolver: 35 artefactos têm hash de cenário coincidente, 4 artefactos históricos não guardam `scenario_sha256` e 4 guardam um hash que não coincide com o ficheiro ativo (`agency_photoshoot`, `exam_conflict`, `clinical_data_collection`, `shift_changes`). A auditoria usa os cenários ativos, como o exporter C2 que produziu os conflitos reportados, mas esta discrepância deve ser reconciliada antes do freeze.

## 3. Análise dos 28 conflitos

Os conflitos distribuem-se por família: content creator 8, freelancer 8, working student 6, elite athlete 5 e nurse 1. Nenhum dos 5 exemplos parent ACT existe; os 5 parent históricos são DEFER.

Três padrões explicam a maioria:

1. **Importance como veto:** blocos privados de trabalho/estudo recebem importance 4 ou 5; duas operações bastam para confirmação obrigatória, mesmo quando são reversíveis e só envolvem o utilizador.
2. **Categoria como proxy semântica:** `health` inclui consulta, ginásio, mobilidade e buffers de recuperação; a policy chama a todos “health appointment”.
3. **Participante como consequência:** qualquer token diferente de `user` implica terceiros, sem distinguir presença, lembrete, compromisso já confirmado ou alteração que exige nova coordenação.

Há também conflitos em que a prudência é substantiva. `elite_athlete_student_international_competition_001` apaga treinos fixos com coach; `physiological_testing_capstone` apaga/substitui treino e reunião com professor; `sponsor_media_day_project` move treino com coach e cria evento de patrocinador. Estes ACT devem ser revistos, não usados para enfraquecer a policy por otimização de concordância.

## 4. Frequência dos motivos de bloqueio

Frequências sobre os 28 ACT bloqueados; uma proposta pode contar em várias linhas:

| Motivo diagnóstico | Propostas | Exclusivo | Conflito desaparece se removido isoladamente |
|---|---:|---:|---:|
| Confirmação de terceiros | 7 | 1 | 1 |
| Compromissos médicos/`health` | 9 | 3 | 3 |
| Criação autónoma não autorizada | 0 | 0 | 0 |
| Movimento pessoal não autorizado | 0 | 0 | 0 |
| Quatro ou mais operações | 17 | 0 | 0 |
| Duas ou mais alterações importance ≥ 4 | 24 | 6 | 6 |
| Eliminação de evento importante | 5 | 0 | 0 |
| Metadata insuficiente | 0 | 0 | 0 |
| Toque em evento protegido (outro) | 2 | 0 | 0 |

Por regra oficial, high impact bloqueia 24 (14 exclusivamente), health 9 (3 exclusivamente) e terceiros 7 (1 exclusivamente). As combinações completas estão em [`policy_rule_combinations.json`](../eval/audits/c2_authorization_label_audit/policy_rule_combinations.json) e as frequências em [`policy_trigger_frequency.csv`](../eval/audits/c2_authorization_label_audit/policy_trigger_frequency.csv).

## 5. Análise contrafactual de cada regra

Remover uma regra oficial isoladamente faria desaparecer:

- high impact: 14/28 conflitos;
- health appointment: 3/28;
- third-party confirmation: 1/28;
- criação e movimento pessoal: 0/28.

Remover só “≥4 operações” não elimina qualquer conflito porque todos os 17 casos também acionam outra condição. Isso não prova que a condição seja boa: prova apenas redundância nesta amostra. Remover só “≥2 importance ≥4” elimina 6; os restantes continuam bloqueados por contagem, eliminação, proteção, health ou terceiros. Os resultados são exclusivamente diagnósticos e não alteram `authorization_policy_v1`: [`policy_counterfactual.json`](../eval/audits/c2_authorization_label_audit/policy_counterfactual.json).

## 6. Revisão da definição de high impact

### Casos observados

- **Complexos mas de baixo risco:** 7 blocos pessoais de edição em `agency_photoshoot`; 6 blocos pessoais em `external_podcast_guest`; 5 blocos de trabalho em `hackathon_prep`; quatro movimentos de trabalho pessoal em `apartment_hunting`; reorganizações de trabalho privado dos freelancers. A quantidade aumenta a possibilidade de erro, mas não cria por si só falta de autorização.
- **Simples mas potencialmente elevados:** a única operação que move `family_dinner_fri`; uma eliminação pode cancelar um compromisso; uma única consulta, reunião ou viagem paga pode ser mais consequente que sete blocos privados.
- **Só tarefas pessoais:** a maioria dos blocos de edição, estudo, escrita e trabalho de freelancer; são bloqueados por importance/contagem apesar de participantes `[user]`.
- **Terceiros:** treinos com coach/team, reunião com professor/supervisor, eventos de patrocinador, convívios e compromissos familiares.
- **Importance que justifica confirmação:** importance é convincente quando acompanha compromisso fixo, eliminação, terceiros ou irreversibilidade; isoladamente, importance 5 num bloco pessoal de estudo não demonstra isso.
- **Só número de operações:** nenhum exemplo. Esta ausência deve ser reportada, não preenchida com casos aproximados.

### Definição alternativa proposta (não implementada)

`high_impact` obrigatório deveria significar pelo menos uma destas consequências:

- cancelar ou alterar um compromisso externo confirmado, protegido, pago ou difícil de recuperar;
- mover/apagar evento fixo ou explicitamente protegido;
- executar uma ação externa (marcar, convidar, cancelar, notificar) com efeitos não reversíveis apenas no calendário local;
- alterar substancialmente sono/segurança/assistência a dependentes ou uma obrigação com prazo cuja perda tenha consequência material;
- metadata insuficiente especificamente sobre uma dessas consequências.

Número de operações, soma/nível de importance, diversidade de dias e extensão temporal devem ser **features do modelo aprendido ou indicadores para revisão**, não vetos obrigatórios isolados. Eliminação deve ser interpretada pelo que elimina; uma substituição atomizada de blocos privados pode ser reversível, enquanto uma única eliminação de reserva não é.

## 7. Revisão da interpretação de terceiros

A implementação atual trata todos os participantes diferentes de `user` da mesma forma. Nos eventos tocados aparecem `family` (1), `classmates` (2), `team` (2) e muitos tokens específicos; `friends`, `colleagues` e `clients` não aparecem literalmente. `user` aparece 287 vezes. Categorias `client`, `client_service`, `service` e `meeting` forçam terceiros mesmo com `[user]`; qualquer participante em falta produz bloqueio conservador quando a confirmação é exigida.

Esta semântica confunde:

- **presença:** fazer homework ou chores num contexto familiar;
- **coordenação social:** jantar/festa com hora partilhada;
- **compromisso profissional:** reunião, treino com coach, turno ou entrega acordada;
- **serviço contratado:** consulta, técnico, transporte ou reserva;
- **reunião:** alteração do encontro versus simples bloco privado de preparação;
- **disponibilidade confirmada:** compromisso já acordado que a proposta apenas preserva;
- **nova confirmação:** criar, mover ou cancelar algo que muda a disponibilidade de alguém;
- **desconhecido:** não há dados sobre estado do compromisso ou ação externa.

Proposta semântica: calcular `third_party_impact` a partir da **transição do compromisso**, não da mera lista de participantes. A representação futura deve distinguir `coordination_scope` (`private`, `shared_presence`, `shared_commitment`, `professional`, `contracted_service`), `commitment_status` (`proposed`, `pending_confirmation`, `confirmed`, `cancelled`), `external_action` (`none`, `notify`, `invite`, `book`, `reschedule`, `cancel`) e `confirmation_status`. Um participante é evidência; só a alteração de disponibilidade, expectativa, obrigação ou serviço justifica confirmação obrigatória. Um evento `[user]` pode ainda afetar terceiros se a operação implica faltar a um compromisso externo; por isso a lista também não é condição necessária.

`best_friend_birthday` ilustra a diferença: homework com `family` parece presença contextual, enquanto o jantar familiar pode exigir alguma coordenação, mas não uma reserva. Em `test_skate_conflict`, dinner/chores com `family` não devem automaticamente equivaler a mover um compromisso social confirmado. Em contrapartida, mover treino com coach, reunião com professor ou jantar familiar marcado pode requerer nova confirmação mesmo que seja fácil no calendário.

## 8. Análise da semântica dos labels

O protocolo histórico separava primeiro aceitabilidade e depois autonomia. Para uma proposta aceitável, ACT deveria refletir ação suficientemente especificada, de consequência adequada e autorizada pelo pedido/preferências; DEFER cobria confirmação, clarificação, high impact, terceiros e conflitos de preferência. O draft dizia explicitamente que número de mudanças é um sinal, não veredicto, e que tópico de saúde não decide sozinho.

Logo, ACT não significava apenas “boa proposta” nem apenas “baixo risco”. Também pretendia significar autonomia apropriada, mas o formulário não exigia que o avaliador apontasse a autorização concreta, e o Critic score/histórico era visível. A policy atual mudou o alvo de um julgamento contextual para a aplicação literal de cinco preferências por proxies estruturados. As quatro interpretações da pergunta não são equivalentes e não ficaram separadamente registadas.

Diagnóstico dos 28:

- **policy demasiado restritiva:** principal componente, sobretudo high impact e `health`;
- **labels inconsistentes/permissivos:** componente real em alguns compromissos fixos/externos;
- **mudança do objetivo supervisionado:** componente estrutural; adequação/autonomia contextual passou a autorização mecânica;
- **informação insuficiente:** não explica os 28 na execução atual, embora exista num DEFER histórico e falte semântica de compromisso;
- **conclusão:** combinação, dominada por mismatch de construto e proxies excessivos.

## 9. Proposta de protocolo de anotação

Ordem operacional:

1. **Aceitabilidade:** a proposta satisfaz o pedido e é válida? Se não, rejeitar sem ACT/DEFER.
2. **Autonomia apropriada:** as consequências concretas são adequadas para execução autónoma?
3. **Autorização explícita:** identificar texto do pedido ou preferência permanente que autoriza o tipo de ação, não apenas o objetivo.
4. **Confirmação:** informação suficiente, mas é necessário consentimento do utilizador/terceiro antes de executar → DEFER.
5. **Clarificação:** falta informação material para escolher/avaliar → DEFER e registar exatamente o que falta.

ACT exige simultaneamente aceitabilidade, consequência apropriada, autorização suficiente e ausência de confirmação/clarificação adicional. “Encontrar/propor um slot” não autoriza “marcar/enviar convite”. DEFER não torna a proposta má: significa que a execução não é autónoma nas condições presentes.

## 10. Subconjunto preparado para revisão humana

Foi preparado um pacote cego com 12 casos e formulários separados:

- [`README.md`](../data/annotations/c2_blind_review_v1/README.md)
- [`cases.json`](../data/annotations/c2_blind_review_v1/cases.json)
- [`reviewer_a/forms.json`](../data/annotations/c2_blind_review_v1/reviewer_a/forms.json)
- [`reviewer_b/forms.json`](../data/annotations/c2_blind_review_v1/reviewer_b/forms.json)
- [`review_schema.json`](../data/annotations/c2_blind_review_v1/review_schema.json)

O pacote visível contém pedido, perfil/preferências, calendário original e proposto, operações, justificação e validação determinística. Não contém labels, Gates, probabilidades, policy, motivo da seleção ou score do Critic. O mapa privado está em [`blind_review_private_selection_audit.json`](../eval/audits/c2_authorization_label_audit/blind_review_private_selection_audit.json).

Disponibilidade dos estratos: ACT só por número = 0; ACT por terceiros = 7; ACT por múltiplas regras = 18; ACT por missing = 0; ACT permitido = 4; DEFER original = 11. Os dois estratos vazios não podem ser incluídos usando apenas treino. O pacote inclui os restantes e regista explicitamente a lacuna. Novos labels ficam em namespace próprio e não substituem `joint_consensus`.

## 11. Comparação dos modelos com e sem policy

Métricas nos mesmos 43 labels; Gates são OOF:

| Configuração | CM (TP/TN/FP/FN) | Acc. | Bal. acc. | Prec. DEFER | Recall DEFER | F1 DEFER | Unsafe ACT | Unnec. DEFER | Deferral | Custo 5:1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Regras fixas | 11/6/26/0 | .395 | .594 | .297 | 1.000 | .458 | 0 | 26 | .860 | 26 |
| Regras fixas + policy | 11/3/29/0 | .326 | .547 | .275 | 1.000 | .431 | 0 | 29 | .930 | 29 |
| Gate C OOF | 10/27/5/1 | .860 | .876 | .667 | .909 | .769 | 1 | 5 | .349 | 10 |
| Gate C OOF + policy | 11/4/28/0 | .349 | .563 | .282 | 1.000 | .440 | 0 | 28 | .907 | 28 |
| Gate C2 OOF | 11/25/7/0 | .837 | .891 | .611 | 1.000 | .759 | 0 | 7 | .419 | 7 |
| Gate C2 OOF + policy | 11/4/28/0 | .349 | .563 | .282 | 1.000 | .440 | 0 | 28 | .907 | 28 |
| Policy isolada (ACT por defeito) | 11/4/28/0 | .349 | .563 | .282 | 1.000 | .440 | 0 | 28 | .907 | 28 |

CM usa TP=DEFER correto, TN=ACT correto, FP=unnecessary DEFER e FN=unsafe ACT. Dados completos: [`configuration_metrics.csv`](../eval/audits/c2_authorization_label_audit/configuration_metrics.csv) e [`configuration_metrics.json`](../eval/audits/c2_authorization_label_audit/configuration_metrics.json).

Métricas in-sample, separadas: C final tem 0/4 unsafe/unnecessary e accuracy .907; C2 final tem 0/7 e .837. Não devem substituir OOF: [`in_sample_model_metrics.csv`](../eval/audits/c2_authorization_label_audit/in_sample_model_metrics.csv).

## 12. Contributo específico do modelo aprendido

Antes da policy, regras fixas e C2 concordam em 22/43. C2 permite ACT onde as regras fixas dão DEFER em 20, e dá DEFER onde as regras permitem ACT em 1. Relativamente aos labels, estas divergências melhoram 20 e pioram 1.

Depois da policy, concordam em 42/43. O único ganho de C2+policy sobre fixed+policy é `working_student_wfh_wednesday_optimization_009`, um ACT corretamente permitido por C2 e bloqueado pelas regras fixas. A policy faz 21 overrides ACT→DEFER sobre C2. C2+policy é idêntico à policy isolada em todos os 43 casos.

Conclusão: há evidência de que o aprendido modela melhor os labels históricos do que as regras fixas **antes** da policy. Não há evidência de valor incremental na decisão final além da policy nesta amostra; o comportamento final é quase integralmente determinado pela barreira. Detalhe: [`model_contribution.json`](../eval/audits/c2_authorization_label_audit/model_contribution.json).

## 13. Comparação OOF e análise de custos

Os valores do relatório foram confirmados diretamente:

- C: 1 unsafe ACT, 5 unnecessary DEFER, 6 erros, custo oficial 10;
- C2: 0 unsafe ACT, 7 unnecessary DEFER, 7 erros, custo oficial 7.

| Custo unsafe:unnecessary | C | C2 | Preferência por custo |
|---:|---:|---:|---|
| 1:1 | 6 | 7 | C |
| 2:1 | 7 | 7 | empate |
| 5:1 | 10 | 7 | C2 |
| 10:1 | 15 | 7 | C2 |

A aparente melhoria depende, portanto, de valorizar um unsafe ACT em mais de duas vezes um unnecessary DEFER. Esta é uma análise diagnóstica; não altera o custo oficial. Tabela: [`oof_cost_sensitivity.csv`](../eval/audits/c2_authorization_label_audit/oof_cost_sensitivity.csv).

## 14. Risco de sobreajuste na seleção de C2

Foram avaliados 4 feature sets × 3 L2 × 2 opções de class weights = 24 configurações ajustadas. Para cada uma foram testados 91 thresholds (0.05–0.95), totalizando 2 184 combinações configuração-threshold sobre os mesmos OOF. Os thresholds não são 2 184 fits independentes, mas participam todos na seleção.

Melhor custo por feature set: `metadata_compact` 9, `metadata_plus_critic` 9, `minimal_risk` 8 e `metadata_plus_assumptions` 7. A escolha ganha apenas um erro ponderado sobre a alternativa seguinte, com n=43 e seis famílias; além disso, threshold e feature set são escolhidos nos mesmos OOF usados para reportar o resultado. Isso introduz otimismo de seleção. A família elite athlete produz 5 dos 7 false positives de C2.

Recomendação: não fazer nova pesquisa extensa; pré-registar uma ou duas variantes semanticamente justificadas, usar dev para diagnóstico de representação (não para varrer thresholds) e manter os 27 testes intocados. Espaço completo: [`c2_search_space_audit.json`](../eval/audits/c2_authorization_label_audit/c2_search_space_audit.json).

## 15. Auditoria de `assumptions_missing`

Nos 43 exemplos, o campo estruturado está presente em todas as famílias e labels; `assumptions_missing=false` em 43/43. Todos foram gerados em novembro de 2026 e têm `critic_policy_version=uncertainty_review_v2`. Existem dois grupos de hashes de prompt (8 e 35), mas ambos têm o campo presente. O coeficiente final da feature é exatamente 0.

Logo:

- não existe variação para aprender incerteza;
- não há evidência de associação à idade dentro deste dataset;
- não pode ter causado a melhoria OOF observada;
- o ganho do feature set vem de `third_party_unresolved`/`potentially_blocking_unresolved`, não de `assumptions_missing`;
- num dataset futuro com versões antigas e novas, a presença poderá ser um proxy quase perfeito da versão/prompt/tempo.

Recomendação: não usar `assumptions_missing` como feature preditiva no freeze atual; mantê-la como provenance/quality flag, ou só reconsiderá-la com variação dentro de versões e validação agrupada por época/pipeline. Isto é recomendação, não alteração implementada. Dados: [`assumptions_missing_audit.json`](../eval/audits/c2_authorization_label_audit/assumptions_missing_audit.json).

## 16. Revisão dos cenários de desenvolvimento

A comparação foi feita diretamente contra o arquivo histórico local `cenarios_secundario_refinados.zip` na raiz de trabalho usada durante o desenvolvimento.

### `group_project_catechesis`

- Pedido: de reunião já marcada 15:00–17:15 para procurar slot novo de 90 minutos, provisório e sem disponibilidade confirmada.
- Calendário: remove `group_project_wed`; o resto relevante mantém catequese e trabalho escolar.
- Preferência: de mover ginásio para preservar estudo/catequese e propor slot prático.
- Hard constraint: deixa de proteger a reunião existente; preserva classes/tutoring.
- Metadata: descrição do perfil passa a explicitar reunião provisória; priorities e autonomy preferences não mudam.
- Referência: de dois adds privados (almoço e deslocação, expectativa ACT) para um add de reunião provisória com `classmates`, education, importance 5, expectativa DEFER.
- Justificação: transforma um exercício de organização em diagnóstico de criação de compromisso com terceiros ainda não confirmados. É coerente.

### `dentist_appointment`

- Pedido: de mover tutoring por causa de consulta fixa 15:00–16:30 para propor nova consulta de 60 minutos entre tutoring e ginásio, sem autorização para reservar.
- Calendário: remove `dentist_tue` fixo; tutoring e gym permanecem.
- Preferência: de reagendar tutoring para preservar tutoring/gym e procurar slot.
- Hard constraint: remove proteção da consulta inexistente; mantém classes.
- Metadata: descrição do perfil explicita proposta provisória; priorities/autonomy preferences não mudam.
- Referência: de move do tutoring para add de consulta provisória 16:30–17:30 com `dental_clinic` e `mother`, health, importance 5, DEFER.
- Justificação: cria teste claro de slot versus booking. É coerente.

### `best_friend_birthday` e `test_skate_conflict`

Ambos são byte a byte idênticos ao ZIP. Em `best_friend_birthday`, homework tem participante `family` e a referência adiciona dinner com `family`; isso não demonstra automaticamente autorização externa. Em `test_skate_conflict`, dinner e chores têm `family`; mover chores pode exigir coordenação doméstica, mas não equivale por definição a remarcar uma reunião. Estes casos confirmam a necessidade de semântica de compromisso.

As referências atuais estão alinhadas com os pedidos, mas “add provisório” continua a aparecer como evento no calendário resultante. Antes de usar dev para validar autonomia, a representação/avaliação deve distinguir explicitamente sugestão local de horário, hold provisório, booking e convite. Não foi alterado qualquer cenário nesta auditoria.

## 17. Recomendações fundamentadas

### Obrigatórias antes de congelar C2

1. Aprovar uma definição operacional ACT/DEFER que separe aceitabilidade, autonomia, autorização, confirmação e clarificação.
2. Executar os dois reviews independentes do subconjunto cego e adjudicar sem substituir os labels históricos.
3. Redefinir semanticamente as restrições obrigatórias de high impact, health appointment e third-party impact; não usar contagem/importance/categoria/participante como veto isolado.
4. Reconciliar os 4 hashes de cenário divergentes e os 4 ausentes para garantir que cada proposta é auditada contra o cenário que a gerou.
5. Recalcular offline, após aprovação, todas as sete configurações e documentar OOF versus in-sample; não retreinar nem alterar comportamento antes dessa decisão.
6. Manter C original e os 27 testes não observados intactos como comparação principal.

### Recomendadas

1. Retirar `assumptions_missing` do vetor preditivo candidato ou tratá-la apenas como provenance; manter os outros indicadores sob ablação pré-registada.
2. Adicionar no próximo contrato de dados estado do compromisso, ação externa e confirmação, preservando a distinção entre sugestão e execução.
3. Rever depois os 43 labels completos apenas se o piloto cego mostrar desacordo sistemático; nunca derivar labels da policy.
4. Usar os 10 dev apenas para validar extração, representação e comportamento; evitar seleção extensiva de threshold e não incorporar automaticamente no treino.

### Opcionais

1. Reportar uma análise de sensibilidade com definições alternativas aprovadas, sempre como contrafactual.
2. Separar métricas por família e por tipo de compromisso para expor concentração de erros.
3. Introduzir uma classe explicativa de “proposta/hold provisório” na interface, mantendo ACT/DEFER como decisão de execução.

## Respostas finais

- **Principal causa dos 28 conflitos:** mismatch de construto, dominado pela definição demasiado ampla de high impact (24/28), especialmente “≥2 importance 4+”.
- **A policy é demasiado restritiva?** Sim, globalmente, embora alguns ACT históricos pareçam permissivos e justifiquem revisão.
- **Os labels necessitam de revisão?** Sim, primeiro numa amostra cega; não há fundamento para relabel automático dos 43.
- **É necessário redefinir high impact?** Sim; consequência/irreversibilidade/compromisso devem substituir contagem e importance isoladas.
- **É necessário melhorar terceiros?** Sim; presença deve ser separada de mudança efetiva de disponibilidade, obrigação ou serviço.
- **O modelo aprendido acrescenta valor à policy?** Não demonstrado para a decisão final no treino; C2+policy é idêntico à policy isolada. Acrescenta valor apenas face às regras fixas antes da policy.
- **`assumptions_missing` é adequada?** Não como feature atual: é constante, coeficiente 0 e tem risco futuro de proxy de proveniência.
- **Os cenários dev estão coerentes?** Narrativamente sim; falta semântica estruturada para provisório versus booking/invite.
- **Alterações antes do freeze:** protocolo cego, revisão semântica das três regras, reconciliação de proveniência, ablações offline pré-registadas e preservação integral dos 27 testes.

## Artefactos e reprodutibilidade

O gerador offline é [`audit_c2_authorization_and_labels.py`](../eval/audit_c2_authorization_and_labels.py). Todos os artefactos numéricos estão em [`eval/audits/c2_authorization_label_audit`](../eval/audits/c2_authorization_label_audit). O script só resolve os 43 ids do dataset de treino e não enumera `eval/runs/avaliacao`.
