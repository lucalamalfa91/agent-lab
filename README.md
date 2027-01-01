# Agent Lab · Architecture Under Test

What should an AI agent be allowed to change, and which decisions should stay in code? Each experiment starts with a working system, introduces a failure or constraint, and records what happens next.

## Episodes

| Episode | Engineering question | Evidence |
| --- | --- | --- |
| [01 · Self-Healing Checkout](episodes/01-self-healing-checkout/) | Can a local coding model fix a .NET checkout and preserve its discount rules? | [Patch](episodes/01-self-healing-checkout/artifacts/Pricing.patch) · [Tests](episodes/01-self-healing-checkout/artifacts/Regression.csx) · [Run log](episodes/01-self-healing-checkout/recorded.ndjson) · [Video](https://www.linkedin.com/posts/lucalamalfaprofile_dotnet-aiagents-softwareengineering-ugcPost-7543241749369024512-Af1y/) |
| [02 · Cloud vs local](episodes/02-cloud-vs-local/) | Would you approve a parking claim based on the breakfast allowance? | [Evidence check](episodes/02-cloud-vs-local/guard.py) · [100 cases](episodes/02-cloud-vs-local/results.json) · [Tests](episodes/02-cloud-vs-local/test_benchmark.py) · [Interactive replay](episodes/02-cloud-vs-local/lab.html) |

## Try the second experiment

Download the repository and open [lab.html](episodes/02-cloud-vs-local/lab.html) locally. Inspect the exact policy, move the dollar amounts between options and test when a local model’s answer should go to review. The [experiment notes](episodes/02-cloud-vs-local/README.md) describe the measured runs and the hypothetical cost model.

## Try the first experiment

Clone the repository and run the offline audit with the .NET 8 SDK. No model download or API key is required for this check.

```sh
git clone https://github.com/lucalamalfa91/agent-lab.git
cd agent-lab/episodes/01-self-healing-checkout
dotnet run --project audit/Audit.csproj
```

The audit reproduces the original exception, tests the saved patch and checks 100 price and coupon combinations. To explore the recorded run without installing anything, download the repository and open `AgentLab-Repair-Replay.html` in the episode folder.

[Read the experiment notes](episodes/01-self-healing-checkout/README.md) for the live setup, what the model saw, how the release decision worked and where the result stops generalizing.
