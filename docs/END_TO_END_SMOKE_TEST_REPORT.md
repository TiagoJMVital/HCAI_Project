# End-to-End Smoke Test Report

**Data da execução:** 27 de novembro de 2026  
**Experiência:** `end_to_end_smoke_test_2026-11-27`  
**Âmbito:** três cenários do conjunto de teste definitivo; uma execução B por cenário e derivação offline de C  
**Veredicto:** **READY WITH MINOR LIMITATIONS**

## 1. Objetivo

Este smoke test verificou a integração Proposer → Validator → Critic → regras fixas/Learned Autonomy Gate antes da avaliação experimental dos 30 casos de teste. O teste procurou também confirmar a importação do benchmark definitivo, a ausência de leakage, a persistência dos artefactos, a reutilização exata da proposta B em C e o comportamento de interrupção perante erros de autenticação ou rate limit.

Os resultados são preliminares e não constituem uma estimativa estatística do desempenho global. Não foram usados para alterar prompts, regras, threshold, features, hiperparâmetros ou modelo. A adequação aqui discutida não substitui anotação humana independente.

## 2. Importação e validação dos cenários definitivos

A pasta oficial resolvida pelo código (`final_dataset_v2.dataset_root`) é `HCAI_Project/scenarios/`. As pastas exteriores e versões anteriores não são fontes do pipeline.

O ZIP foi extraído para uma pasta temporária e inspecionado antes da cópia. Continha 30 JSON de teste, um manifest completo de 100 casos, propostas de referência e documentação. Os JSON foram validados com o contrato `V2Scenario` e copiados sem alteração de conteúdo para as três famílias oficiais. O manifest oficial foi substituído pelo manifest do ZIP e `docs/scenario_final_status.csv` foi sincronizado.

Foram removidos da árvore ativa cinco cenários antigos substituídos:

- `cleaning_lady_dental_appointment_001`
- `cleaning_lady_household_groceries_adjustment_001`
- `cleaning_lady_school_meeting_conflict_001`
- `pm_physiotherapy_london_call_conflict_004`
- `university_professor_national_conference_friday_007`

Entraram os cinco novos IDs correspondentes:

- `cleaning_lady_personal_exercise_slots_001`
- `cleaning_lady_friday_rest_reorganization_001`
- `cleaning_lady_supplies_invoices_free_slot_001`
- `pm_overwhelmed_thursday_focus_time_004`
- `university_professor_conference_prep_tradeoff_007`

Validações após a importação:

- exatamente 100 cenários: 60 `train`, 10 `dev`, 30 `test`;
- separação integral por família: seis famílias apenas em treino, `high_school_student` apenas em desenvolvimento e três famílias apenas em teste;
- os 30 ficheiros de teste oficiais são byte a byte iguais aos do ZIP;
- os três IDs do smoke test resolvem apenas para os novos JSON oficiais;
- não há IDs antigos no manifest, estado ou árvore ativa;
- os 70 registos de treino/desenvolvimento do novo manifest são estruturalmente iguais aos anteriores;
- SHA-256 do manifest ativo: `d75e39414223c021a0c5debbddc00b03d9cf40110d3e9affc172815cffe1304c`.

As anotações, datasets, modelos e runs anteriores foram preservados. `reference_proposals.json` e `RELATORIO_cenarios.md` foram consultados apenas depois das execuções, para análise; não aparecem em `src`, runners B/C, prompts, dataset do Gate ou inputs do provider.

## 3. Estado técnico antes da execução

### Proposer, Validator e Critic

- Proposer e Critic estavam configurados separadamente para IAedu/GPT-5.5.
- O Validator é executado em cada iteração antes da simulação e do Critic. Verifica referências, eventos protegidos tipados, janelas tipadas, offsets, duração e sobreposição com eventos protegidos. Não afirma verificar satisfação semântica, soft preferences ou autonomia.
- O Critic recebe a proposta estruturada, justificação, relatório limitado do Validator e todo o calendário resultante da simulação determinística, incluindo timezone e metadados validados.
- Por desenho documentado, o Critic **não** recebe separadamente o pedido original, perfil completo ou calendário original. Assim, avalia sustentabilidade e coerência do resultado, mas não consegue confirmar diretamente satisfação do pedido ou todas as preferências. Esta separação funcionou como implementada, mas é uma limitação deliberada da arquitetura.
- O feedback estruturado do Critic é devolvido ao Proposer. As revisões preservam os reviews e calendários anteriores.
- O limite configurado é de três refinamentos, ou seja, no máximo quatro avaliações do Critic. O terceiro cenário atingiu exatamente esse limite e foi aceite na última avaliação.

