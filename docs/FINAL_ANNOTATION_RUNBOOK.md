# Runbook final: freeze, anotação e análise

## Contrato aprovado

A avaliação final usa exclusivamente `reviewer_a`. As justificações e observações são opcionais. Não existe acordo interavaliador, adjudicação ou sensibilidade baseada em acordo. Os labels completos e aplicáveis de `reviewer_a` são usados diretamente. A interface identifica Scenario ID e `Proposal run A`/`Proposal run B`, por decisão humana posterior ao freeze e anterior a qualquer anotação. Nas runs B mostra ainda o número de iterações, as operações e rationale de cada versão e a explicação qualitativa das revisões; scores, regras, Gates, policies, probabilidades e referências permanecem ocultos. A ausência de um segundo avaliador, a visibilidade A/B e a exposição assimétrica do percurso B são limitações metodológicas.

Existem 30 cenários e 59 propostas únicas: um par inicial/final idêntico é mostrado uma vez e identificado como `Proposal run A/B (idêntica)`. A navegação segue a interface histórica por `Profile family` → `Scenario` → `Proposal`; o último seletor mostra `Proposal run A` para a proposta inicial do Proposer ou `Proposal run B` para a proposta terminal Proposer+Critic. A apresentação do pedido, calendários, operações, rationale, restrições e preferências reutiliza diretamente o renderer de treino/desenvolvimento de `annotation_app.py`; antes dos julgamentos, uma secção adicional documenta o percurso apenas das runs B. A proveniência completa continua em `provenance_private.json`. O `profile_id` redundante permanece `blind_profile`.

## Proveniência das runs B

`eval/audits/final_gate_selection_2026-11-28/frozen_test_b_runs_v1.json` contém, por cenário, experiment ID, run ID, caminho, SHA-256 dos bytes do artefacto, hashes canónicos das propostas e calendários e estado terminal. Valores estruturados usam JSON UTF-8 canónico com `sort_keys=true`, separadores `(',', ':')` e `ensure_ascii=false`. O hash agregado é o SHA-256 da lista canónica das 30 entradas em ordem de Scenario ID.

Preparação de pacotes, derivação C1/C2 e construção das tabelas chamam a mesma verificação do manifesto. Os pacotes reais registam hashes do pacote público, proveniência privada e ordem. A finalização humana regista o hash de `reviewer_a/forms.json` usado na análise.

## Dois commits e ausência de autorreferência

O primeiro commit contém os componentes científicos, protocolo, cenários e runs B congelados. Depois desse commit, o freeze proposto é regenerado com `--components-commit <HASH_DO_PRIMEIRO_COMMIT>`. O script de aprovação verifica que os hashes existem tanto no working tree como nesse commit.

O freeze selado não tenta conter o hash do commit que o contém. É incluído num segundo commit de aprovação; a tag `freeze-final-2026-11-29` aponta para esse segundo commit. Assim:

- `components_commit`: identifica exatamente código, modelos, dados, cenários e runs usados;
- segundo commit/tag: identifica o registo de aprovação selado.

Nunca usar `git add .`. O pathspec revisto é `eval/audits/final_gate_selection_2026-11-28/frozen_component_paths.txt`. `.env`, keys, credenciais, ambientes virtuais e temporários são excluídos.

## Sequência operacional

### 1. Estado, testes, hashes e dry-run

```bash
git status --short
git diff --cached --quiet
.venv/bin/python eval/freeze_test_b_runs_v1.py --verify
.venv/bin/python eval/prepare_test_annotation_packets_v1.py --validate-dev
.venv/bin/python eval/prepare_test_annotation_packets_v1.py --dry-run-test-structure
.venv/bin/python eval/derive_frozen_test_gates_v1.py --dry-run
.venv/bin/pytest -q tests/test_test_annotation_v1.py tests/test_annotation_workflow_v1.py tests/test_evaluation_statistics_v1.py tests/test_calendar_view.py tests/test_workflow_v2.py tests/test_gate_c2_preparation.py tests/test_authorization_policy_semantic.py tests/test_offline_architecture_audit.py
```

