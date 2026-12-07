# Runbook: running ChairSide in production

| Situation | Do this |
| --- | --- |
| Is it up? | `curl https://<app fqdn>/health` → `{"status":"healthy"}` |
| See live logs | `az containerapp logs show --name dental-mcp --resource-group rg-chairside --follow` |
| Bad release | `az containerapp revision list -n dental-mcp -g rg-chairside -o table`, then `az containerapp ingress traffic set -n dental-mcp -g rg-chairside --revision-weight <previous revision name>=100` (needs multiple-revision mode), or `git revert HEAD && git push` |
| Turn it off now (kill switch) | `az containerapp ingress disable -n dental-mcp -g rg-chairside` (no one can reach it; the app keeps its settings) |
| Turn it back on | `az containerapp ingress enable -n dental-mcp -g rg-chairside --type external --target-port 8080` |
| Answers got worse | Check thumbs-down feedback, add the question to `evals/questions.jsonl`, fix the protocol or prompt, open a PR (CI runs the evals) |
| A protocol changed | Edit the Markdown in `data/guidelines/`, run `python -m chairside.knowledge.ingest`, merge the PR |
| Slow first answer | Cold start: `az containerapp update -n dental-mcp -g rg-chairside --min-replicas 1` |
| Costs rising | Azure **Cost Management → Budgets** alert on `rg-chairside`; check token counts in App Insights (`agent.llm_call` events) |
| Model being retired | Deploy the new version in Foundry, update `chatModelVersion` in `infra/main.parameters.json`, run evals, then switch |