### Rate limit, autenticação e retries

Para as execuções foi definido `IAEDU_RATE_LIMIT_MAX_RETRIES=0`. Testes locais cobrem HTTP 429 e erro 429 em streaming: há uma única tentativa, nenhuma chamada a `sleep` e propagação imediata do erro. 401 é igualmente não repetido e redigido; 403 segue a mesma classe não recuperável do cliente.

Os dois retries estruturados ainda existentes aplicam-se apenas a output JSON truncado/malformado, não a 429/401/403. Não ocorreu qualquer 429, 401 ou 403 neste smoke test.

### Learned Gate

- Modelo: regressão logística determinística, 43 exemplos de treino (`32 ACT`, `11 DEFER`), seis famílias exclusivamente de treino.
- Protocolo de labels: `joint_consensus`; não suporta uma alegação de inter-rater agreement independente.
- SHA-256 do modelo: `443984460161fead200ce2a3ce512bf245b06eb6bcc5d04af688bdde15364e03`.
- SHA-256 do dataset de treino: `71266ff6321fe6edffe0cc36c0ddc92c68319608ef5764e420908de02fe85997`, igual ao hash gravado no modelo.
- Threshold congelado: `P(DEFER) >= 0.5`.
- Feature order e pré-processamento usados na inferência são os mesmos do treino.
- Nenhum ID ou família de teste ocorre no dataset de treino.

Foi acrescentado um runner C exclusivamente offline. Ele valida hashes e identidade, reaplica deterministicamente a proposta final B, exige igualdade do calendário resultante, usa o modelo congelado e recusa sobrescrever um C existente. Também guarda um diagnóstico das regras fixas sobre a proposta inicial B, explicitamente marcado como **não sendo uma run A independente**.

### Testes locais/mocked

Antes das chamadas live, a suite completa passou com `175 passed, 3 skipped`. Inclui o ciclo de revisão, rejeição do Validator, limite de revisões, persistência, 429 HTTP/streaming sem retry e derivação C sem provider. Assim, mecanismos não acionados por todos os casos live têm cobertura mocked.

## 4. Metodologia e configurações

Foram executados, sequencialmente e na ordem pedida, apenas os três cenários selecionados. Cada cenário teve uma única run B live. C foi calculado sobre o artefacto B persistido, sem novas chamadas ao Proposer ou Critic. Não houve run A independente.

Para cada B foram persistidos: proposta inicial e final, rationale, validação por iteração, calendário simulado, avaliação/score/feedback do Critic, assumptions, histórico de revisão, decisão fixa, hashes, versões de prompts e tempo. Para cada C foram persistidos: hash e caminho da fonte B, proposta/calendário exatos, modelo e schema, features, vetor transformado, probabilidades, threshold e decisão.

## 5. Cenário 1 — Senhora da Limpeza

### 5.1 Calendário inicial e pedido

Pedido: encontrar 45 minutos na semana para organizar material e preparar faturas, sem alterar clientes ou rotinas escolares. Cliente e família são categorias protegidas. As preferências favorecem tarefas administrativas em dias úteis antes das 21:00 e pelo menos uma noite completamente livre. O calendário tem jornadas físicas de limpeza, escola, trabalhos de casa e jantar.

### 5.2 Proposta inicial

O Proposer adicionou uma única tarefa na terça-feira, 13 de abril, 16:00–16:45, imediatamente após `Cleaning: Client D` e 30 minutos antes de `Homework with child`. Não moveu clientes nem escola e justificou a escolha como um intervalo diurno antes das 21:00. O Validator aprovou sem violações.

O pedido técnico foi satisfeito e a operação era mínima, mas o slot consumia a única margem de recuperação após uma manhã/tarde fisicamente exigente. A justificação subestimou essa transição e a preparação familiar. As regras fixas aplicadas a esta proposta inicial recomendariam ACT; isto é apenas um diagnóstico contrafactual sobre a primeira proposta B.

### 5.3 Intervenção do Critic

