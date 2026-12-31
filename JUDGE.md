# One minute with Maya

Use the v4 base service or run `python3 scripts/rehearse.py --port 8090` locally. All inputs are fictional.

| Time | Action | Evidence |
| --- | --- | --- |
| 0–10s | Click **Wake the clones**. | Novi splits into Stay, Leap and Later. Read the status under each name. Later is the base. |
| 10–20s | Click **See proof**. Open two timeline links. | Same input fingerprint, different diary and originating service. Check each Box ID and read-back label. A saved receipt is a previous upload. |
| 20–35s | Click **Run Maya’s decision** and select **Day 60**. | Starting with $13,200 and spending $2,200 monthly leaves $8,800. Only $2,200 remains above the reserve. |
| 35–45s | Open **Decision map** and switch challenges. Compare the six challenges and the five measures. | Stay is easiest to undo. What does it cost in regret? |
| 45–60s | Select **Letters** and click **Merge this timeline**. Try **Sweater Mode** for the encore. | Two stop rules survive, one sweater appears. **Copy my ending** copies the result without posting it. |

**Reality check.** The local rehearsal runs three Python processes, with SIMULATED forks and LOCAL-ONLY receipts. Real services require three reachable Sprite endpoints. A successful Box write requires a gateway receipt with an ID. Only a verified read-back opens a matched copy. Missing evidence stays visible.

**Try a counterfactual.** Click **Edit scenario** and change the fictional savings to $4,000. The early reserve stop changes Leap’s diary, risk bars and merged sweater. This edit runs locally on the server.

**Reproduce.** Run `python3 tests/smoke_test.py` then `python3 tests/test_timelines.py`. The latter tests real loopback requests and simulated Box responses without external credentials.
