# Rimal AP Intelligence Agent

## Interview assessment

I built this independent case-study prototype as a technical assessment for the ARIS presales interview process. The demo walks through payment scheduling, discount recovery, and invoice price variance, with a simulated human approval workflow. See the [demo walkthrough](DEMO.md).

This local presales demo uses React and Tailwind CSS, a FastAPI backend, SQLite and Qwen through Ollama. The verified case-study aggregates come from the supplied ARIS findings. The invoice explorer and workflow tools use a separate synthetic dataset dated 21 December 2026. Approvals record a simulated decision only. The app has no connection to ARIS, an ERP, banks or suppliers.

## Start on Windows

1. Install Python 3.10 or later, Node.js 22.12 or later and Ollama. Run `ollama list` to check for Qwen. The launcher prefers the installed `qwen3.5:4b`. If no Qwen model is installed, run `ollama pull qwen3.5:4b`.
2. Double-click `Start-Rimal.cmd` or run it in PowerShell. The first run installs dependencies, builds the interface and starts the app at [http://127.0.0.1:8000](http://127.0.0.1:8000). Add `-NoBrowser` to skip opening a tab.
3. Check the model badge in Agent workspace. Before presenting, run one scenario to warm Qwen. The first response can take a couple of minutes on a cold model. When Ollama is unavailable, the app shows Python-generated evidence and reports the model fallback in the tool log.

Runtime uses local services. Initial dependency installation and an optional model download require internet access. To pick a different installed tag, run `$env:RIMAL_MODEL = 'qwen3.5:4b'` before startup. The default Ollama endpoint is `http://localhost:11434`.

The startup script prints the server PID. To stop it, run `Stop-Process -Id <PID>` with that PID. The local SQLite file at `data/rimal.sqlite3` retains runs, approvals and audit events across restarts. To keep rehearsal and interview sessions separate, set `RIMAL_DB` to a different database path before startup. The dashboard and API bind to the Windows loopback address. Reviewer names are entered manually for the local demo.

## How the agent works

Qwen selects allowlisted read-only tools for AP questions. A demo scenario runs its designated tool directly. Greetings, unrelated requests and guidance on how to approve a simulation stay in chat without creating analysis audit entries. Follow-up questions can reuse the last selected analysis without creating a second review request. Python calculates evidence, creates the policy-checked proposal and persists the execution log. Qwen writes a qualitative response from the findings. The Evidence tab shows the exact figures, synthetic invoice rows, impact and recommendation. The Tools tab shows what ran and whether Qwen supplied the summary.

Payment scheduling excludes discounts, duplicates, blocked or paid records and proposes a two-calendar-day due-date buffer for qualifying Jeddah invoices. Discount monitoring distinguishes historical misses, open windows and blocked opportunities. Duplicate detection matches supplier, normalized reference and amount. Eastern Tools analysis compares line-level invoice and PO prices. All sensitive recommendations require a reviewer to enter a name, note and explicit simulation confirmation. A decision writes to the approval and audit tables without changing invoice records.

## Verify

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
npm.cmd --prefix frontend run build
```

The [interview demo script](DEMO.md) walks through the three scenarios and a review decision.
