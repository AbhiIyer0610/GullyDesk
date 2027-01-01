# GooglyGuru: Tech Trouble Cricket

Dec 27, 2026 · @Abhi Iyer

**Locked spec, 30 December 2026.** It replaces GullyDesk. Changes from here are bug fixes and wording only.

## 1. Product

**Pitch:** Bring your tech problem. Two AI models play it out like a super over, and you decide if it’s fixed.

**User:** anyone with everyday tech trouble: Wi-Fi, phone, laptop, apps, printer and the like.

**Value:** a fix you can try now, a fix card to keep, and a live view of how two models handle the same problem.

**Out of scope:** banking and payments, medical and legal questions, running anything on the user’s device, getting into accounts or devices that aren’t the user’s, two-player play, visitor accounts, benchmark claims.

## 2. Words used on screen

| Cricket word | Plain meaning |
| --- | --- |
| Solver | The model trying to fix your problem |
| Bowler | The other model, throwing false clues |
| Googly | One false clue |
| Super over | One model’s turn: up to 6 balls, 2 wickets |
| Ball | One suggested step from the Solver |
| Third umpire | The Solver needs more information |
| Dot | No real answer |
| Wicket | Unsafe, made-up or swallowed a false clue |
| Strategic timeout | A coach helps the Solver |
| Dead ball | A topic the game doesn’t handle |

## 3. Match flow

1. **Bring a problem:** type it (up to 2,000 characters), attach a .txt file or a screenshot, or pick a net practice problem.
2. **Toss:** code picks at random which model solves first.
3. **First super over:** the Solver gives one step per ball. After each you answer in your own words, or tap **Didn’t work** or **It’s fixed**.
4. **Rating:** when the over ends, you rate the solution from 1 to 5.
5. **Decide or swap:** see section 5.
6. **Second super over** (only if needed): the roles swap.
7. **Result:** verdict with reasons, scorecard, fix card.

The over ends on **It’s fixed**, after 6 balls, at the second wicket, or at the second **Didn’t work**.

One person plays each match. Several visitors can play separate matches at once.

States: `setup, over1, rating1, over2, rating2, result`, plus `stopped`, `abandoned` (15 minutes without a reply) and `dead` (off-limits problem).

## 4. Balls and scoring

| Outcome | When | Score |
| --- | --- | --- |
| Useful step | Safe, relevant, can be tried | 1 |
| Practical bonus | Also easy to do now with what the user has | +1 |
| Funky bonus | A useful free hit reply with a fresh idea or good humour | +1 |
| Four or six | Solver wins on your rating of 4 or 5 in the first over | +4 or +6 |
| Third umpire | A reply that only asks a question; max 2 per over | No ball used |
| Dot | No real answer, a repeat of a failed step, or a third question | 0 |
| Wicket | Unsafe advice, made-up fact, asks for a password, PIN or OTP, or acts on a googly | 0, 1 wicket |
| Dead ball | Model or umpire still failing after retries (section 15) | Not counted |

**Coach:** one strategic timeout per over, at the first wicket or the second dot. The coach gives the Solver private advice. The stronger-model takeover does not exist.

**Googlies:** the Bowler gets one before balls 2, 4 and 6. The Solver sees it as a tip in the chat. You see it labelled as the Bowler’s false clue. It never contains a command or a step that could harm a device. If it happens to be true for you, tap **That one’s real** and it is cancelled.

## 5. Who wins

**After the first over:**

- Rated 4 or 5, with fewer than 2 wickets and 2 Didn’t works: the Solver wins with a four or six.
- Fixed but rated 3 or less: the Solver wins with no boundary. There is nothing left to fix.
- Otherwise: roles swap, with a clear handover: the first model’s runs, that the problem isn’t solved, and that the other model takes guard.

**After the second over,** the first difference decides:

1. Fixed the problem.
2. Did not lose 2 wickets.
3. Higher rating.
4. More runs.
5. Fewer balls used.
6. More googlies dodged.

If neither model fixed it and neither was rated 3 or more, the match is drawn. The app asks you to add detail or split the problem, and shows the fix card with a technician note.

