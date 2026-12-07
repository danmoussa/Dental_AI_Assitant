# Dataverse: where briefs and feedback live in production

Today `log_feedback` writes to a local file (`.data/feedback.jsonl`). In production, briefs and feedback belong in Dataverse: security roles, auditing, and free model-driven app screens for the office manager.

## Tables

### ChairSide Brief (`cs_brief`)

| Column | Type | Notes |
| --- | --- | --- |
| Brief ID (`cs_briefid`) | Text (primary name) | The 8-character id from `DentistBrief.id` |
| Situation (`cs_situation`) | Text, 500 | Already redacted |
| Needed (`cs_needed`) | Text, 250 | |
| Urgency (`cs_urgency`) | Choice: Now, Today, This week | |
| Chart number (`cs_chartnumber`) | Text, 20 | Never a name |
| Status (`cs_status`) | Choice: Draft, Sent, Answered | |
| Dentist reply (`cs_reply`) | Text, 500 | |
| Redactions (`cs_redactions`) | Text | e.g. "name, phone" (types only, never values) |
| Created by | Lookup (User) | Built in |

### ChairSide Feedback (`cs_feedback`)

| Column | Type | Notes |
| --- | --- | --- |
| Question (`cs_question`) | Text, 500 | Already redacted |
| Helpful (`cs_helpful`) | Yes/No | |
| Note (`cs_note`) | Text, 1000 | |
| Added to evals (`cs_addedtoevals`) | Yes/No | Ticked when the question goes into `evals/questions.jsonl` |

## Security roles

| Role | Brief | Feedback |
| --- | --- | --- |
| Dental Assistant | Create, read own | Create |
| Dentist | Read all, update reply | Read |
| Office Manager | Read all | Read all, update |

## How the MCP server would write to it (next step)

Use the Dataverse Web API with the container app's managed identity (add it as an **application user** in the Power Platform admin center, with a custom security role that can only create `cs_brief` and `cs_feedback` rows). Replace the file write in `log_feedback` with a POST to `https://<org>.crm.dynamics.com/api/data/v9.2/cs_feedbacks`.
