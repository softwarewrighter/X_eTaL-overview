# Model Lab: assembling, tuning and testing small models in the browser

A design for an interactive browser app. It assembles a language model
from parts, starts it from random weights or a small pretrained model,
fine-tunes, repairs or edits it, and tests it (inference, reasoning,
tool use). Batches of variants run one after another and are compared.
Everything is X_eTaL running as WebAssembly. Rust only hosts the page.

Status: the draft of 2026-12-22, kept for the record. The user placed
the lab in X_eTaL-ML (decision D-MODEL-LAB-HOME): its Saga 12, whose
plan, X_eTaL-ML docs/model-lab-plan.md, supersedes this draft (no new
pins, the arena as its start, mHC from ML's own HC). Claims about papers marked
"(to read at source)" are from memory and must be checked against the
paper before anything is built on them (X_eTaL-manifolds' rule G12).

## 1. What already exists to build on

| Part | Where | What it gives |
| ---- | ----- | ------------- |
| layers | X_eTaL-ML `libs/`: NN, Attention, Norm, Embed, Activations (relu to swiglu, with derivatives), Init (uniform, He, Xavier, LeCun) | dense layers, attention, norms, activations, initializers |
| mixtures | X_eTaL-ML MoE (scores, top-k, combine, balance, gradients); demos moe-router, moe-finetune | routers, experts, load balance, MoE fine-tuning methods |
| residual streams | X_eTaL-ML HC (Sinkhorn, layer, gains, dynamic tables); X_eTaL-fine-tuning's mHC track (docs/mhc-plan.md, demos mhc-compared, residual-streams, sinkhorn); X_eTaL-manifolds Mixing | hyper-connections and mHC |
| optimizers | X_eTaL-ML Optim: SGD, momentum, Nesterov, Adam, AdamW, Muon, warmup, cosine | the optimizer menu |
| adapters | X_eTaL-ML LoRA; demos lora-explorer, moe-finetune (LoRA, LoRA-FA, VeRA, expert LoRA, a new expert, DPO); X_eTaL-fine-tuning's LoRA lessons | fine-tuning methods |
| precision | X_eTaL-ML Quant; demo ternary-net; X_eTaL-tensors Quantize | ternary and integer weights |
| a network from a spec | X_eTaL-ML Net macro (`"2 16 relu 16 relu 3 softmax"` becomes code, shown by `xetal expand`), Flow pipelines | spec to code, nothing hidden |
| sampling | X_eTaL-ML Sample; demo micro-gpt (4,192 weights, names) | decoding |
| live training | demo train-live (Adam in X_eTaL, 25 steps a time, redrawn) | the run loop on a page |
| memory | X_eTaL-RSI Memory, Journal, Knowledge (self-improving memory as data) | external memory records |
| data | X_eTaL `.xtln` (`[]X_GET`, `[]X_PUT`, `[]X_READ`, `[]X_SHOW`) | weights, specs and results as files |
| the trace | X_eTaL `xetal_play::trace` | each operation's value, for a "look inside" view |
| reasoning | sw-ml-study/reasoning-from-scratch | reasoning lessons (its X_eTaL port to be read) |

Not there yet: state-space blocks, Engram, rotary positions, grouped
attention, task-vector merging, direct weight edits, a tokenizer
beyond characters, and a general block interface. Section 8 lists them
as asks.

## 2. What runs in a browser: the size ladder

X_eTaL's matrix product costs about 100 to 150 ns per multiply-add
today (X_eTaL-ML's M3 measured about 145 ms for a million at v0.1.0;
X_eTaL-games' ask #8, about 100 ns, is still planned). A training step
costs about 6 x parameters x tokens multiply-adds, a generated token
about 2 x parameters; the table uses 150 ns.

| Rung | Parameters | One token generated | One training step, 64 tokens | In the browser |
| ---- | ---------- | ------------------- | ---------------------------- | -------------- |
| micro | 4 k (micro-gpt) | 1 ms | 0.2 s | train, tune and test live |
| mini | 50 k | 15 ms | 3 s | tune and test live; train in a batch |
| small | 1 M | 0.3 s | 1 minute | test live; tune a few adapter steps |
| SmolLM2-135M | 135 M | about 40 s | out of reach | not until fast kernels |

The design therefore starts at micro and mini. Pretrained bases come
from offline trainers (std-only Rust, fixed seeds, as X_eTaL-ML's rule
7 has it): micro-gpt's names model, and a mini model on a small text
set (character or byte level). SmolLM2-135M (Apache-2.0) waits for
X_eTaL's speed saga (vector kernels, Saga 22) or a WebGPU kernel
extension. At about 1 ns per multiply-add, a token would take 0.3 s,
which is enough for a test-only rung. Its weights are fetched by the
user's browser and never committed. Its tokenizer and shapes are
fixed, so with it only adapters and added modules can vary.

The numbers above are estimates from those two measurements. The
app's first step is a bench that measures each rung on the pinned
X_eTaL, and the table is replaced by what it measures.

## 3. The degrees of freedom

A *recipe* is one point in this space: a spec, stored as `.xtln`. The
axes, grouped by stage:

### 3.1 Task and data

| Axis | Choices |
| ---- | ------- |
| task | copy, reverse, sort, modular arithmetic (synthetic, exact answers); names (micro-gpt); small text; tool-call traces; reasoning traces (worked arithmetic, step by step) |
| tokenizer | characters; bytes; a small BPE (from a pretrained base: fixed) |
| split | train, held-out, and an "old task" set for measuring forgetting |
| size | examples, sequence length |

### 3.2 Starting point

| Axis | Choices |
| ---- | ------- |
| base | random (init scheme: uniform, He, Xavier, LeCun; seed); pretrained (micro names, mini text, later SmolLM2) |
| damage (for repair) | none; noise on chosen weights; zeroed heads or experts; quantized to ternary; a bad edit |

### 3.3 Architecture

| Axis | Choices |
| ---- | ------- |
| width, depth, heads | small integers |
| positions | learned; sinusoidal; rotary (ask) |
| sequence mixer per block | attention (heads; full or grouped, ask); state-space (a diagonal linear recurrence, selective as in Mamba; ask); linear attention; convolution |
| hybrid pattern | all one kind; alternating; one attention every k state-space blocks |
| channel mixer per block | dense MLP with an activation (relu, gelu, silu, swiglu, geglu, ...); MoE (experts E, top-k, shared expert, balance weight); ternary or integer weights |
| norm | LayerNorm or RMSNorm; before or after |
| residual | plain; hyper-connections (n streams); mHC (n streams, the Sinkhorn projection, iterations; static or dynamic tables) |
| conditional memory | none; Engram (hashed n-gram tables looked up and gated into the residual at chosen layers, to read at source: DeepSeek, 2026); an external key-value memory (RSI Memory) read by a retrieval block |
| head | tied to the embedding or not |

"Space-based models" is read here as state-space models (S4 or Mamba
style). If something else was meant, it is one more choice on the
sequence-mixer axis.

### 3.4 Adaptation: fine-tuning, repair, weight-space programming

| Axis | Choices |
| ---- | ------- |
| what trains | everything; chosen layers; LoRA (rank, alpha, targets: attention, MLP, experts); LoRA-FA; VeRA; expert LoRA; a new expert; the router; Engram tables only; memory only |
| objective | next-token cross-entropy; distillation from a teacher (the undamaged model, for repair); DPO on pairs; regularizers (L2 toward the base, balance loss) |
| optimizer | SGD, momentum, Nesterov, Adam, AdamW, Muon; learning rate, warmup, cosine; batch; steps; gradient clip |
| without back-propagation | zeroth-order or evolution strategies (X_eTaL-fine-tuning's research3); RSI's Evolve library |
| weight-space programs | task arithmetic (add or subtract a task vector); merging (average, sign-agreeing merges); a rank-one edit that writes one association (to read at source: ROME); repair by copying from a reference, by distillation, or by projecting back onto a constraint (mHC's Birkhoff polytope) |
| budget | equal steps, equal trained parameters, or equal time, so that comparisons are fair (X_eTaL-fine-tuning's rule) |

### 3.5 Saving

| Axis | Choices |
| ---- | ------- |
| what is saved | the whole model; an adapter alone; a task vector; Engram tables; the memory records |
| where | the browser's storage (IndexedDB), a downloaded `.xtln`, or a folder for the CLI |
| external memory written | during inference (facts the model was told), during training (the hard examples), or never |

### 3.6 Inference and testing

| Axis | Choices |
| ---- | ------- |
| decoding | greedy; temperature; top-k; top-p; seed |
| adapters | off; on; merged; switched per prompt |
| memory | off; read; read and write |
| reasoning | answer directly; a scratchpad first (worked steps); several samples with a majority vote |
| tools | none; a calculator; X_eTaL itself (evaluate an expression); memory lookup; a sandboxed file |
| harness | the page's own; a Rust agent; an Emacs agent; opencode (section 6) |
| metrics | held-out loss, task accuracy, retention on the old task, calibration, tool-call validity, steps of reasoning right, parameters, multiply-adds, time; inside: router use and entropy, mHC gains by depth (HC's gain proxy), Engram hit rate, attention patterns |

## 4. Combinations, constraints and optional parts

Even a modest menu gives tens of thousands of recipes. Here is an
example menu:

- architecture: 4 sequence mixers x 8 channel mixers x 4 residuals x
  3 memories x 2 norms = 768;
- adaptation: about 10 methods;
- optimizer: 3 kinds at 3 rates, so 9.

That makes about 69,000 runs before seeds. A recipe is checked before
it runs, and a sweep is designed rather than enumerated.

### 4.1 Required, optional and conditional parts

- Required: task and tokenizer, base, at least one block, a head,
  decoding.
- Optional: positions (state-space blocks need none), norm, MoE,
  hyper-connections, Engram, external memory, adapters, tools,
  reasoning, saving.
- Conditional:
  - expert LoRA, a new expert, router training and balance loss need
    an MoE block;
  - mHC and its gains need n >= 2 streams;
  - Engram needs a tokenizer whose n-grams it hashes;
  - LoRA targets must exist in the chosen blocks;
  - distillation-repair needs a teacher (the base before the damage);
  - task arithmetic needs two models of one shape;
  - a pretrained base fixes the tokenizer, width, depth and blocks,
    and leaves only adapters, added modules (Engram, memory) and
    inference settings free;
  - tool use needs the tool tokens in the tokenizer and tool traces
    in the data.

### 4.2 The check

A recipe is validated by an X_eTaL function, not by the page. It
answers "runnable" or a list of reasons ("expert LoRA needs an MoE
block; this recipe has none"), so the same rules hold in the CLI. The
assembler UI grays out a choice the current recipe forbids and shows
the reason, rather than hiding it.

### 4.3 Sweeps

A sweep is a base recipe plus the axes to vary, stored as `.xtln`:

- **one factor at a time** from a baseline (the default: every row
  differs from the baseline in one place, so its delta is
  attributable);
- **a small grid** over two or three axes;
- **seeded random or Latin-hypercube samples** over many axes;
- **successive halving**: run all for a few steps, keep the better
  half, run on, so cheap runs prune expensive ones.

Expansion drops recipes the check rejects (listed, with reasons),
removes duplicates (a recipe's hash), and orders runs cheap first.
Every run has fixed seeds. A sweep over seeds (three by default, as in
moe-finetune) reports a spread, not one number.

## 5. Visualizing the assembly and the runs

### 5.1 Assemble

- **The model as a diagram**, drawn from the recipe: the embedding at
  the bottom, then the blocks up the page. Each block shows its
  sequence mixer and channel mixer side by side, and the residual
  streams run as lanes beside them. With mHC, each block shows its
  n-by-n mixing table as a small heatmap. Engram and the external
  memory sit to one side, with arrows into the layers that read them.
  Adapters show as thin overlays on the layers they adapt, and frozen
  parts are drawn gray.
- **Slots and a palette**: click a slot to see the choices that fit
  it. Each choice shows its parameter count and the cost it adds.
  Forbidden choices show the reason (4.2).
- **The recipe beside it**: the `.xtln` spec and the X_eTaL program it
  becomes, as the Net macro shows its expansion. A page shows all the
  code it runs.
- **A size and cost bar**: parameters, multiply-adds per token, and
  the estimated time per step on this machine (from the bench).

### 5.2 Run

- the loss and the metrics, live, drawn every k steps by X_eTaL
  (Plot's chart, as train-live does);
- inside the model:
  - gradient and update norms by layer;
  - router use by expert over time;
  - mHC tables and gains by depth;
  - Engram hits;
  - LoRA's update size by layer;
  - attention patterns for one example;
- a "look inside" on any number, through X_eTaL's trace: the
  operations that made it.

### 5.3 Compare

- **The results table**: one row per run, with the axes that differ
  from the baseline in color, the metrics, and a link to the run's
  curves. The table can be sorted and filtered.
- **Small multiples**: the loss curves of all runs on one scale.
- **Parallel coordinates**: one line per run across the axes to the
  metric, to show which choice moves it.
- **Pareto views**: quality against parameters or time, and new-task
  accuracy against retention (the forgetting plot moe-finetune asks
  about).
- **Two-run diff**: what differs between two recipes, and the metric
  deltas with their seed spread.
- **Side by side inference**: one prompt, answers from the chosen
  runs, the probability of each token, and which expert, memory or
  tool each answer used.

## 6. Reasoning, tool use and the harness

A model under test is driven by a *harness*. A harness formats the
conversation, recognizes a tool call in the model's output, runs the
tool, feeds the result back, and stops. One protocol, several hosts:

| Host | What it is | Notes |
| ---- | ---------- | ----- |
| the page | a harness written in X_eTaL beside the model, shown on the page | tools: a calculator, X_eTaL evaluation (`xetal_play`), memory lookup; every turn shown, tokens and tool results colored |
| a Rust agent | a native binary that loads the same `.xtln` model and runs it through X_eTaL's crates, with the same tools plus files in a sandbox | the batch runner for large sweeps too (section 7) |
| Emacs | an Emacs package driving the Rust agent or `xetal` over a pipe; transcripts in an org buffer | fits the literate workflow |
| opencode | the Rust agent serves an OpenAI-compatible endpoint on localhost for a lab model, and opencode is pointed at it as a custom provider | an honest test of a tiny model inside a real harness; expect poor answers, the point is the mechanics |

Reasoning and tool use are trained on synthetic traces whose answers
are exact (arithmetic worked step by step; questions whose answer
needs the calculator). Each step and each tool call can then be scored,
not only the final answer. A tiny model will not reason in general.
The lab shows how a scratchpad, a vote, a tool or a memory changes
measured accuracy at a size where every weight can be inspected.

The protocol (messages, tool schema, call and result markers) is data,
written down once in a document the hosts share. The Rust agent and
the Emacs package are their own repositories or components, decided
with the user: they are larger than the lab.

## 7. Running batches

- **The queue**: a sweep expands to runs kept in the browser's storage
  with their state (waiting, running, done, failed, skipped with a
  reason). One worker runs them in sequence, because X_eTaL runs one
  program at a time and the page stays responsive. The queue can be
  paused, resumed, or canceled, and survives a reload.
- **The budget per run**: steps, or time, or both; a run that exceeds
  it stops and is marked.
- **A result** is one `.xtln` record: the recipe and its hash, the pins
  (X_eTaL and libraries), seeds, the metrics, the curves sampled, the
  time, and where its weights are. Nothing is computed by the page
  outside X_eTaL.
- **Same numbers in the CLI**: `xetal run lab.xtl` with a recipe gives
  the same result natively (a test checks a few). Large sweeps can
  run on a desktop or a build machine, and the browser opens their
  results folder to compare. The browser is where the lab is looked
  at, not the only place it runs.
- **Export**: a sweep's results as one `.xtln` or CSV, and a run's
  model, adapter or memory as `.xtln`.

## 8. Asks this needs (by the extension ladder, P-SMALL)

None needs a new data type or a language change. A model is tuples of
arrays, and a recipe is `.xtln` data.

| Need | Where (ladder) |
| ---- | -------------- |
| a block interface (init, forward with a cache, backward, step) and an assembler from a recipe, as a library, or a macro where the code is written from the spec as Net does | X_eTaL-ML (ML-specific) |
| state-space block, rotary positions, grouped attention, Engram, task vectors and merging, rank-one edits | X_eTaL-ML (each a library or an addition to one) |
| byte and small-BPE tokenizers | X_eTaL-ML or X_eTaL-libraries (text, general) |
| matrix products near 1 ns per multiply-add in WebAssembly | X_eTaL speed (Saga 22, games #8), or a WebGPU kernel extension (X_eTaL-extensions, X_eTaL-graphics) |
| host values passed into a run and read back without text, and a session kept between runs | X_eTaL Saga 23, decision D-HOST-BINDINGS (the run loop needs it to keep weights between steps without re-parsing) |
| the harness protocol and hosts | the lab, then a Rust agent and an Emacs package (decided with the user) |

## 9. Non-functional requirements

- **Honesty**: every figure is marked measured or estimated; each run
  records its pins and seeds; a null result is shown as one (X_eTaL-
  manifolds' principle).
- **Reproducibility**: the same recipe and seeds give the same numbers
  in the browser and the CLI; recipes and results are text (`.xtln`).
- **Responsiveness**: runs in a worker; the page never blocks; a run is
  cancellable within one step.
- **Discoverability**: every choice has a plain explanation (the
  glossary marks of X_eTaL-fine-tuning's shell); forbidden choices say
  why.
- **Maintainability**: blocks live in libraries with their own tests
  (gradients checked against central differences); the app composes,
  as X_eTaL-fine-tuning's rule 3 asks; Rust only lays out and draws.
- **Privacy**: everything local; a pretrained base is fetched by the
  user's browser from its publisher and never stored in git.

## 10. Steps

1. **bench-ladder**: measure the rungs (section 2) on the pinned
   X_eTaL; the app's size limits come from it.
2. **block-interface**: the interface and the assembler over the
   existing blocks (dense, attention, MoE, HC and mHC, norms), with
   recipes as `.xtln` and the check (4.2); micro rung only. An ask to
   X_eTaL-ML first.
3. **assemble-page**: the diagram, slots, the recipe and its code, the
   size bar; train and test one recipe live.
4. **queue-and-compare**: sweeps, the queue, results, the table, curves,
   Pareto and diff views.
5. **adapt**: adapters, repair (damage then distill), weight-space
   programs (task arithmetic, merging).
6. **new-blocks**: state-space, Engram, rotary, grouped attention, as
   they land in X_eTaL-ML.
7. **memory-and-saving**: external memory read and write, saving and
   loading in the browser.
8. **harness**: the page's harness, reasoning and tool traces, then the
   Rust agent (and the CLI batch runs), Emacs, opencode.
9. **mini-and-small**: the mini base, then the small rung once speed
   allows; SmolLM2 inference after Saga 22 or a kernel extension.
