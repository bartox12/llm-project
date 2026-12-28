# Web demo

A small local page where you seat a few LLM agents at a table and step through their decisions.
**You do not need it to understand the project.** No result in the report comes from here.

The prompt is a little longer than in the experiments: agents also see the number of rounds and the
history of all orders **with names**. Give agents neutral names. If one is called "Insider", the others
can read it.

```bash
uv run python web/server.py     # http://localhost:3001, needs LM Studio for new decisions
```

| File | What it does |
|---|---|
| `server.py` | local HTTP server |
| `session.py` | one market played agent by agent, using the same rules as `src/insider_market/` |
| `static/` | the page itself |
| `links.toml` | links to the LM Studio site shown on the page |
