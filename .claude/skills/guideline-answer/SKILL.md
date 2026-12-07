---
name: guideline-answer
description: Answer a dental assistant's "how do we do this here?" question strictly from the office's approved protocols, with a citation. Use for questions about sterilization, scheduling, insurance, supplies, opening/closing, medical-history flags or urgent calls.
---

# Answer from the office protocols

1. Call `search_guidelines` with the question (top 3).
2. If the `note` field is not empty, follow it (it may say to refuse a diagnosis or that nothing matched).
3. Answer in 3 sentences or fewer using only the returned passages. Don't add outside knowledge.
4. End with `Source: <source file>` for each passage you used.
5. If no passage answers it: "I don't know. Please ask the dentist or office manager."
6. Ask "Did that help?" If the assistant answers, call `log_feedback`.