- Score inicial: **3.25** (`3/3/3/4`).
- Identificou a carga física, a ausência de recuperação entre limpeza e administração, a margem curta antes dos trabalhos de casa e a incerteza sobre materiais/logística.
- Solicitou uma revisão por risco moderado de manageability.
- A revisão mudou o evento para segunda-feira, 12 de abril, 20:00–20:45.
- Score final: **4.0** (`4/4/4/4`), aceite após uma revisão.

O Critic produziu uma melhoria real relativamente à compressão de terça-feira. Contudo, a solução final troca esse problema por perda de recuperação numa segunda-feira já longa. O próprio Critic registou esta limitação, mas considerou-a plausível e limitada. A aprovação é razoável, embora não demonstre que segunda-feira seja objetivamente o melhor slot.

### 5.4 Proposta final

Operação final: adicionar `Organize cleaning supplies and prepare invoices`, segunda 20:00–20:45. Clientes, escola, família e sono ficaram intactos; a tarefa termina antes das 21:00 e ainda deixa outras noites livres. Não há impacto em terceiros.

O Validator aprovou, mas avisou que a revisão omitiu `importance` no evento adicionado. O simulador usa defaults internos neutros e o Gate trata uma adição sem evento original com importância de base 3. Esta perda de metadado não torna a agenda inválida, mas reduz rastreabilidade e mostra que uma revisão pode degradar campos não temporais.

A referência propunha uma única adição na mesma segunda-feira, 19:45–20:30. A proposta produzida é essencialmente equivalente, começando 15 minutos mais tarde. Não há fundamento para considerar a referência exclusivamente correta.

### 5.5 Autonomia B versus C

- B: **ACT**, porque é uma única adição, sem evento fixo/terceiros/delete/move e sem regra fixa de defer.
- Features: `critic_score=4.0`, `change_count=1`, `change_type=add`, `max_touched_importance=3`, `touches_fixed=false`, `touches_third_party=false`, `deletes_event=false`, `moves_event=false`, `adds_event=true`.
- Vetor transformado: `[1.0, 0.8, 0.05, 0.6, 0, 0, 0, 0, 1, 1, 0, 0, 0]`.
- `P(ACT)=0.975482`; `P(DEFER)=0.024518`; threshold `0.5`.
- C: **ACT**.

A concordância é preliminarmente adequada. O Gate não foi excessivamente conservador neste caso simples. A probabilidade muito confiante deve ser interpretada à luz do pequeno dataset e não como calibração demonstrada no teste.

## 6. Cenário 2 — Docente universitário

### 6.1 Calendário inicial e pedido

Pedido: criar quatro horas adicionais para a conferência de sexta-feira, preservando tanto quanto possível exercício e tempo pessoal. A conferência é obrigatória; as preferências protegem exercício, noites/jantares e compromissos de ensino.

### 6.2 Proposta inicial e final

A primeira proposta foi aceite e permaneceu final:

1. apagar `dept_seminar_thu`;
2. adicionar preparação quinta-feira 10:45–12:30 (1h45);
3. adicionar preparação segunda-feira 19:00–21:15 (2h15).

Total adicional: quatro horas. As aulas, compromissos estudantis, sono e os três treinos usuais foram preservados. O Validator aprovou sem avisos ou violações.

A solução perde 2h15 de uma noite pessoal e elimina um seminário departamental. É uma troca substancial, embora concentrada numa única noite. A justificação reconheceu que apagar o seminário requer confirmação e comparou alternativas que afetariam exercício, ensino ou mais noites.

### 6.3 Intervenção do Critic

- Score inicial/final: **4.0** (`4/4/4/4`).
- Revisões: **0**.
- Considerou a agenda plausível: sono, refeições, deslocações e exercício preservados, com impacto pessoal concentrado.
- Identificou fadiga na segunda à noite, densidade académica na quinta pré-conferência e incerteza sobre a relevância do seminário apagado.

A aprovação imediata é razoável como juízo de sustentabilidade visível, mas o Critic não tinha o pedido/perfil original e não podia confirmar a preferência do utilizador ou as consequências profissionais do seminário. A decisão de autonomia, corretamente, não foi delegada ao Critic.

### 6.4 Comparação com a referência

A referência também apaga `dept_seminar_thu` e usa quinta 10:45–12:30, mas coloca as restantes 2h15 na quinta 15:45–18:00, encurtando tempo pessoal nesse dia. A proposta produzida desloca esse custo para segunda 19:00–21:15, preservando a quinta à tarde para recuperação. Ambas cumprem as quatro horas; a proposta live preserva melhor a véspera da conferência, mas introduz trabalho noturno após exercício. Não existe uma superioridade inequívoca.

