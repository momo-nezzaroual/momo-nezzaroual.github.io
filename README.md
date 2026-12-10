# momo-nezzaroual.github.io

The project site for [agent-bench](https://github.com/momo-nezzaroual/agent-bench), an open
benchmark for AI coding-agent guardrails.

One static HTML file with inline CSS and JavaScript. No build step, no dependencies, no tracking.

Published twice, same file:

- <https://agent-bench.netlify.app> (Netlify, the address used in the READMEs)
- <https://momo-nezzaroual.github.io> (GitHub Pages, straight from this repository)

## What is on the page

- The problem, how the harness works, and the five conditions.
- An interactive view of the committed run: every episode, every action, with the policy decision.
- The commands that reproduce the run, the three repositories, the public roadmap and the compute
  the next release needs.

## Two blocks are generated

The run data and the terminal output come from the agent-bench repository. They are embedded in
`index.html` between markers and are not edited by hand.

| Block | Content | Source |
| --- | --- | --- |
| `RUN-DATA` | every episode with its per-turn log records | `results/results.json`, `results/logs/*.jsonl` |
| `RUN-OUTPUT` | the stdout of `python -m agentbench run --matrix` | a live run of the harness |

Regenerate them when a new run is committed:

```bash
python tools/build_run_data.py --agent-bench path/to/agent-bench
```

`--check` exits with a non-zero code when the page is stale. The page is rewritten only when the
result differs from what is already embedded.

## Editing

Everything else lives in `index.html`. Serve the folder with any local web server and open it in
a browser; that is the whole build.
