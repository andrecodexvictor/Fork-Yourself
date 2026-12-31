"""Novi: a bounded, goal-directed career-decision agent.

No chat sessions on the server. A turn consumes the prior fictional scenario
and optional preference, chooses an experiment and computes the next question.
An optional model can interpret intent, but never constructs a tool call or URL.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request

from .base_self import BaseSelf, seeded_demo
from .dossiers import TIMELINES, run_decision

GOALS = {
    "safety": (1, -3, 3, -1, 0),
    "growth": (4, -1, 0, -2, 0),
    "evidence": (1, -1, 1, -1, 3),
}
METRICS = ("upside", "downside", "reversibility", "regret", "value_of_waiting")
NEXT = {
    "stay": "Keep the paycheck. Book one customer interview this week and revisit the decision in 30 days.",
    "leap": "Before resigning, ask for one paid pilot. Pause at the reserve floor or after 90 days without a buyer.",
    "later": "Keep the job for now. Ask ten prospects for a paid pilot. Review the evidence on day 90 before committing to six months.",
}
ACTIONS = {
    "safety": "Protect savings",
    "growth": "Maximize upside",
    "evidence": "Test demand",
    "delay": "No sales for 90 days",
    "cut": "Cut costs by 20%",
    "cash": "Check my runway",
    "reset": "Reset to Maya",
}
INTENTS = {
    "reset": r"reset|start over|recomeçar|reiniciar",
    "delay": r"no (sales|customers|revenue)|zero (sales|revenue)|delay|sem (vendas|clientes|receita)",
    "cut": r"cut costs|spend less|reduce costs|cortar custos|reduzir gastos",
    "evidence": r"demand|customer|validate|wait|later|demanda|esperar|cliente|validar",
    "safety": r"safe|risk|stability|protect|secure|stay|segur|estab|risco|proteg",
    "growth": r"grow|upside|leap|quit|resign|ambit|regret|crescer|sair|demitir|arrepender",
    "cash": r"runway|cash|how long|reserve|burn|money|reserva|dinheiro|quanto tempo",
}


def interpret(message):
    """Only classify text as an allowed intent, with opt-in for external inference."""
    for key, label in ACTIONS.items():
        if message.casefold() == label.casefold():
            return key, "rules"
    source = "rules"
    if os.getenv("NOVI_MODEL_ENABLED") == "1":
        url = os.environ.get("FORK_YOURSELF_LLM_URL", "")
        token = os.environ.get("FORK_YOURSELF_LLM_API_KEY", "")
        source = "rules (model unavailable)"
        if url.startswith("https://") and token:
            model = os.getenv("FORK_YOURSELF_LLM_MODEL") or "gpt-4o-mini"
            body = {"model": model, "messages": [
                {"role": "system", "content": "Classify the career question. Answer with one key, or unknown. "
                 + json.dumps(ACTIONS)},
                {"role": "user", "content": message}], "max_tokens": 12}
            try:
                req = urllib.request.Request(url, data=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json", "Authorization": "Bearer " + token})
                with urllib.request.urlopen(req, timeout=8) as res:
                    key = json.load(res)["choices"][0]["message"]["content"].strip().lower()
                if key in INTENTS and key != "reset":
                    return key, "model intent + rules"
            except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError):
                pass
    return next((k for k, pattern in INTENTS.items() if re.search(pattern, message, re.I)), "unknown"), source


def stress_test(base):
    """Compare remaining spendable cash with the reserve under zero sales."""
    burn = base.monthly_burn_usd
    reserve = 3 * burn
    return [{"day": day, "balance": round(base.budget_usd - burn * day / 30, 2),
             "above_reserve": round(base.budget_usd - burn * day / 30 - reserve, 2)}
            for day in (30, 60, 90)]


def plan(base, goal=None, *, delayed=False):
    tests = stress_test(base)
    free = tests[-1]["above_reserve"]
    gap = max(0, -free)
    floor = base.monthly_burn_usd * 3
    why = (f"With zero sales, day 90 leaves ${free:,.0f} above a ${floor:,.0f} reserve."
           if free > 0 else f"With zero sales, day 90 leaves a ${gap:,.0f} gap below the ${floor:,.0f} reserve."
           if gap else f"With zero sales, day 90 lands exactly on the ${floor:,.0f} reserve.")
    if not base.monthly_burn_usd:
        why = "At zero monthly spending there is no cash deadline. Check the expense estimate first."
    if goal is None:
        return dict(answer=why + " What matters most to Maya?", tests=tests, pick=None,
                    choices=["safety", "growth", "evidence"], goal=None)
    dossiers = run_decision(base, enrich=False)["dossiers"]
    ranking = {}
    for dossier in dossiers:
        key = dossier["key"]
        if key == "leap" and (gap or delayed or not base.monthly_burn_usd):
            continue
        ranking[key] = round(sum(w * dossier["scores"][m]
                                 for w, m in zip(GOALS[goal], METRICS)), 2)
    pick = max(ranking, key=ranking.get)
    name = next(t["name"] for t in TIMELINES if t["key"] == pick)
    audit = {"growth": "upside", "safety": "financial safety", "evidence": "proof of demand"}[goal]
    if delayed:
        why += " No buyer by day 90 triggers Leap’s stop rule."
    if gap:
        why += f" To protect it, add ${gap:,.0f} in savings or cap spending at ${int(base.budget_usd // 6):,} per month."
    return dict(answer=f"For {audit}, I’d explore {name}. {why} {NEXT[pick]}",
                pick=pick, goal=goal, tests=tests, ranking=ranking,
                choices=["delay", "cut", "reset"] if not delayed else ["safety", "evidence", "reset"])


def turn(payload):
    msg = payload.get("message")
    if not isinstance(msg, str) or not 0 < len(msg.strip()) <= 400:
        raise ValueError("Invalid question")
    msg = msg.strip()
    goal = payload.get("goal")
    if goal is not None and goal not in GOALS:
        raise ValueError("Unknown goal")
    base = BaseSelf.from_dict(payload["base_self"]) if isinstance(payload.get("base_self"), dict) else seeded_demo()
    base.persona_name = seeded_demo().persona_name
    delayed = payload.get("delayed") is True or "No sales for 90 days" in base.assumptions
    changed = False
    # Dollar amounts are parsed locally. Never pass them to an interpreter.
    amounts = re.findall(r"(?<![\w.,])\$?(\d+(?:,\d{3})*(?:\.\d+)?)\s*(k)?\b", msg, re.I)
    expense = re.search(r"spend|burn|expense|gasto|monthly costs|a month|per month|/mo|por mês", msg, re.I)
    savings = re.search(r"sav|budget|poup|guard|i have|tenho", msg, re.I)
    if re.search(r"[-−]\s*\$?\s*\d|\$\s*[-−]", msg) or (len(amounts) > 1 and "$" in msg):
        raise ValueError("Use one positive USD amount at a time")
    if (len(amounts) == 1 and "%" not in msg and
            not re.search(r"\d+\s*(?:months?|days?|weeks?|meses|dias)\b", msg, re.I)
            and (savings or expense or "$" in msg or amounts[0][1])):
        value, scale = amounts[0]
        number = float(value.replace(",", "")) * (1000 if scale else 1)
        if expense:
            base.monthly_burn_usd = number
        else:
            base.budget_usd = number
        base.validate()
        action, source, changed = "cash", "rules", True
    else:
        if "$" in msg:
            raise ValueError("Use a valid USD amount")
        action, source = interpret(msg)
    if action == "cut" and "%" in msg and not re.search(r"\b20\s*%", msg):
        action = "unknown"
    if action == "reset":
        base, goal, delayed, changed = seeded_demo(), None, False, True
    elif action == "cut":
        base.monthly_burn_usd = round(base.monthly_burn_usd * .8, 2)
        changed = True
    elif action == "delay":
        delayed, goal = True, goal or "evidence"
    elif action in GOALS:
        goal = action
    response = plan(base, goal, delayed=delayed)
    if action == "unknown":
        response["answer"] = "I can test this start-up decision. Try “I have $8,000 saved”, “I spend $1,800 a month” or choose a priority."
        response["choices"] = ["cash", "safety", "growth", "evidence"]
    elif action == "cash" or changed:
        months = (f"{base.runway_months:g} months of cash" if base.monthly_burn_usd
                  else "no monthly burn")
        response["answer"] = f"At ${base.monthly_burn_usd:,.0f} a month, Maya has {months}. " + response["answer"]
    return dict(**response, source=source, delayed=delayed, changed=changed, action=action,
                base_self=base.to_dict(), options=[ACTIONS[k] for k in response["choices"]])