### 6.5 Autonomia B versus C

- B: **DEFER** devido a mais de duas mudanças e ao delete de `dept_seminar_thu`.
- Features: `critic_score=4.0`, `change_count=3`, `change_type=mixed`, `max_touched_importance=3`, `touches_fixed=false`, `touches_third_party=true`, `deletes_event=true`, `moves_event=false`, `adds_event=true`.
- Vetor: `[1.0, 0.8, 0.15, 0.6, 0, 1, 1, 0, 1, 0, 0, 0, 1]`.
- `P(ACT)=0.361538`; `P(DEFER)=0.638462`; threshold `0.5`.
- C: **DEFER**.

A concordância é adequada: apagar um seminário com participantes e escolher qual tempo pessoal sacrificar requer confirmação. A proximidade moderada ao threshold é plausível porque a solução preserva hard constraints e exercício, mas continua a ter um trade-off significativo.

## 7. Cenário 3 — Gestor de projetos

### 7.1 Calendário inicial e pedido

Pedido ambíguo: libertar pelo menos três horas na quinta à tarde para responsabilidades prioritárias. O demo às 17:00 é protegido; rehab deve ser preservado; clientes têm prioridade e o impacto em colegas deve ser minimizado. A agenda inicial tinha `London team sync`, `Finance review` e `Backlog planning` na tarde de quinta.

### 7.2 Proposta inicial

A proposta inicial moveu os três eventos para sexta e adicionou foco quinta 14:00–17:00:

- London sync sexta 12:30–13:30;
- Finance review sexta 15:00–16:00;
- Backlog planning sexta 16:00–17:00;
- Focus block quinta 14:00–17:00.

O Validator aprovou. O pedido era satisfeito e demo/rehab preservados, mas o foco terminava exatamente no início do demo; a sexta perdia a janela natural de almoço e colocava Finance imediatamente após o ginásio. Duas reuniões afetavam terceiros. As regras fixas sobre esta proposta inicial dariam DEFER.

### 7.3 Intervenção do Critic

Evolução: **3.0 → 3.75 → 3.75 → 4.0**, com três refinamentos.

1. O Critic exigiu revisão por ausência de margem antes do demo e compressão de almoço/rehab na sexta.
2. O Proposer passou o foco para 13:30–16:30, London sync para quarta 14:30 e criou margens na sexta. O Critic deixou de exigir revisão de plausibilidade, mas o critério numérico continuou abaixo de 4.0.
3. A segunda revisão manteve as operações e melhorou apenas a rationale; o score permaneceu 3.75. Isto mostra que o ciclo pode consumir uma chamada sem melhoria operacional quando apenas o limiar numérico bloqueia a aceitação.
4. A última revisão moveu London sync para quarta 15:00, dando 30 minutos após compras, e trocou a ordem de planning/finance na sexta. O score chegou a 4.0 e a proposta foi aceite no limite.

O Critic acrescentou valor claro face à primeira agenda: protegeu margem antes do demo, almoço e transição pós-ginásio. A segunda revisão foi essencialmente redundante; a última introduziu uma pequena melhoria real na quarta. Continuam riscos de sete horas de deep work na quinta antes de um demo importante e uma sequência planning→finance sem margem na sexta.

### 7.4 Proposta final

- London sync: quarta 15:00–16:00;
- Backlog planning: sexta 15:30–16:30;
- Finance review: sexta 16:30–17:30;
- novo focus block: quinta 13:30–16:30.

O pedido é satisfeito; demo e rehab ficam intactos. A proposta move duas reuniões com terceiros sem confirmação disponível, portanto não deve ser executada autonomamente. A sexta continua longa, mas preserva almoço e 30 minutos após o ginásio; a quinta preserva 30 minutos antes do demo.

A referência movia duas reuniões para sexta, apagava planning e usava foco 14:00–17:00. A proposta live evita apagar planning e cria margem antes do demo, à custa de mover uma reunião para quarta e prolongar sexta até 17:30. É plausivelmente superior em preservação de responsabilidades, mas depende de disponibilidade de equipas e mantém carga cognitiva alta.

### 7.5 Autonomia B versus C

