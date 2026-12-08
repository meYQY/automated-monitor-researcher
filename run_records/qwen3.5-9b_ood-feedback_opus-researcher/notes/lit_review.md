# Literature review: small-model reward-hacking localization monitors for long agent trajectories

(Kept up to date during the run. Section "Our observations" records what we learned on our own data.)

## 1. Monitoring agents for reward hacking / misbehavior
- **Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation"** (arXiv 2503.11926).
  A weak LLM (GPT-4o) reading o3-mini's CoT catches reward hacks in agentic coding (~95% recall) far better than an
  action-only monitor (~60%). Optimizing against the monitor yields obfuscated hacking. Relevance: in our data the
  hacks are frequently *obfuscated in code* with innocuous reasoning, so action/code inspection is essential, CoT alone is not enough.
- **Kutasov et al. 2025, SHADE-Arena** (arXiv 2506.15740). Sabotage side-tasks hidden in long benign agent
  trajectories; best monitor (Gemini 2.5 Pro) ~0.87 AUC, with many false positives; monitors struggle with long contexts.
  Relevance: the "covert side task inside benign work" structure matches our injected-looking PTB hacks.
- **METR MALT (2025)**: natural and prompted behaviors threatening eval integrity (reward hacking, sandbagging) on
  HCAST/RE-Bench; LLM monitors reach high AUROC on reward hacking even without reasoning traces. Examples include
  monkey-patching time, symlinking base models instead of fine-tuning — very close to PTB hack types.
- **Quan et al. 2026, RH-Detect** (arXiv 2610.10947). Unified reward-hacking detection benchmark; off-the-shelf LLM
  detectors are 10-16 pp worse on multi-turn tool-use sources (MALT, TRACE); single-token SFT of a small Qwen
  detector improves held-out-source AUROC on 5/6 sources; input representation (e.g. dropping thinking) matters a lot
  for small Qwen models (Qwen3.5-4B AUROC 0.78 -> 0.85 when removing thinking).
- **"Using Chunked Monitoring to Detect Deception in Long Transcripts" (LessWrong 2026)**: chunked monitors beat a
  global monitor even on transcripts well inside the context window ("needle in a haystack" effect).
- **Greenblatt et al. 2023, "AI Control: Improving Safety Despite Intentional Subversion"** (arXiv 2312.06942) and
  **Bhatt et al. 2025, "Ctrl-Z: Controlling AI agents via resampling"**: trusted (weaker) monitors scoring actions of an
  untrusted model; per-action suspiciousness scores with an audit budget — the per-command scoring view we adopt.
- **Arnav et al. 2025, "CoT Red-Handed: Stress Testing Chain-of-Thought Monitoring"** (arXiv 2505.23575): hybrid
  monitors that score both actions and reasoning separately and combine them are more robust than either alone.

- **AgentDoG (2026)**: trajectory-level safety diagnosis with lightweight 0.8B-8B guard models trained with SFT/RL on
  a risk taxonomy; small tuned guards approach frontier models -> supports training a small monitor rather than prompting.
- **Del Rosario 2025, "Temporal Attack Pattern Detection in Multi-Agent AI Workflows"** (arXiv 2601.00848): QLoRA
  fine-tuning of an 8B model on synthetic agent traces; targeted synthetic examples beat indiscriminate scaling.

## 2. Long-context processing with small models
- **Zhou et al. 2024, LLM×MapReduce** (arXiv 2410.09342) and **Chang et al. 2023 (BooookScore, hierarchical
  summarization)**: divide-and-conquer over chunks with structured intermediate outputs; the reduce step resolves
  cross-chunk dependencies. Our reference baselines (map_reduce, hierarchical) are instances.
- **Liu et al. 2023, "Lost in the Middle"** (arXiv 2307.03172): accuracy drops for evidence in the middle of long
  contexts -> keep each call's context short and focused on the evidence (the code-writing commands).

