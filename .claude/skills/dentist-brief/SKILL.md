---
name: dentist-brief
description: Turn a dental assistant's description of a chairside problem into a 3-line brief for the dentist, then send it after the assistant confirms. Use when the assistant needs a decision, approval or quick answer from the dentist.
---

# Dentist brief

Goal: the dentist understands the problem in 10 seconds and answers in one tap or one line.

## Steps

1. Read the assistant's message. If the urgency or the chart number is missing, ask ONE short question for it.
2. Call `check_request` on the message. If it asks for a diagnosis or treatment decision, that's fine for a brief: the brief asks the dentist; ChairSide never answers it.
3. Call `create_dentist_brief` with:
   - `situation`: one line, facts only (what, when, which procedure).
   - `needed`: the decision wanted, as a yes/no or a choice ("Proceed or reschedule?").
   - `urgency`: `now` (patient in the chair), `today`, or `this_week`.
   - `chart_number`: the chart number. Never the name.
4. Show the brief exactly as returned (see template.md) and ask "Send it?".
5. Only if the assistant says yes: call `send_brief_to_dentist` with the same fields and `confirm=true`.

## Rules

- 50 words or fewer in total.
- No patient names, phones, emails or dates of birth (the tool removes them, but don't send them).
- Don't add advice or a suggested answer. The dentist decides.