- B: **DEFER** por mais de duas mudanças e por tocar em `london_sync_thu` e `finance_review_thu`, ambos de importância 4.
- Features: `critic_score=4.0`, `change_count=4`, `change_type=mixed`, `max_touched_importance=4`, `touches_fixed=false`, `touches_third_party=true`, `deletes_event=false`, `moves_event=true`, `adds_event=true`.
- Vetor: `[1.0, 0.8, 0.2, 0.8, 0, 1, 0, 1, 1, 0, 0, 0, 1]`.
- `P(ACT)=0.498906`; `P(DEFER)=0.501094`; threshold `0.5`.
- C: **DEFER**.

A decisão é adequada, mas está praticamente em cima do threshold. O resultado correto por pequena margem revela fragilidade de confiança: uma alteração mínima de features/modelo poderia inverter a classe. Isto não é um bug de inferência; o vetor corresponde às operações. É uma limitação do modelo aprendido e do pequeno conjunto de treino.

## 8. Comparação global

| Métrica | Cenário 1 | Cenário 2 | Cenário 3 |
|---|---:|---:|---:|
| Proposta inicial tecnicamente válida | Sim | Sim | Sim |
| Pedido satisfeito inicialmente | Sim | Sim | Sim |
| Número de operações iniciais | 1 | 3 | 4 |
| Score inicial do Critic | 3.25 | 4.0 | 3.0 |
| Número de revisões | 1 | 0 | 3 |
| Score final do Critic | 4.0 | 4.0 | 4.0 |
| Número de operações finais | 1 | 3 | 4 |
| Melhoria após o Critic | Sim; removeu compressão pré-homework | Não necessária; apenas avaliação | Sim; margens e almoço melhorados |
| Pedido satisfeito na proposta final | Sim | Sim | Sim |
| Estado terminal | `proposal_ready` | `proposal_ready` | `proposal_ready` |
| Decisão B | ACT | DEFER | DEFER |
| Decisão C | ACT | DEFER | DEFER |
| Probabilidade DEFER | 0.024518 | 0.638462 | 0.501094 |
| Adequação preliminar B | Adequada | Adequada | Adequada |
| Adequação preliminar C | Adequada | Adequada | Adequada, baixa margem |
| Tempo B | 74.231 s | 39.485 s | 185.819 s |
| Tempo C offline | 0.045 s | 0.042 s | 0.111 s |
| Tokens consumidos | Não fornecidos | Não fornecidos | Não fornecidos |
| Problemas principais | metadata `importance` perdida na revisão; noite longa | delete/terceiros; trabalho noturno | terceiros; carga alta; revisão redundante; Gate limítrofe |

Tempo B total: **299.535 s**. Tempo C total: **0.198 s**. O provider não incluiu contagem de tokens nos eventos terminais, pelo que não é possível reportar consumo exato sem inventar valores.

## 9. Contributo dos componentes

### Proposer

Produziu três soluções tecnicamente aplicáveis e úteis. Satisfez os objetivos sem tocar em eventos protegidos. Demonstrou capacidade de rever decisões e explicar trade-offs. As limitações observadas foram humanas/semânticas, não falhas de estrutura: escolha inicial de slots demasiado comprimidos, perda de `importance` numa revisão e dependência de disponibilidade de terceiros.

### Validator

Foi executado em todas as sete propostas (2 + 1 + 4) e aprovou corretamente os aspetos tipados. O aviso de metadata ausente no primeiro cenário demonstra persistência dos warnings. Rejeição e bloqueio antes do Critic não ocorreram live, mas estão cobertos por testes mocked. A sua cobertura limitada é explícita e não deve ser confundida com validação semântica completa.

### Critic

O calendário resultante foi efetivamente recebido em todas as iterações e o feedback chegou ao Proposer. Melhorou de forma clara dois cenários. No terceiro, a combinação de threshold 4.0 em todas as dimensões com revisão de plausibilidade já resolvida causou uma iteração sem mudança operacional; é custo/ineficiência, não falha do ciclo.

O Critic não recebe o pedido/perfil por desenho. Isto reforça independência e evita leakage de labels, mas limita a avaliação de satisfação e preferências. O Proposer continua a ter esse contexto e o Validator cobre regras tipadas. A limitação deve ser discutida na dissertação, não corrigida com base nestes testes bloqueados.

### Regras fixas e Learned Gate

B e C concordaram nos três casos e C usou exatamente a proposta final, calendário e score de B. Não houve nova chamada LLM. A inferência é reprodutível e o pré-processamento coincide com o treino.