O dry-run exerce os contratos reais de modelos/features nas propostas elegíveis, mas nunca imprime nem persiste decisões, probabilidades ou policies.

### 2. Primeiro commit: componentes congelados

Regerar e rever o pathspec:

```bash
.venv/bin/python eval/create_final_freeze_record.py
.venv/bin/python eval/prepare_freeze_commit_pathspec_v1.py --write
.venv/bin/python eval/create_final_freeze_record.py
git add --pathspec-from-file=eval/audits/final_gate_selection_2026-11-28/frozen_component_paths.txt
git diff --cached --name-status
.venv/bin/python eval/prepare_freeze_commit_pathspec_v1.py --verify-staged
git commit -m "Freeze final evaluation components"
```

O freeze proposto sem `--components-commit` é apenas preview e não pode ser aprovado.

### 3. Selar e criar o segundo commit/tag

```bash
.venv/bin/python eval/create_final_freeze_record.py --components-commit HEAD
.venv/bin/python eval/approve_final_freeze.py --confirm-final-freeze
git add eval/audits/final_gate_selection_2026-11-28/FINAL_EXPERIMENT_FREEZE_RECORD_PROPOSED.json eval/audits/final_gate_selection_2026-11-28/FINAL_EXPERIMENT_FREEZE_RECORD.json
git diff --cached --name-status
git commit -m "Approve final evaluation freeze"
git tag -a freeze-final-2026-11-29 -m "Final frozen evaluation protocol and artifacts"
```

Push, caso desejado, é uma ação posterior e explícita; não faz parte destes scripts.

### 4. Pacotes e interface single-reviewer

```bash
.venv/bin/python eval/prepare_test_annotation_packets_v1.py --confirm-after-freeze
.venv/bin/python eval/verify_annotation_package_v1.py
.venv/bin/streamlit run test_annotation_app.py --server.headless true --server.port 8501 -- --annotator reviewer_a
```

`--server.headless true` evita a tentativa de abrir automaticamente um browser via `gio` em WSL. A correção técnica de timezone aplicada antes de qualquer julgamento humano está registada em `eval/audits/final_gate_selection_2026-11-28/POST_FREEZE_INTERFACE_FIX_2026-11-29.json`; não altera propostas, labels ou componentes científicos.

Progresso:

```bash
.venv/bin/python eval/annotation_workflow_v1.py status
```

Finalização completa, por defeito:

```bash
.venv/bin/python eval/annotation_workflow_v1.py finalize
```

Contingência parcial, apenas com confirmação e razão:

```bash
.venv/bin/python eval/annotation_workflow_v1.py finalize --allow-partial --confirm-partial --partial-reason "Prazo encerrado em AAAA-MM-DD HH:MM; avaliações restantes não realizadas"
```

`human_review_finalization.json` preserva o âmbito e os hashes dos julgamentos; não preenche labels em falta.

### 5. Derivação e análise offline

A-paired é derivado das mesmas fontes B listadas no manifesto. Os batches preservam resultados existentes e verificam a respetiva proveniência:

```bash
.venv/bin/python eval/derive_frozen_a_paired_v1.py --dry-run
.venv/bin/python eval/derive_frozen_a_paired_v1.py --confirm-frozen
.venv/bin/python eval/derive_frozen_test_gates_v1.py --confirm-frozen
.venv/bin/python eval/build_final_analysis_rows_v1.py --output-dir eval/audits/final_evaluation
.venv/bin/python eval/final_evaluation_metrics_v1.py --input eval/audits/final_evaluation/analysis_rows.json --output eval/audits/final_evaluation/gate_metrics.json
```

As ablações de regras/policies são construídas offline por `build_final_analysis_rows_v1.py`; não há chamadas a LLM. A tabela end-to-end mantém os 30 cenários, mesmo em finalização parcial.
