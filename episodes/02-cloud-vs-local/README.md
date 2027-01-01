# 02 · Would you approve $15 for parking?

**Agent Lab · Architecture Under Test** &nbsp; / &nbsp; 1 January 2027

> The breakfast cap is $15. The dinner cap is $70. Receipts must be filed within 30 days.

An employee asks for the parking limit. The offline 0.5B model selects **$15**. A text search finds the number immediately. What it cannot find is a parking rule. [Inspect TP-005](prompts.json).

[Download the interactive replay](https://github.com/lucalamalfa91/agent-lab/raw/refs/heads/main/episodes/02-cloud-vs-local/lab.html) and open the HTML locally. It includes every recorded case, the two evidence checks, a retest and an editable cost scenario. No server, account, model or outbound requests are required. The video is a scripted walkthrough of this recorded data with compressed timing.

## Run the counterexample

Python 3.10+ and the files in this directory are enough.

```sh
python3 check_claim.py 5
python3 check_claim.py 5 --policy 'The parking cap is $15.'
python3 check_claim.py 2
```

The second command changes only the policy passed to the validator. It keeps the recorded model answer. The same $15 moves from an unrelated number to a supported claim. Case 2 shows why comparing answer letters after shuffling can be misleading.

## The decision

[Forrester’s 2027 infrastructure forecast](https://www.forrester.com/blogs/predictions-2027-prepare-for-new-infrastructure-demands/) anticipates greater investment in private inference. What can a team move offline without turning plausible text into an incorrect approval?

On this narrow task I would use a versioned rule for the amount, a model for tentative extraction where helpful, and a review path for unsupported wording or conflicting evidence. I would keep the approval decision in application code. A correct multiple-choice answer does not grant authority to pay.

This is a research evaluation on synthetic data. It compares three complete configurations. Model family, size, inference budget, runtime and hardware differ. Moving the same model between hosts is a different experiment.

## What the models actually returned

| Original 100 cases | Qwen2.5 0.5B local | Qwen2.5 3B local | Nemotron 3.5 Lightning cloud |
| --- | ---: | ---: | ---: |
| Correct, including correct E | 44 | 21 | 99 |
| Wrong amount | 53 | 0 | 0 |
| Missed answer | 3 | 79 | 1 |
| Unsupported amount out of 20 silent policies | 8 | 0 | 0 |
| Observed median (ms) | 316.832 | 1400.909 | 23325.0 |
| Observed p95 (ms) | 378.11 | 1672.846 | 55127 |
| Peak RSS (MiB) | 752.37 | 3486.1 | n/a |

Each column totals 100 across correct, wrong amounts and missed answers. “Missed” includes E on an answerable case and invalid output. A correct E counts as correct. “Unsupported” is the subset of wrong amounts on the 20 cards with no matching policy. It is a task-specific count.

| Correct out of 20 | 0.5B | 3B | Cloud |
| --- | ---: | ---: | ---: |
| Lookup | 11 | 0 | 20 |
| Revision | 9 | 0 | 20 |
| Exception | 8 | 1 | 20 |
| Calculation | 4 | 0 | 19 |
| Missing | 12 | 20 | 20 |

The 3B model chose “Not stated” 99 times, including 79 of the 80 answerable questions. Always choosing E would score 20/100. A low unsupported-amount count can hide almost zero useful coverage. The 0.5B run is featured because it illustrates the failure on TP-005. Both local runs are included. The cloud response reached the output limit on TP-039. Empty or unparseable outputs are counted as misses.

The CPU timer starts at prompt formatting after the context reset and stops after decoding. The cloud timer measures the client round trip through the integration, including queueing and transport. Rejected attempts and backoff are excluded. Requests were submitted in groups of up to five, each with a separate context. Do not read the timing gap as a hardware benchmark. Local memory is peak RSS for the process, including model loading. Cloud memory was unavailable.

## Two evidence checks and a simpler alternative

The [guard](guard.py) sees the policy, question and proposed dollar value. It never sees gold labels. On **80 non-arithmetic questions** the local 0.5B model proposed 66 amounts and selected E 14 times.

| Check on those 66 amounts | Accepted | Wrong among accepted | Sent back for review |
| --- | ---: | ---: | ---: |
| The amount occurs in the policy | 66 | 38 | 0 |
| A unique matching rule covers the expense, role and date | 28 | 0 | 38 |

In all eight cases where the policy was silent and the model still proposed a number, that amount was written elsewhere in the policy. The stricter guard blocks errors. It does not repair the text or increase the model’s accuracy.

The second check is a parser written after observing these synthetic templates. On its own it returns **60 correct explicit caps** and **20 unresolved cases** on the same 80 inputs. With a guaranteed schema I would use the rules alone. In free prose, “unresolved” may simply mean unsupported syntax. For example, “Parking is limited to $15.” is a deliberate false negative in the tests. The reported zero accepted errors is an in-sample result. No independent field performance is claimed. The remaining 20 arithmetic cases require a separate check of cap minus previous spend.

## Repeatability and option order

The original 100 outputs reproduced byte-for-byte at the answer level on a second run of each offline configuration. Then I moved each amount forward one slot, keeping E fixed. I compared the selected amount or “Not stated” across runs, so a letter change alone does not count.

- **0.5B** went from 44 to 43 correct, yet changed 61 answers. Only 24 were correct both times. On TP-002, B first meant $60 for an airport transfer. After rotation it meant the correct $55 ferry cap.
- **3B** changed one answer. It missed the same 78 answerable cases in both orders.
- **Further 0.5B check** across all four cyclic positions gave 44, 43, 38 and 45 correct. Just 9 questions were correct in every position. 90 changed at least once. These are four of the 24 possible A–D permutations. E stays fixed. The UI shows the first rotation. The cloud was tested on the original order only.

[Published work on choice order](https://aclanthology.org/2024.findings-naacl.130/) motivated a separate robustness check. These are related observations on the same 100 cases.

## Costs are a scenario

The trial gateway reported **$0** for the 100 recorded requests. Local power, equipment, engineering time and review labor were not metered. No $100 subscription was purchased or replaced. The free trial is unsuitable for production.

The explorer compares two hypothetical fixed fees. The defaults assume $20/month locally, $100/month in the cloud, $2 per incorrect amount and $1 per missed answer. The rates use raw outputs, before filtering. This is retrospective rework, not a live estimate of which E answers a reviewer can identify.

```text
monthly scenario = fixed fee + monthly volume × (wrong × error cost + missed × rework cost) / 100
```

At 100 questions per month the example totals are USD 129.00 locally and USD 101.00 in the cloud. Under these assumptions the two lines cross at about 74.1 questions per month. This assumes a stable case mix and no usage charges, capacity limits or business losses beyond those entered. Change the inputs before drawing a conclusion. See the [FinOps Foundation’s total cost of AI](https://www.finops.org/wg/total-cost-of-ai-tca/) for costs to include in a real analysis.

## Data, inference and limitations

- [fixtures.py](fixtures.py) creates 100 short, synthetic travel policy excerpts. [prompts.json](prompts.json) contains only IDs and model input. [gold.json](gold.json) is separate. [test_policies.py](test_policies.py) independently recomputes the answers from the text. Each question comes with the right excerpt already supplied. There is no retrieval step.
- Each answer A–D is correct five times per answerable category. E is correct on the 20 missing-policy cases. The calculation key is always the smallest amount, and the receipt-filing sentence is specific to missing cases. Exact role names take precedence over standard limits. These construction shortcuts and repeated wording preclude broad claims about reasoning or real documents.
- Each call has one user message at temperature zero. The local runner wraps it in ChatML, clears sequence state, uses five CPU threads, seed 42, a five-token cap, one warm-up and Q4_K_M weights. A Linux seccomp filter denies socket creation and connect during inference. Downloads happen before the filter. [Qwen 0.5B](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) and [Qwen 3B](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF) have separate licenses. The 3B run is a non-commercial research evaluation under the [Qwen Research License](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/blob/main/LICENSE). Weights are excluded.
- [Cloud trace](cloud-results.json) uses the [Nemotron 3.5 Lightning free endpoint](https://vercel.com/ai-gateway/models/nvidia/nemotron-3.5-lightning-free) via Vercel AI Gateway, with a 2,048-token cap including reasoning. The trial provider logs prompts and outputs. Use only synthetic data. Token counts and end-to-end times are per request. The recorded response is the final user-visible text only. Rate-limited requests were retried. Completed outputs, including empty ones, were kept.
- Scoring trims whitespace and uppercases the output. A single A, B, C, D or E is valid. An invalid answer is a miss even if it contains the right amount. Times are median and nearest-rank p95. This is a point-in-time run. The hosted model may change.

## Verify offline

```sh
python3 analyze.py
python3 stability.py
python3 -m unittest -v
python3 build_lab.py
```

[analyze.py](analyze.py) checks IDs, input hashes, rotated options, raw responses and gold records before writing [results.json](results.json). [stability.py](stability.py) uses the repeat and rotation traces. The original [0.5B](local-results.json) and [3B](local-3b-results.json) responses include the configuration and model hashes.

## Optional live reruns

For local inference use Linux x86-64 with a compatible CPU, Node.js 24, npm, Python 3.10+, curl, sha256sum and libseccomp.so.2. The original machine used AMD EPYC 9V74 vCPUs. Allow room for approximately 2.6 GB of weights plus dependencies. Inspect the pinned revisions and licenses in [run-local.sh](run-local.sh) before downloading. Run in a clean working copy.

```sh
bash run-local.sh
SIZE=3B bash run-local.sh
python3 stability.py --compare local-rerun.json local-results.json
python3 stability.py --compare local-3b-rerun.json local-3b-results.json
python3 rotate.py
OFFLINE_ONLY=1 bash run-local.sh rotated-prompts.json local-spin1-rerun.json
SIZE=3B OFFLINE_ONLY=1 bash run-local.sh rotated-prompts.json local-3b-spin1-rerun.json
python3 rotate.py rotated-prompts.json spin2.json
python3 rotate.py spin2.json spin3.json
OFFLINE_ONLY=1 bash run-local.sh spin2.json local-spin2-rerun.json
OFFLINE_ONLY=1 bash run-local.sh spin3.json local-spin3-rerun.json
```

[run_cloud.py](run_cloud.py) is an optional [HTTP replay client](https://vercel.com/docs/ai-gateway/sdks-and-apis/openai-chat-completions). The published run used the integration. The client is provided for independent reruns and has not been tested with a live key. Check current pricing and trial terms first. Configure `AI_GATEWAY_API_KEY` outside the repository and run `python3 run_cloud.py --send-synthetic`. It checks the original prompt hash and writes a separate checkpoint. Compare with `python3 stability.py --compare cloud-rerun.json cloud-results.json`. Reruns never replace the published evidence by default.

To test the explorer or record a walkthrough, install Playwright for Python, its Chromium runtime and FFmpeg with libx264.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 record_demo.py --check
python3 record_demo.py --output ../AgentLab-EP02.mp4
```

Space Grotesk is embedded in [lab.template](lab.template) under the included SIL Open Font License.