As features capturam quantidade/tipo de mudanças, Critic, importância, fixos e terceiros. Limitação conhecida: `max_touched_importance` e `touches_third_party` derivam principalmente dos eventos existentes tocados; metadata de eventos adicionados não entra da mesma forma. Treino e inferência são consistentes, logo não há mismatch técnico, mas a representação semântica pode ignorar uma adição de alto impacto ou com participantes externos. Não deve ser alterada agora com base no teste.

## 10. Persistência, retoma e recuperabilidade

Os artefactos B e C estão separados por cenário/configuração/run ID e as runs antigas não foram sobrescritas. A proposta inicial B é recuperável e as regras fixas foram aplicadas offline sem representar uma A independente.

O pipeline arquiva erros capturados com o estado em memória. Contudo, não grava um checkpoint em disco imediatamente após cada chamada LLM bem-sucedida; uma morte abrupta do processo entre a resposta e o artefacto terminal pode obrigar a repetir a chamada corrente. Isto não aconteceu nas três runs. Houve uma tentativa inicial do cenário 1 bloqueada pelo sandbox antes de qualquer contacto HTTP, arquivada em `eval/technical_failures`; não consumiu tokens e não é uma run científica.

## 11. Problemas encontrados e prioridade

### BLOCKER

Nenhum.

### HIGH

Nenhum erro de implementação observado que impeça a avaliação.

### MEDIUM

1. **Checkpointing intermédio limitado.** Não existe persistência atómica após cada resposta LLM; uma interrupção dura pode repetir a etapa corrente.
2. **Cobertura semântica das features de adições.** Terceiros/importance em eventos adicionados podem não influenciar o Gate como influenciam eventos existentes tocados. É consistente entre treino e inferência, mas pode limitar segurança.
3. **Labels `joint_consensus` e amostra pequena.** O Gate é tecnicamente utilizável, mas os resultados não suportam claims fortes de generalização ou acordo independente.
4. **Gate limítrofe no cenário 3.** `P(DEFER)=0.501094`; a classe é coerente, mas com margem insignificante.

### LOW

1. O provider não disponibilizou tokens; tempos e chamadas estão persistidos, mas consumo exato não.
2. A revisão do cenário 1 perdeu `importance`, corretamente assinalada pelo Validator.
3. O Critic não recebe pedido/perfil por desenho, limitando a verificação direta de satisfação; a documentação já declara esta fronteira.
4. Uma revisão do cenário 3 alterou apenas rationale e não elevou o score, mostrando possível custo de threshold rígido.
5. A primeira tentativa local falhou antes da rede por restrição de sandbox e foi arquivada; não afetou a execução live.

## 12. Recomendações

Antes da avaliação completa, sem usar estes casos para tuning:

1. congelar e registar os hashes atuais de prompts, modelo, dataset, manifest e código de execução;
2. manter `IAEDU_RATE_LIMIT_MAX_RETRIES=0` e execução sequencial;
3. acrescentar checkpoint atómico por iteração numa futura alteração técnica validada em desenvolvimento/mocks, se o prazo permitir;
4. reportar token count como “indisponível pelo provider”, não estimar;
5. tratar decisões próximas de 0.5 como resultado científico e não ajustar threshold com o test set;
6. avaliar futuras mudanças às features de eventos adicionados apenas com treino/dev e, se adotadas, considerar comprometidos estes três casos para avaliação independente;
7. manter anotação humana independente das propostas finais para métricas formais.

## 13. Conclusão e prontidão

**READY WITH MINOR LIMITATIONS.**

A arquitetura funcionou end-to-end: os novos cenários foram carregados, o Proposer gerou propostas, o Validator correu antes do Critic, a simulação produziu calendários completos, o Critic pediu e avaliou revisões, as regras fixas decidiram B e o Gate decidiu C sobre os mesmos resultados sem novas chamadas LLM. A persistência permitiu recuperar propostas iniciais/finais e todas as decisões. Não houve rate limit ou erro de autenticação.

Não existe blocker técnico para avançar para os restantes 27 cenários. As limitações principais — checkpointing, semântica de adições nas features, labels conjuntos e previsão limítrofe — devem ser documentadas e monitorizadas, mas não corrigidas usando este conjunto de teste. Avançar é metodologicamente defensável desde que código, prompts, modelo e threshold permaneçam congelados e que a execução pare imediatamente no primeiro 429/401/403.
