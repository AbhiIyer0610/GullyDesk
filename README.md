# GooglyGuru: Tech Trouble Cricket

Bring your tech problem. Two AI models play it out like a super over, and you decide if it’s fixed.
One innings can be played; the second over, bowler, umpire and result are still to come.
The spec is in `docs/SPEC.md`.

## Setup (Windows, PowerShell)

Needs Python 3.12 and Node.js.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
npm --prefix web ci
Copy-Item .env.example .env   # then fill in the values
```

## Run

Two terminals, then open the address that the second one prints.

```powershell
python -m uvicorn googlyguru.api:app
npm --prefix web run dev
```

Set `$env:GOOGLYGURU_SCRIPTED = "1"` to call no model.

## Checks

```powershell
pytest -q
ruff check .
npm --prefix web run build
```