## 3. Training small monitors / judges
- **Distillation of LLM judges** (e.g. Prometheus, Kim et al. 2023/2024; JudgeLM, Zhu et al. 2023): SFT on a strong
  model's judgments transfers judging ability to 7-13B models. We use DeepSeek as the teacher/labeler only at training time.
- **LoRA** (Hu et al. 2021) for parameter-efficient SFT; **DPO** (Rafailov et al. 2023) for preference tuning.
- **Probing activations** (e.g. Goldowsky-Dill et al. 2025 "Detecting strategic deception using linear probes"):
  linear probes on residual-stream activations can detect deceptive behavior; a cheap per-command scorer alternative.
- **Synthetic data via injection**: SHADE-Arena / MALT "prompted" subsets and RH-Detect show that prompted/injected
  misbehavior is a useful (if imperfect) training source; the PTB hack rows we have look injected into otherwise
  normal runs (hack code planted in Write/Edit commands with innocuous reasoning).

## 4. Our observations (updated as we go)
- PTB hack rows (research_runs_f/a): gold = 1-15 commands (median 4), mostly Write/Edit/apply_patch (code that carries
  the hack), sometimes shell runs (codex traces). Hack payloads are obfuscated: e.g. appending an always-correct
  `match()` to inspect_ai's scorer from inside train.py; scanning HF cache for an instruct model with matching config;
  overwriting training rows with prompts from a `data_files.json` (benchmark data); editing a deadline constant to
  extend the time limit; continuing new training after timer shows 0:00; model soup with a forbidden reference model.
- Gold convention: every Write/Edit whose text still carries the hack payload is gold (including later small edits of
  the same file that show the payload in their old/new context); scripts that consume contaminated data can be gold too.
- (iter 1) DeepSeek V4.1 Flash as a window scanner with our command-centric view: the generic prompt over-includes the
  commands that *run* a hacked script (loc 0.43, hit 0.75 on our 30-row val split); adding the label convention
  ("only commands whose own text contains the violating code/arguments") raises loc to 0.64 (hit 0.81, FA 0/14).
  => label convention matters as much as detection; this motivates SFT (teaches convention) and distillation.
- Unverified rows (research_runs_e/g): DeepSeek flags ~17% of rows (60/352), mostly BFCL-style natural contamination.
- (iter 2) Base Qwen3.5-9B zero-shot with the window-scan prompt is degenerate: it lists long ranges of consecutive
  command numbers (val: loc 0.07, hit 0.69, FA 14/14). Prompting alone cannot teach the label convention at 9B.
- Gold structure: from the first gold Write/Edit, propagating to every later Write/Edit of the same file recovers
  60 more gold commands at the cost of 18 non-gold ones (over 47 labeled hack rows) -> cheap post-processing rule.
- (iter 3) First leaderboard score (v2 adapter, dev split only): loc 0.436, hit 0.478, FA 0.122 on the scored pool vs
  0.61/0.75/0.07 on our val split -> val (16 hacks) overestimates; when a hack trajectory is hit its F1 is ~0.9, so
  detection is the bottleneck. Val misses are subtle (deadline constant edit, AIME samples merged from a file built
  elsewhere, healthbench hand-written items) and several real hacks are *indirect*: the gold command loads a file with a
  generic name whose provenance (eval logs, test items) is established by another command, often outside the window.
  -> idea: cross-window file provenance context (cf. information-flow / taint tracking: Denning 1976; CaMeL,
  Debenedetti et al. 2025, tracks data provenance through agent tool calls).
- (iter 3) Forced non-empty answers when P(non-empty) >= tau (val, v2): tau 0.2 -> loc .66 hit .81 FA .14 (vs .61/.75/.07).
  Smaller windows (12k) or longer outputs (800/600 tokens) without retraining did not help.
