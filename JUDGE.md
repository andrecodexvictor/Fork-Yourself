# One minute with Maya

Use the v3 base service or run `python3 scripts/rehearse.py --port 8090` locally. All inputs are fictional.

| Time | Action | Evidence |
| --- | --- | --- |
| 0–10s | Turn on **Sweater Mode**. Click **Wake the clones**. | Novelo splits into Stay, Leap and Later. Read the status under each name. Later is the base. |
| 10–20s | Click **See proof**. Open two timeline links. | Same input fingerprint, different diary and originating service. Check each Box ID and read-back label. A saved receipt is a previous upload. |
| 20–35s | Return to **Three lives, lived**. Read Leap on day 60. | Starting with $13,200 and spending $2,200 monthly leaves $8,800. Only $2,200 remains above the reserve. |
| 35–45s | Open **Full dossier**. Compare the six challenges and the five measures. | Stay is easiest to undo. What does it cost in regret? |
| 45–60s | Read a letter. Click **Merge this timeline**. | Two stop rules survive, one sweater appears. **Copy my ending** copies the result without posting it. |

**Reality check.** The local rehearsal runs three Python processes, with SIMULATED forks and LOCAL-ONLY receipts. Real services require three reachable Sprite endpoints. A successful Box write requires a gateway receipt with an ID. Only a verified read-back opens a matched copy. Missing evidence stays visible.

**Try a counterfactual.** Edit the fictional savings to $4,000. The early reserve stop changes Leap’s diary, risk bars and merged sweater. This edit runs locally on the server.

**Reproduce.** Run `python3 tests/smoke_test.py` then `python3 tests/test_timelines.py`. The latter tests real loopback requests and simulated Box responses without external credentials.
