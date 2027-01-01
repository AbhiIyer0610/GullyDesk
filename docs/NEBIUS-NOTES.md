# Nebius notes

Raw material for the Nebius feedback questions (SPEC section 18). Add a dated line when
something happens; write only what was seen.

## Products used

| Product | Used for |
| --- | --- |
| Token Factory | All model calls, made directly over HTTPS (`googlyguru/models.py`) |
| AI Cloud | Planned: one CPU VM for hosting |

## What worked well

## Problems and surprises

- 31 Dec 2026: a Solver's private reasoning reached the screen as a step, cut off before any
  answer. Every chat call now sends `chat_template_kwargs: {"enable_thinking": false}`.
  `reasoning_content` is never shown or kept. A Solver reply is shown only if it is the fixed JSON
  (kind, text, search), checked in code. A reply with finish_reason `length`, bad JSON, think tags
  or prompt wording is retried (SPEC section 15), then becomes a dead ball that uses no ball (three
  in an over abandon it).
- 31 Dec 2026: without JSON mode, 4 of 120 replies from the two models were not valid JSON: a
  complete object followed by a stray `}`, `]` or `]}`, with finish_reason `stop`. With
  `response_format: {"type": "json_object"}`, which both accept, 0 of 120.

## What would help

## Cost and speed seen

- 31 Dec 2026, `scripts/check_replies.py`, thinking off, 5 problems on Lightning and Super VL:
  10 of 10 replies passed, all finish_reason `stop` with no reasoning returned. About 410 prompt and
  37 to 89 completion tokens, 0.4 to 1.4 seconds each.
- 1 Jan 2027, umpire on `openai/gpt-oss-120b`, `reasoning_effort: low` (accepted), JSON mode: first run
  12 of 13 verdicts right, 0.4 to 7.8 seconds each (the first four took 1.8 to 7.8). After one prompt
  fix, 20 of 20, 0.5 to 1.1 seconds. About 600 to 640 prompt and 56 to 156 completion tokens, all
  finish_reason `stop`. It reasons even with `enable_thinking: false`; that is dropped, never shown.