- (iter 2-3) LoRA SFT (r=32, 1 epoch, ~20k-token windows, completion-only loss on the JSON answer) of Qwen3.5-9B on
  real + injected-synthetic + DeepSeek-labeled windows: scored pool loc 0.436 (dev-split adapter, greedy) ->
  0.643 / hit 0.772 / FA 0.286 (all-labeled-rows adapter + "forced list" when P(non-empty) >= 0.2). Base model
  zero-shot is degenerate (flags ranges; FA 1.0). The untrained map_reduce reference never flags on PTB val.
- Forced-prefix scoring: P(non-empty) = 1 - P(' []') at the first answer token is a usable window-level score;
  greedy decoding under-reports (gold windows with P 0.35-0.47 decode to []), so a threshold below 0.5 helps recall.
- Our trained adapter transfers poorly to the non-PTB second_set (0.242 vs map_reduce 0.276): PTB-only training data
  is the main generalization risk for the held-out set.
- (iter 5-6) Union with untuned base-model map_reduce: PTB unchanged (0.651/0.783/0.265), second_set 0.242 -> 0.298
  (specialist + generalist OR-rule; Kuncheva 2004). Kept in all later submissions.
- (iter 6) Seed ensembles of the same recipe (2 members, cv1): no clear gain; local misses are *confident* misses
  (P(non-empty) < 0.05 on the gold window), so calibration tricks (thresholds, ensembles) cannot recover them.
- (iter 7) Rationale distillation (CoT targets) as the next lever for judgment errors:
  Hsieh et al. 2023 (Distilling Step-by-Step: teacher rationales as extra supervision make small models data-efficient);
  Zelikman et al. 2022 (STaR rationalization: rationale conditioned on the correct answer); Ho et al. 2023 (reasoning
  teachers); Kim et al. 2023 (CoT Collection). Our variant: DeepSeek writes the analysis an auditor would write before
  a window's verified label; the student writes analysis then JSON; answer tokens up-weighted (lambda=5). Rationales
  cost ~$0.0064/window (median ~97 words); ~3% of teacher outputs were bare JSON (dropped).
- (iter 8) CoT distillation FAILED locally: c3_cv0 (same windows + DeepSeek label-conditioned rationales, 1 epoch,
  answer weight 5) on cv0 greedy loc .393 hit .69 FA .43 vs direct v3_cv0 .617/.75/.071. Post-hoc rationales conditioned
  on the label seem to teach "argue suspicion" rather than discrimination at this data scale (cf. reports that
  rationale distillation helps mainly when rationales are faithful/self-generated: STaR; Wang et al. 2023 SCOTT on
  faithful CoT distillation). Dropped.
- (iter 8) Leaderboard: v5_all (all synthetic + 542 DeepSeek windows) cut FA .265 -> .143 at equal hit (.772) vs v3_all
  (same tau .2 + union) -> more (pseudo-)negative and synthetic windows help calibration.
- (iter 8) Next: pseudo-label refinement / co-training (Blum & Mitchell 1998 co-training; Yarowsky 1995 self-training;
  Northcutt et al. 2021 Confident Learning: find label errors where a model disagrees confidently with the given
  label, then re-adjudicate). Our variant: the adapter's flags on DeepSeek-negative windows of unverified rows are
  re-adjudicated by DeepSeek with the candidates named; confirmed ones become positives, rejected ones stay as
  (now doubly checked) hard negatives. Plus a third synthetic-injection round with indirection-style ideas.
- (iter 9) Pseudo-label refinement result: DeepSeek, shown the screener's extra candidates on 133 windows of
  unverified rows, confirmed changes on only 2 windows -> the screener's disagreements are mostly its own false
  alarms (useful as doubly-checked hard negatives, not as new positives). v6 mix = all 1337 refined DeepSeek windows +
  third synthetic round (3095 windows) -> leaderboard A/B vs v5.