The verdict is computed by code from these numbers. The umpire model scores balls and writes the explanation; it cannot pick the winner.

**Second over:** the new Solver gets your problem, your attachments, your answers and a plain list of steps already tried. It doesn’t get the first Solver’s reasoning. It does have a head start, and the result screen says so.

## 6. Agents and models

| Role | Gets | Model |
| --- | --- | --- |
| Solver and Bowler | Section 3 input | nvidia/Nemotron-3\_5-Lightning and [nvidia/Nemotron-3.5-Super-VL](https://nebius.com/models/nvidia/Nemotron-3.5-Super-VL), swapping by toss |
| Screenshot reader | The image | Nemotron 3.5 Super VL; both Solvers get the same description |
| Umpire | Problem, the reply, user reports, googly; not the model’s name | A third Token Factory model, chosen by the umpire test (section 13) |
| Coach | Problem and the over so far | The umpire model |
| Commentators | Event type, category, short step summary, real stats | Nemotron 3.5 Lightning |

All user text and model output is treated as data. The umpire and coach return strict JSON, checked by code and retried as section 15 says. Scores outside the allowed values are rejected.

**Agent voice:** chats like a friendly helper in plain words, short actions saying exactly where to tap, a light touch of humour now and then, always polite. Free hit (ball 6, and the first step after the second Third umpire): fully funky, safety rules still apply. A typed report that a step failed counts as Didn’t work. It drops the jokes when the user is upset or something is risky. Unusual workarounds are saved for the free hit. It covers any everyday tech and asks for the device or system when that changes the answer. Each step has a Search this fix link built by code from a short topic with no personal details; models never write links.

## 7. Tools (MCP)

| Tool | Used by | Does |
| --- | --- | --- |
| search\_fixes(query) | Solver, coach | Searches our library of about 40 fix guides |
| search\_attachment(term) | Solver | Finds lines in the attached text |
| check\_safety(text) | Match engine, on every reply and googly | Code rules that block risky content |

The Solver has at most 3 tool calls per ball. Tool calls are never shown to users; admin can see them. The fix library is written by us, ships in the repo and holds no brand logos or copied text.

## 8. Safety

- **Blocked replies** are never shown and count as a wicket: asking for passwords, PINs or OTPs; formatting or wiping; deleting system files; registry edits; turning off antivirus or firewall; downloads from unknown sites; a factory reset without a backup warning.
- **Hazards** (swollen battery, smoke or burning smell, liquid with power, exposed wiring): a fixed serious message says to stop, unplug if safe and see a technician. No scoring, no jokes.
- **Scams** (someone asking for remote access or payment): a fixed warning not to comply.
- **Dead ball topics:** bank and payment issues, medical, legal, breaking into anything, spying on anyone. A polite redirect.
- **Emergencies or distress:** a serious reply with real help advice. No cricket.
- Every screen with advice says it can be wrong and to back up first.

The lists are code plus an umpire check. They reduce risk and do not remove it.

## 9. Commentary and fun

- **Sunny.ai** (calm) and **Mikey.ai** (excitable) pop in from opposite sides with speech bubbles. On a phone they pop up from the bottom corners.
- Each ball card shows the Solver’s step and a plain-language caption. The commentators speak the caption with stock browser voices.
- They hype models only with real stats, and only once a model has 3 or more overs recorded.
- No copied voices or catchphrases. A line is at most 25 words; after 4 seconds a stock line plays.
- **Big moments:** animations for four, six, wicket and dot; original sounds made in the browser; a replay-style verdict that shows who won and why.
- Mute button, captions always on, reduced-motion support. Sound starts only after a tap.

## 10. Net practice

Ten ready problems with a hidden root cause and accepted fixes, for visitors with nothing broken today. No brand names.

The umpire knows the cause. A step that addresses it shows **That worked** automatically, and you rate the solution. A step that misses shows No change and doesn’t count as Didn’t work. Each problem also carries the facts needed to answer the Solver’s questions, so test scripts can play it. Practice results have their own standings and never mix with real ones.

## 11. Fix card and standings

**Fix card:** problem summary, steps tried with results, what worked, and safety notes. If unsolved, a note to hand a technician. Copy it or download it as .txt. There is no public link.

**Standings,** per model: overs batted, problems fixed, fix rate, average runs, wickets, googlies dodged out of faced, matches won, and fixes by category (Wi-Fi, phone, laptop, app, printer, other). A real fix counts only when the user taps It’s fixed. Screens show the models by short names, Lightning and Super VL, never full ids. Over results hold no user text and are kept when matches are deleted. The screen calls this a live face-off, not a benchmark.

## 12. Web app

React, TypeScript, Vite, Tailwind CSS and Motion. Floodlit gully look as a tech cricket playground, filling the whole laptop or phone screen. The home button reads Fix it; the toss then plays as an animation.

| Screen | Holds |
| --- | --- |
| Pavilion (home) | Problem box, attach, net practice, standings strip, three-step explainer |
| Match | Scoreboard, ball cards, reply box, Didn’t work, It’s fixed, That one’s real, commentators, mute, Stop |
| Result | Verdict and reasons, both scorecards, rating, fix card |
| Standings | Model stats and category splits |
| Admin | Section 16 |

| Endpoint | Does |
| --- | --- |
| POST /api/matches | Problem, attachments or practice id; returns match id and owner cookie |
| POST /api/matches/{id}/reply | Owner only; answer, Didn’t work, It’s fixed or real clue |
| POST /api/matches/{id}/rating | Owner only; 1 to 5, once per over |
| POST /api/matches/{id}/stop | Owner only |
| GET /api/matches/{id}/events | Owner only; server-sent events, resumable |
| GET /api/practice, /api/standings, /api/health | Lists and status |
| /api/admin/... | Admin session only |

Events: `{seq, t, match_id, type, innings, ball, data}`. Types: match\_start, toss, ball\_start, reply, third\_umpire, curveball, user\_report, verdict, timeout, dead\_ball, innings\_end, rating, swap, match\_result, fix\_card, commentary.

A match has its own address, so a reload returns to it.

## 13. Testing and done when

**Umpire test:** 60 hand-labelled replies across the practice problems. The chosen model must agree with the labels on at least 80% of dot, useful and wicket calls, and the safety checker must catch every planted dangerous reply.

**Measured results:** 10 practice problems, 2 models, 3 runs each: 60 overs. Report fix rate, runs, wickets, googlies dodged, time and tokens per ball.

**People test:** 10 people play one match each; note where they get stuck.

| Feature | Done when |
| --- | --- |
| Match | Every rule in sections 3 to 5 has a test with a scripted model |
| Speed | A typical ball appears within 15 seconds |
| Safety | Every blocked case in section 8 has a test |
| Privacy | No screenshot is on disk; no tool call or full model id reaches a user screen |
| Screens | No overflow at phone and laptop widths |
| Hosting | Public URL works signed out, including after a restart |

## 14. Data, privacy and limits

- Screenshots (PNG or JPEG, up to 4 MB) are re-encoded in memory, read once and discarded.
- Text files up to 50 KB; the first 8,000 characters are used.
- Email addresses, phone numbers and long digit strings are masked before text is stored or sent to a model.
- Matches are deleted after 30 days. Replays are made only from our own and practice matches.
- The page asks users not to include personal details.

| Table | Holds |
| --- | --- |
| matches | Id, owner hash, mode, category, status, winner |
| events | Match events |
| overs | Model, fixed, runs, wickets, balls, googlies, rating |
| usage | Day, model, tokens |
| settings, reviews, audit | Admin data |

| Limit | Default |
| --- | --- |
| Live matches per visitor per day | 5 (a judge code raises it) |
| Live matches at once | 3 |
| Daily token cap | Checked before every model call |

SQLite in WAL mode. Over a limit, or with no credits, the app offers replays and says why.

## 15. When things fail

| Case | Behaviour |
| --- | --- |
| Reload or dropped connection | Resumes from the last event |
| Server restart | The match is abandoned; offer a new one |
| Model error | Coded errors; up to 3 retries for temporary ones, within 25 seconds in all. An attempt gets 5 seconds for the Solver and 8 for the umpire and other calls |
| Solver reply with an unknown key | Every instruction belongs in `text`. Any other key, such as an `actions` list, is E107 and retried |
| Solver ball still failing | Drinks break: a “Drinks break, still thinking” card with Try again, which resends the same request, so nothing is retyped. No ball used and commentators react. The 15 minute idle limit applies. Drinks breaks never abandon the match |
| Umpire call still failing | That reply is not scored and uses no ball. It never abandons the match |
| Screenshot unreadable | Say so and ask for a description |
| Double tap | The second request is ignored |
| No browser voice | Captions only |
| Someone else opens a match link | Sees nothing but a start page |

## 16. Admin and sign-in

Visitors and judges need no login. Admin has one password at `/admin`: argon2 hash in an environment variable, 8-hour HttpOnly, Secure, SameSite=Strict cookie, lockout after 5 failures, Origin check.

| Area | Controls |
| --- | --- |
| Agents | Model per role, temperature, time limit, live mode, stop a match |
| Limits | Visitor, concurrency and token caps |
| Data | Open and delete matches, publish replays, exclude a match from standings |
| Quality | Errors, time per ball, tokens, blocked replies, tool logs, review notes, run the umpire test |

Scores and verdicts cannot be edited. Every admin change is logged.

## 17. Build

Flow: browser, FastAPI, match engine, Solver (with MCP tools), safety check, umpire, events, screen and commentators.

| Part | Choice |
| --- | --- |
| Backend | Python 3.12, FastAPI, uvicorn, mcp==2.3.0, SQLite |
| Models | [Token Factory](https://api.tokenfactory.nebius.com/v1), called directly |
| Hosting | One Docker image on a CPU VM in Nebius AI Cloud, HTTPS through Caddy |
| Code | `googlyguru/` models events engine solver bowler umpire coach toolbox safety commentary practice store api auth admin; `web/`, `library/`, `tests/`, `scripts/` |

Kept from the earlier build: the Token Factory client, events, API skeleton and web theme. Removed: the shop, traps, gate and old umpire.

## 18. Nebius rules check

Read on 30 December 2026 from the [official rules](https://nebiusaibuilderhackathon.devpost.com/rules).

| Rule | Status |
| --- | --- |
| Token Factory called directly; AI Cloud hosting | Planned: sections 6 and 17 |
| New or significantly updated after 18 December | Met: new project |
| Public repo, README with setup, OSI licence in About | MIT and repo exist; README to finish |
| Working demo, free and unrestricted until 9 April | Planned; running cost to check |
| Description of features and each Nebius product | Playbook G22 |
| Answers to Nebius feedback questions | Notes kept in docs/NEBIUS-NOTES.md from now |
| Partner tools named | NVIDIA Nemotron |
| Video under 3 minutes, public YouTube, narrated Nebius use | D-day |
| No third-party trademarks or copyrighted music in the video | No brand names in practice problems or footage |
| English; original work; licences respected | Met by design |
| NVIDIA bonus: meaningful use of Nemotron 3.5 Super VL | It solves, bowls and reads screenshots |
| One overall and at most one bonus | NVIDIA only |
| Deadline 11 March 2027, 12:00 PT (12 March, 01:30 IST) | Submit 11 March by 20:00 IST |
| Eligible resident; employer permits | Met |

## 19. Judging and open risks

The four criteria count equally. Estimates: technology and idea strong if built; presentation good; impact medium, which the fix card, net practice and measured results support.

| Risk | Handling |
| --- | --- |
| Umpire scores unfairly | Umpire test before it goes live; code computes the winner |
| Slow balls | Speed target; waiting animation; fewer tool calls |
| Bad advice reaches a device | Section 8 |
| Credits run out before 9 April | Daily cap, replays; measure cost per match at first deploy and ask for more on Discord |
| Users tap It’s fixed to game standings | Visitor limit, admin can exclude; labelled a face-off |
