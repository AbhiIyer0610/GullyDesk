# GooglyGuru
Tech trouble cricket: two AI models play out your tech problem like a super over.
Spec: docs/SPEC.md. Read only the sections a task names. The spec is final;
if code and spec disagree, ask.

## Rules
- Windows dev, Linux deploy. Python 3.12, pathlib, UTF-8 everywhere.
- Smallest code that meets the spec. No extra features or dependencies.
- mcp==2.3.0: use mcp.server.mcpserver.MCPServer (not FastMCP),
  mcp.server.lowlevel.Server(on_list_tools=, on_call_tool=) and mcp.Client.
  Check signatures in the installed package before guessing.
- web/: React function components, strict TypeScript, no 'any', Tailwind.
- Models are called directly at Token Factory. No routers, no other providers.
- Never read or print .env. No secrets in code, logs or commits.
- Tests use scripted models, never the network.
- Do the task, run its checks, report in 5 lines or fewer. Do not commit.
- Every change in behaviour must be visible in the web UI. Reuse the theme tokens.

## Commands
pytest -q
ruff check .
npm --prefix web run build

## "ship <message>"
Run all commands above. If all pass: git add -A, check that no secret or large
file is staged, commit with the message, push. If not, stop and say why.