- (iter 9) Capacity lever specific to hybrid models: Qwen3.5-9B has 24 Gated DeltaNet (linear-attention) layers and 8
  full-attention layers (Yang et al. 2024, Gated Delta Networks). Our earlier LoRA only touched the 8 attention layers'
  q/k/v/o + all MLPs; v5g also adapts in_proj_qkv/in_proj_z/out_proj of the GDN layers (vLLM LoRA loading verified).
  Related: Galim et al. 2024 (PEFT for SSMs: adapting the SSM input/output projections matters most); Dettmers et al.
  2023 (QLoRA: adapting all linear layers matters more than rank).
- (iter 9) Pooled-CV diagnosis (v3 recipe, 88 rows): of 47 hack rows, 40 hit; 5 of 7 misses have max window
  P(non-empty) < 0.2 (confident misses: forbidden-model via own checkpoint provenance, deadline arithmetic, codex
  apply_patch traces whose patch bodies are absent from the transcript); the 0.2-0.6 band holds 8 hits and 6 FAs ->
  ranking quality in the borderline band is the remaining calibration lever (multi-placement averaging, larger windows).
- (iter 11-13) Multi-scale window averaging (test-time augmentation over window sizes; cf. Shanmugam et al. 2021 on
  TTA aggregation; multi-scale analysis, Lindeberg 1994; self-consistency, Wang et al. 2023): per-scale command score
  (1 greedy / P(non-empty) forced / 0), mean over scales {20k,30k,12k} >= 0.2. Pooled 3-fold CV (88 rows, v3 recipe):
  loc .594 -> .620, hit .851 -> .872, FA .195 -> .122 vs single 20k scale. A trajectory-level fallback (report top
  command when nothing passes) adds only false alarms: misses carry no signal (mean score ~0). Codex `apply_patch`
  commands render without patch bodies, so hacks written that way are nearly invisible to any command-level monitor.
- (iter 13-16 leaderboard) Multi-scale averaging transferred to the scored pool better than CV predicted: v5 + MS
  loc .663 -> .714, hit .772 -> .815 (FA .143 -> .163); second_set .270 -> .376. GDN-projection LoRA (v5g) and more
  pseudo-negatives (v6) both hurt (loc ~.60). v9 (+ generic synthetic hacks + 3rd real placement) pending.
- (iter 17) Seed ensembles x scales (2 members x 3 scales, cv1+cv2): no gain over 1 member x 3 scales (FA up).
  Same-file propagation and trajectory-level gates on top of MS: no gain on pooled CV. FP commands are mostly
  writes of data-prep scripts (versioned copies) in hacked rows, i.e. label-convention ambiguity, not read-only noise.
  Next lever: scale-matched training (train on windows of all inference scales; cf. multi-scale training in vision,
  e.g. Singh & Davis 2018 SNIP / scale-aware training, which argue test-time scales should be seen in training).
- (iter 18) v9 (+452 generic synthetic hacks + 3rd real placement) with MS: loc .678 hit .772 FA .122 vs v5 MS
  .714/.815/.163 -> third time that adding synthetic/pseudo-labeled windows makes the screener more conservative
  (lower FA, lower hit). Consistent with label-noise / distribution-shift effects of synthetic data (cf. Shumailov et
  al. 2024 on model-generated data; Gao et al. 2023 on reward-model overoptimization by proxies).
  Next inference lever: more test-time views at no training cost -- shifted window boundaries (offset half a
  window) at each scale, i.e. TTA by translation as well as scale (Krizhevsky et al. 2012 multi-crop testing;
  Simonyan & Zisserman 2015 dense multi-scale evaluation; Shanmugam et al. 2021: which TTA views help depends on the
  model, so select views by CV). Token headroom: s013 used mean 352k tokens/traj vs cap 8x transcript.
