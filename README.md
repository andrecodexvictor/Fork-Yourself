# Fork Yourself · Three lives, one decision

**Don't decide alone. Fork yourself.**

On December 31st, Maya has a resignation email sitting in Drafts. Should she quit her job to start a company? Before she hits send, **Novi**, her decision agent, follows three possible futures for 90 days.

One Maya keeps her paycheck. Another lands a customer just as her savings hit the reserve. A third writes back, “I sent an email tonight. It went to a customer, not my boss.”

Read the letters. Challenge the assumptions. Choose one life and carry two lessons into it. Novi knits the trade-offs into a sweater you can wear.

<img src="assets/mascot.webp" width="240" alt="Novi, a decision agent woven from three threads">

[Hosted demo](https://fork-yourself-car3b.sprites.app) · [One-minute judge guide](JUDGE.md) · [Run the source](#run-the-source)

This source is version 4. Check the hosted [health response](https://fork-yourself-car3b.sprites.app/health) before comparing it with this build. The per-worker endpoints require v3 or later. The Novi interface requires v4.

## Follow the evidence

| Choice | Service | What to inspect |
| --- | --- | --- |
| Stay | fork-yourself-stay | Time bought by keeping the job |
| Leap | fork-yourself-leap | Month-two cash and the three-month reserve |
| Leap in 6 months | fork-yourself (base) | Evidence of willingness to pay |

In the distributed demo, **Wake the clones** requests a dossier from each existing service. Each reads its own fictional checkpoint file and generates its own timeline. Open **See proof** to compare service names, timestamps, fingerprints and individual Box receipts. An equal fingerprint establishes equal normalized inputs. The checkpoint label comes from the operator. It does not independently establish Fly ancestry.

Each worker sends its own Markdown to the Sprites Box connector. The gateway holds the key. A confirmed upload has a Box file ID. A verified read-back means the returned bytes matched the submitted dossier. Unavailable and mismatched reads are distinct from failed uploads. Repeated runs reuse saved receipts for identical content. The merge is a story choice and never deletes a Sprite.

## Run the source

Python 3.10+ and its standard library are enough. No account, card, API key or package installation is needed.

```sh
python3 tests/smoke_test.py
python3 tests/test_timelines.py
python3 scripts/rehearse.py --port 8090
```

Open http://127.0.0.1:8090 in the same environment. Rehearsal starts three independent loopback processes, each with a separate directory in data/rehearsal. It clears integration settings, labels forks SIMULATED and saves dossiers LOCAL-ONLY. Stop the group with Ctrl+C.

For the single-process simulator use `python3 app.py --host 127.0.0.1 --port 8080`. For a CLI run use `python3 scripts/run_forks.py`. Opening index.html directly shows the embedded fictional preview. Refresh that preview and landing.html with `python3 scripts/refresh_demo.py` after changing the model.

## Configure existing Sprites

Use three already provisioned persistent Sprites with matching checkpoint files and authorized network access. This app never creates, restores or destroys infrastructure. The read-only `bash scripts/setup_sprite.sh` helper uses an authenticated flyctl and FLY_ORG to print file checksums for comparison. It may wake the services.

1. Run this same source on each service with `python3 app.py --port 8080`. Set FY_ROLE to stay, leap or later as shown in .env.example.
2. Set FY_BASE_SELF on each to the existing Maya base_self.json from the shared checkpoint. Keep it separate from the editable data/base_self.json. The schema and values must match `seeded_demo()` in fork_yourself/base_self.py. A marker or a different persona fails validation. FY_CHECKPOINT is an optional, identical, operator-verified label.
3. On the base only, set FY_STAY_URL and FY_LEAP_URL to the corresponding HTTPS origins, without paths. The base must be authorized to reach both services and a viewer needs access to follow their links. No access credentials are included. Private services that require additional authentication will report a fallback until an authorized route is available. Keep existing privacy controls.
4. To enable archiving, configure BOX_CONNECTOR_UPLOAD_URL on each service as `http://sprite.internal/v1/gateway/box/<connector-id>/upload/files/content`. Use a dedicated BOX_FOLDER_ID. The default is root. A same-name Box file conflict retries as a new version after checking the name, type and ID. Read-back attempts the gateway's files/{id}/content route. Gateway capabilities must be confirmed on the target platform.
5. GET /health, /api/proof, /api/timeline and /timeline are read-only. POST /api/run with {} on the base calls POST /api/timeline with {} on the forks and runs Later locally. These requests can write the fictional dossiers to Box. An unavailable or mismatched service is explicitly replaced by a local simulation. Verify all three origins and receipts individually.

## What changes with a decision?

This is one career decision with editable fictional assumptions. Edits simulate on the base and never go to the worker services or Box. The last simulation is saved locally under data/. The runway changes the risk scores, day-60 cash and reserve outcome. The map is a heuristic, not a prediction. Each timeline must challenge both others with numbers, state its premises and give a stop rule. Regret must differ by at least two points.

The three hem bars encode downside, regret and reversibility on a 0–10 scale. The merged ugliness score is ten times the mean of downside, regret and 10 minus reversibility across all three lives. Sweater Mode turns the volume up without changing the numbers. Novi is both the agent and its original yarn character.

Diaries default to deterministic templates. An optional OpenAI-compatible endpoint for private CLI experiments receives the decision and diary when the model variables are exported. Leave these unset on public services. HTTP requests and distributed workers use no model credentials. The source label distinguishes model edits and fallback.

**I lived three lives. I'm wearing the decision.**
