# Prompt Domain: Non-Research Decision & Trade-Off Analysis

Use when drafting prompts for practical, ambiguous, or high-stakes decisions where a full multi-track research campaign ([research.md](research.md)) or software architecture ADR (`praxis`) is overkill—e.g., business/product bets, buy-vs-build, vendor/tool selection, project scope trade-offs, or operator strategy.

## 1. Failure Modes This Domain Prevents

- **Sycophancy / option validation:** LLMs mirror whichever option the user sounds excited about.
- **Fake precision:** Unanchored `0–10` weighted scoring matrices hide subjective weights behind arithmetic.
- **Missing baseline:** Comparing Option A vs. Option B while ignoring "do nothing / keep status quo."
- **Reversibility blindness:** Treating a cheap, reversible experiment like an irreversible commitment (or vice versa).
- **Buried flip conditions:** Long pros/cons lists that never name the single assumption that would change the decision.

## 2. Core Decision-Prompt Rules

1. **Neutral Framing + Status-Quo Baseline:** State the decision neutrally without telegraphing a favored choice, and explicitly include the status-quo ("do nothing" or smallest lean change) as a first-class option.
2. **Hard Constraints First:** Separate non-negotiable disqualifiers (budget cap, deadline, legal/privacy ceiling, maintenance limit) from soft preferences.
3. **Facts vs. Load-Bearing Assumptions:** Require the model to separate known inputs from unverified assumptions, and flag which assumptions are load-bearing.
4. **Reversibility & Downside Asymmetry:** Force an explicit check on worst-case failure, exit/unwind cost, and whether the choice is a one-way or two-way door.
5. **Single Flip Condition + Smallest Test:** Require the output to state what single fact, number, or event would flip the recommendation, plus the cheapest reversible check to run before committing.
6. **Ban Unanchored Scoring:** Reject `1–10` weighted matrices unless every scale point is anchored to a real unit (dollars, hours, failure rate).

## 3. Decision-Analysis Prompt Template

Delete any bracketed line that does not apply:

```markdown
## Decision & Hard Constraints
Decision: <concrete choice to make, phrased neutrally>
Options under consideration:
- Baseline (status quo / do nothing): <current state>
- Option A: <description>
- Option B: <description>
Hard constraints (disqualifiers): <budget, timeline, maintenance ceiling, non-negotiables>
[Context / Known Facts: <verified inputs only>]

## Analysis Rules
- Do not validate a favored option; steelman the strongest case against your own recommendation.
- Do not use unanchored 0–10 scoring tables; compare options on concrete units and observable trade-offs.
- Separate known facts from assumptions; highlight any assumption that is load-bearing.
- Evaluate reversibility and worst-case downside (what happens if the choice is wrong, and can we unwind it?).

## Output Format
1. Recommendation (2–3 sentences, naming the strongest reason and main risk).
2. Option comparison table: Option | Core upside | Core downside / failure mode | Reversibility | Key constraint fit.
3. Load-bearing assumptions & flip condition (what single fact or threshold changes this call?).
4. Smallest cheap, reversible test to run before committing.
```

## 4. Domain Pre-Emission Check

- Decision phrased neutrally with an explicit status-quo / baseline option.
- Hard constraints separated from soft trade-offs; unanchored scoring matrices banned.
- Output forces steelmanned counter-case, reversibility check, flip condition, and smallest next test.