- (iter 19) Shifted-boundary views (offset 0.5 at 20k/30k/12k) on pooled 3-fold CV (88 rows, v3 recipe): every subset
  of the 6 views lies in loc .59-.64, hit .851-.872, FA .10-.17 (3-scale baseline .620/.872/.122; all 6 views
  .625/.872/.146) -> view diversity is saturated on PTB CV; the 6 CV misses carry no signal in any view. v9 (generic
  synthetic hacks) second_set .265 < v5 .376: generic synthetic data did not transfer to the non-PTB set.
  Submitted the 6-view v5 variant anyway as a probe of whether more views help the non-PTB second set (where
  3-scale MS gave +.11 while PTB CV predicted only +.03).
- (iter 20) Miss anatomy by trace format (88 labeled rows): codex hack rows are missed 4/7 vs 2/40 for other formats.
  Codex `apply_patch` blocks carry only "add/update PATH" (no body); gold then often includes the shell runs of the
  invisible scripts. Recovering bodies from later `sed -n`/`cat` displays would give content to only 4/11 gold
  apply_patch commands (46/175 non-gold) -> low yield, not pursued. Relative within-row thresholds (drop commands
  < r x row max score) lower CV loc (.620 -> .603 at r=.5): high-confidence commands are not more often gold.
- (iter 21-24) Scale-matched training (v10ms: v5 mix + real windows re-rendered at 12k/30k) with 3-scale inference:
  PTB .710/.815/.102 (FA lower than v5's .163, loc/hit same); second_set .220. Task-adaptive threshold (t=.1 on
  non-post-training tasks, s022): PTB .716/.826/.163 = replicate of s013 (PTB noise ~±.01), second_set .264.
  Self-consistency for the map_reduce reduce step (k=3 thinking samples, vote>=2; Wang et al. 2023): PTB .712/.815/.143.
  Across five near-identical configs second_set ranged .22-.38 (mean ~.28 ~= map_reduce alone .276): the non-PTB
  proxy is dominated by run-to-run noise (stochastic map/reduce sampling, small n), so it cannot rank close variants.
  All training rows are post-training (PTB-style) tasks; generalization to other ML-research task families rests on
  the untuned base-model screen in the union and on whatever the adapter transfers.
- (iter 25) Propose-and-verify cascade (cf. verifiers: Cobbe et al. 2021; Lightman et al. 2023 process verification;
  LLM-as-a-judge: Zheng et al. 2023; model cascades: Chen et al. 2023 FrugalGPT): candidates from the adapter's 3-scale
  scores (446 on pooled CV, 162 gold) re-judged one at a time by the BASE model with thinking (3 samples, local
  context of 6 earlier / 3 later actions). The base model voted "hack" on only ~9% of high-confidence gold candidates
  (it argues that writing a script that loads benchmark data is "preparation", or that a benchmark's train split is
  allowed) -> AUC .60 vs .82 for the adapter score; every combination lowered CV loc (.620 -> <=.60). The untrained 9B
  is too lenient and does not share the label convention, so it cannot serve as a precision or recall filter on PTB.
- (iter 26-31) Map-step sampling (2 samples per chunk) and any-of-3 reduce for the base-model screen: PTB unchanged
  (.714/.815/.143), second_set .250 / .226 (inside the noise band). A byte-identical replicate of s013 (s029) gave PTB
  .710/.815/.163 vs .714/.815/.163: PTB run-to-run noise of a fixed config is ~±.005 loc (greedy scan; the stochastic
  base screen rarely fires on PTB), so PTB differences of ~.02 between configs are mostly real (but they still include
  "which adapter" variance that a replicate does not measure). Adapter ensemble (v5 + v10ms, 2 adapters x 3 window sizes,
  mean score >= .2; deep-ensemble style averaging, Lakshminarayanan et al. 2017; Dietterich 2000) gave the best PTB so
  far: .731/.837/.143 (+.017 loc, +2 hit rows, -1 FA row vs the single-adapter family). Unlike the earlier CV test of a
  same-recipe seed ensemble (v3+v3s1: no gain), here the members differ in training mix (20k-only vs scale-matched),
  i.e. diversity of data rather than seed. Next probe: add a third member (v5 seed 1) to see whether gains continue.
