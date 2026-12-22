# Evaluation protocol

## Start a trial

1. Select a scenario by simulator and index. Use the same initialization mode for every trial in a run.
2. Run the full recorded action sequence with `replay` or load the paired state with `snapshot`. Keep state checks enabled.
3. Clear the policy history. Pass the original instruction and the first observation directly to the policy. Do not reset the simulator or insert idle steps.
4. Give the policy a fresh action budget. Stop when the simulator reports success or the budget runs out. Initialization steps do not count toward this budget.

## Read trial results

Use the per-trial records in `results.jsonl`. A recovery requires at least one policy action and completion of the original task within the budget.

| Simulator | Successful trial |
| --- | --- |
| [LIBERO](../docs/LIBERO.md) | `infer_steps > 0` and `status == "success"` |
| [RoboTwin](../docs/ROBOTWIN.md) | `infer_steps > 0`, `status == "infer_ok"` and `eval_success_at_end == true` |

A task that finishes during initialization (`replay_already_done`) earns no recovery credit. On RoboTwin, the final success flag alone can include these cases. Use `summary.json` to inspect the run and the trial records to score it.

## Calculate the score

1. For each scenario, divide successful recoveries by scheduled trials. Investigate missing or invalid trials. Count unresolved trials as failures and report their number.
2. Average the scenario rates with equal weight and multiply by 100. Calculate a separate score for each simulator and mode.

For example, if one scenario succeeds in 2 of 3 trials and another succeeds in 1 of 1, the score is `100 × (2/3 + 1/1) / 2 = 83.33%`.

Report the checkpoint, simulator, mode, scenario count, repeats, action budget and any changes to the policy configuration.
