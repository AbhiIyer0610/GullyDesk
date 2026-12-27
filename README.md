# GullyDesk: Support Desk Cricket

## Setup (Windows, PowerShell)

Needs Python 3.12 and Node.js.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
npm --prefix web ci
Copy-Item .env.example .env   # then fill in the values
```

## Checks

```powershell
pytest -q
ruff check .
npm --prefix web run build
```
