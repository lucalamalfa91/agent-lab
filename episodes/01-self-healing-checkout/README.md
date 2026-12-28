# 01 · Self-Healing Checkout

A missing coupon crashes a synthetic €80 checkout. A local coding model writes a regression test that catches its own first failed fix. On the second attempt, the model changes `promo.Trim()` to `promo?.Trim()`.

[Watch the episode](https://www.linkedin.com/posts/lucalamalfaprofile_dotnet-aiagents-softwareengineering-ugcPost-7543241749369024512-Af1y/) · [Inspect the patch](artifacts/Pricing.patch) · [Read the two tests](artifacts/Regression.csx) · [Inspect the recorded events](recorded.ndjson)

## What happened

| Stage | Observation from the recording |
| --- | --- |
| Reproduce | The same request without a coupon went from HTTP 200 to HTTP 500 after fault injection. |
| Attempt 1 | The model selected line 12 and returned the original expression unchanged. Its regression test exposed the exception again. |
| Attempt 2 | After error feedback and a null-safety hint, the model added the null-conditional operator. Both generated checks passed. |
| Release decision | The host evaluated 36 input pairs withheld from the prompt. All matched the reference rule. |
| HTTP verification | The checkout returned HTTP 200 and €80 without a coupon. The same order with `SAVE10` cost €70. |

The recorded time from the fault to verified recovery was **128.787 seconds**. The video shortens generation and waiting time. This is one recorded run of a deliberately constrained experiment. All prices are synthetic. No payments or production services were involved.

## Replay without a model

Open [AgentLab-Repair-Replay.html](AgentLab-Repair-Replay.html) locally after downloading or cloning this repository. The file embeds the two recorded traces. It works offline.

- **Break checkout** plays the captured server events. **Fast replay** skips the wait.
- **Apply SAVE10** checks the discounted amount. **Reset** restores the initial view.
- **See rollback** plays a separate [run](evidence/rollback.ndjson) with a [different retry prompt](evidence/neutral-retry.mjs). After three rejected proposals, the host restored the baseline. The two runs alone cannot establish how much the hint changes the success rate.

## Audit the saved patch

From this directory, with the .NET 8 SDK installed, run the following command.

```sh
dotnet run --project audit/Audit.csproj
```

The [audit](audit/Program.cs) compiles the [broken](src/Pricing.cs) and [repaired](artifacts/Pricing.cs) rules with Roslyn. It checks that the first test reproduces the original exception, runs both tests on the repair and evaluates a separate grid of 100 inputs, including the €10 eligibility boundary. Some cases overlap the 36 probes in the video. No Node process or model is needed.

```text
RED: reproduced original NullReferenceException
GREEN: both generated tests passed on patched code
Post-run audit passed: 100 input pairs
```

## How the decision works

```mermaid
flowchart TD
  A["Inject the faulty pricing rule"] --> B["Capture HTTP 500 and stack trace"]
  B --> C["Local model proposes one line and two tests"]
  C --> D{"Syntax and test expectations valid?"}
  D -->|Yes| E{"Both tests and 36 pricing checks pass?"}
  D -->|No| F{"Attempts left?"}
  E -->|No| F
  F -->|Yes| C
  F -->|No| G["Restore baseline"]
  E -->|Yes| H["Swap the pricing delegate in memory"]
  H --> I{"Both HTTP probes pass?"}
  I -->|Yes| J["Report recovery"]
  I -->|No| F
```

[Program.cs](Program.cs) owns the checkout and decides which delegate runs. [Engine.cs](Engine.cs) compiles source and extracts stack frames. [agent.mjs](agent.mjs) passes the numbered source, failing request, exception and pricing requirements to Qwen2.5-Coder 1.5B Instruct. A grammar limits the response to a line number, a return statement and two test calls. The model supplies the expression and test values. The test categories and the pricing contract are fixed in advance.

[Validate.cs](Validate.cs) checks the proposed syntax and compiles the assertions. The host checks their expected totals against its own reference rule before it evaluates the patch. The model has no deployment permissions. The only release is a delegate swap inside the local process.

## Run a fresh experiment

Use an isolated development environment with .NET 8 SDK, Node.js 22 or 24 and npm. The capture used Linux x64 and Node.js 24. Start from a clean copy of the episode directory. A successful run overwrites the local files `artifacts/Pricing.cs` and `artifacts/Regression.csx`. Keep a separate copy for auditing the original capture.

**Linux**

```sh
bash start.sh
```

**Windows PowerShell** (startup script supplied, untested on Windows)

```powershell
.\start.ps1
```

The scripts download the [Q4_K_M model](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF) (about 1.12 GB), verify its SHA-256 digest and install the locked npm dependencies with lifecycle scripts disabled. Linux also accepts a path to the same verified file in `MODEL`. Windows uses `model.gguf` in this directory.

Open [the local checkout](http://127.0.0.1:5182/) in one tab. Choose **Break checkout**, follow the trace and try **Apply SAVE10** if recovery succeeds. Timing and success can vary by machine and runtime. Close the server with Ctrl+C.

Keep the server on loopback. The host compiles restricted C# expressions in-process. Treat this as a local demonstration for a known fixture. It does not provide isolation for arbitrary code or untrusted workloads.

## Rebuild the recording

The optional recording tools use Python 3, NumPy, Playwright with Chromium, and FFmpeg with drawtext. Set `CHROME` to the Chromium executable if it differs from `/usr/bin/chromium`. Use a disposable working copy for capture, which replaces the recorded trace and media.

```sh
# From the saved traces, rebuild both HTML variants and test the offline UI.
python make.py
python replay.py
python check.py

# After installing live dependencies, with the server stopped, capture a new run.
bash record.sh
```

The replay test exercises the successful and rollback paths at 390 and 1280 pixels. The [Space Grotesk fonts](fonts/) are distributed under the [SIL Open Font License](fonts/OFL.txt). Model weights and installed dependencies are excluded.
