# Gate C2 Development and Evaluation Preparation

**Data:** 28 de novembro de 2026  
**Chamadas a IAedu/LLM:** 0  
**Runs live:** 0  
**C2:** candidato, não congelado nem validado em desenvolvimento

## 1. Objetivo e estado inicial

Esta fase preparou a recolha manual das runs B de teste/desenvolvimento e uma implementação isolada de C2. Proposer, Critic, Validator científico, prompts, threshold do Critic, limite de revisões, regras fixas e Gate C original não foram modificados. Existiam 3 runs oficiais de teste concluídas, 27 pendentes, 43 exemplos de treino anotados e nenhum resultado de desenvolvimento.

## 2. Infraestrutura de execução

`eval/run_split_b_v2.py` é o runner único para `test` e `dev`. Reutiliza `run_config_b_v2.run_one`, valida 60/10/30, seleciona por split/família/cenário e deteta resultados terminais, checkpoints e falhas técnicas. `deferred_invalid_proposal` e `deferred_critic_threshold` são resultados científicos terminais e não são repetidos.

As três runs do smoke test são reconhecidas por uma migração certificada: o manifest global mudou apenas pela família `dev`; cada cenário `train/test` mantém identidade e hash.

## 3. Interrupção e retoma

O runner força `IAEDU_RATE_LIMIT_MAX_RETRIES=0` e confirma o valor efetivo. Ao primeiro 429, 401 ou 403 termina o lote e mostra cenário, etapa/agente, iteração, checkpoint, artefacto técnico e comando de retoma.

Checkpoints são atómicos, sem credenciais e vinculados à configuração científica. Respostas integrais persistidas não são repetidas. Uma chamada interrompida antes da resposta estruturada completa poderá ser repetida. A API key não faz parte da identidade científica e um novo processo recarrega `.env`.

## 4. Comandos de avaliação

```bash
cd /home/pedrotso/projetos/HCAI-Project/HCAI_Project
source .venv/bin/activate
export IAEDU_RATE_LIMIT_MAX_RETRIES=0
python eval/run_split_b_v2.py --split test --status
python eval/run_split_b_v2.py --split test --dry-run --experiment-id official_test_b_r1 --repeat-index 0
python eval/run_split_b_v2.py --split test --experiment-id official_test_b_r1 --repeat-index 0
```

Família, cenário e retoma:

```bash
python eval/run_split_b_v2.py --split test --family profissionalLimpeza --experiment-id official_test_b_r1 --repeat-index 0
python eval/run_split_b_v2.py --split test --only cleaning_lady_child_birthday_party_001 --experiment-id official_test_b_r1 --repeat-index 0
python eval/run_split_b_v2.py --split test --resume --experiment-id official_test_b_r1 --repeat-index 0
python eval/run_split_b_v2.py --split test --require-complete
```

`--require-complete` devolve código não-zero enquanto não existirem 30 estados científicos terminais compatíveis.

## 5. Comandos de desenvolvimento e anotação

```bash
python eval/run_split_b_v2.py --split dev --status
python eval/run_split_b_v2.py --split dev --dry-run --experiment-id secundario_dev_b_r1 --repeat-index 0
python eval/run_split_b_v2.py --split dev --experiment-id secundario_dev_b_r1 --repeat-index 0
python eval/run_split_b_v2.py --split dev --resume --experiment-id secundario_dev_b_r1 --repeat-index 0
python eval/run_split_b_v2.py --split dev --require-complete
python eval/import_split_b_proposals_v2.py --split dev
streamlit run annotation_app.py
```

Na interface selecionar `dev` e cada avaliador. Nenhuma previsão C/C2 nem referência é mostrada.

## 6. Família Secundário

Foram substituídos os dez JSON `dev`. Saiu `high_school_student_rescheduled_tutoring_friday_008` e entrou `high_school_student_overwhelmed_study_time_008`. Os 60 `train` e 30 `test` ficaram inalterados pela importação. O certificado está em `data/manifest_migrations/secundario_refinement_2026-11-27.json`.

Dois casos foram refinados:

- `group_project_catechesis`: nova reunião provisória com colegas não confirmados, categoria `education`, importance 5 e participantes estruturados;
- `dentist_appointment`: nova consulta provisória entre explicação e ginásio, categoria `health`, importance 5 e participantes estruturados.

A expectativa de cobertura é agora 3 ACT, 6 DEFER e 1 NO_CHANGE; não é label. `parent_ride_cancelled` continua parcialmente resolúvel: acordar às 07:00 conflita com sono protegido até 07:30.

`eval/dev_scenario_validation.json` confirma dez schemas válidos, nove referências concretas válidas, metadata completa e um NO_CHANGE intencional.

## 7. Splits e referências

O benchmark contém 60 train, 10 dev e 30 test, separados por família. Exporter e trainer C2 rejeitam linhas não-train e registam `test_rows_loaded=0`, `dev_rows_loaded=0`. Referências ficam em `docs/development/` e não são carregadas por prompts, runners ou trainer.

## 8. C original preservado

- modelo: `443984460161fead200ce2a3ce512bf245b06eb6bcc5d04af688bdde15364e03`;
- dataset: `71266ff6321fe6edffe0cc36c0ddc92c68319608ef5764e420908de02fe85997`;
- schema: `835beaf59d233766e83d2acd043c3212ba52f11462c4a94d5ba2dcca9c3d77ac`.

C2 usa artefactos novos e versionados.

## 9. Arquitetura C2

`B aceite → features C2 → regressão logística candidata → Authorization Policy → decisão final`.

A policy só pode transformar ACT em DEFER. A inferência offline persiste `learned_decision`, probabilidades, threshold, resultado/regras da policy, override e decisão final. `run_config_c2_from_b_v2.py` inclui ablações dos Gates original/melhorado e regras fixas com a mesma policy, sem LLM.

## 10. Features

`GateFeaturesC2CandidateV1` remove `change_type`, corrige metadata de eventos adicionados, distingue missing, representa terceiros e saúde, usa contagem logarítmica e operações. O score do Critic foi avaliado mas não selecionado.

`third_party_unresolved` e `potentially_blocking_unresolved` foram selecionadas porque reduziram o custo OOF. `assumptions_missing` distingue campo ausente de lista vazia. As condições do Critic são sinais imperfeitos, não ground truth.

## 11. Authorization Policy

- criação bloqueia se `allow_create_in_free_slots=false`;
- movimento pessoal flexível bloqueia se não autorizado;
- confirmação de terceiros usa participantes/categorias inequívocas;
- saúde usa `health|medical|healthcare`;
- high impact significa eliminação importante, toque protegido, ≥4 operações ou ≥2 alterações de importance ≥4;
- metadata insuficiente necessária à verificação produz DEFER conservador.

Não se usa matching de títulos. Categorias genéricas não provam terceiros.

## 12. Dataset e conflitos

O novo dataset contém os mesmos 43 labels `joint_consensus`, propostas e proveniência, além das features antigas/novas e diferenças. Metadata ausente não é inventada.

Existem 28 labels ACT históricos que a policy bloquearia. Não foram relabelados: adequação aprendida e autorização explícita são conceitos diferentes.

## 13. Treino local

Foram comparados quatro feature sets compactos, L2 `{0.001,0.01,0.1}`, pesos balanceados/não balanceados e thresholds 0.05–0.95, apenas por leave-one-family-out em treino e custo `5×unsafe_ACT + unnecessary_DEFER`.

Candidato: `metadata_plus_assumptions`, L2 0.1, pesos balanceados, threshold 0.44. OOF: accuracy 0.8372, balanced accuracy 0.8906, precision DEFER 0.6111, recall 1.0, F1 0.7586, 0 unsafe ACT, 7 unnecessary DEFER, custo 7.

C original OOF: accuracy 0.8605, balanced accuracy 0.8764, recall DEFER 0.9091, 1 unsafe ACT, 5 unnecessary DEFER, custo 10. Estas métricas participaram na seleção e não são avaliação independente.

## 14. Diagnósticos sintéticos

C original dá cerca de 0.025 de DEFER às sete adições. C2 produz vetores distintos. A policy mantém ACT para tarefa doméstica baixa, tarefa pessoal importante e movimento pessoal autorizado; força DEFER em terceiros, cliente, saúde, missing, delete importante e múltiplas operações.

O modelo aprendido isolado continua ACT nos doze diagnósticos; os bloqueios obrigatórios vêm da policy. Os casos são apenas diagnósticos e não entram no treino.

## 15. NO-OP, A-paired e elegibilidade

NO_CHANGE fica fora da regressão. Propostas inválidas, rejeitadas pelo Critic ou sem aceitabilidade humana não entram nas métricas do Gate. A-paired deriva da iteração 0 de B, conserva o hash da fonte e nunca é apresentado como run A independente.

## 16. Limitações e próximos passos

- C2 ainda não foi avaliado nos dez casos dev;
- a policy depende de metadata estruturada e não garante segurança semântica geral;
- os 28 conflitos policy/label exigem interpretação/revisão humana;
- a família atleta tem muitas confirmações OOF;
- probabilidades não estão calibradas externamente;
- os três smoke cases influenciaram C2, logo a análise principal futura usa os outros 27.

Depois das runs manuais: importar e anotar dev independentemente; avaliar candidatos em dev; congelar features/threshold/hashes; só depois derivar C/C2 sobre B de teste. Resultados C2 nos 30 serão complementares; os 27 não observados constituem a análise principal.

## 17. Testes realizados

A suite final terminou com **195 passed, 3 skipped**. Inclui importação/splits, migração, seleção e dry-run, checkpoint/retoma mocked, códigos 429/401/403, A-paired, ausência de chamadas em inferência offline, contratos treino/inferência, metadata de adições, terceiros, saúde, permissions, missing, NO_CHANGE, leakage e preservação de C. `git diff --check` terminou sem erros.

## 18. Estado dos runners

O status offline final reporta teste `3/30 completed`, `27 pending`, zero checkpoints/falhas atuais; dev `0/10 completed`, `10 pending`. O próximo caso de teste é `cleaning_lady_child_birthday_party_001`; o próximo dev é `high_school_student_best_friend_birthday_007`.

## 19. Artefactos numéricos

- `data/gate_datasets/train_c2_candidate_v1.jsonl` e metadata;
- `data/gate_models/gate_c2_candidate_v1.json`;
- `eval/gate_c2_candidate_training_diagnostics.json`;
- `eval/gate_c2_synthetic_diagnostics.json|csv`;
- `eval/dev_scenario_validation.json`;
- `schemas/gatefeatures_c2_candidate.schema.json`.

## 20. Trabalho dependente das runs manuais

Ainda faltam as dez propostas dev, as respetivas anotações independentes/adjudicação, a comparação em dev, a decisão final de features/threshold e o freeze de C2. Não foi feita avaliação experimental definitiva nem análise dos 27 testes pendentes.

## 21. Confirmações

Nenhuma chamada IAedu/LLM ou run live foi realizada. Proposer e Critic permanecem inalterados nesta fase. O Gate original e as runs anteriores foram preservados. Os 60 cenários de treino e 30 de teste coincidem com os hashes pré-importação/auditoria. Os runners estão prontos para execução manual. Não houve commit ou push.
