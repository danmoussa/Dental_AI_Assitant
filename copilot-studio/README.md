# Copilot Studio: put ChairSide inside Teams

Goal: dental assistants chat with a Copilot Studio agent in Teams, and that agent uses the **same** ChairSide MCP tools. No code changes; Copilot Studio is just another MCP client.

Copilot Studio lives in the Power Platform, not the Azure portal: **copilotstudio.microsoft.com**. Menu names move occasionally; if one is missing, use the search box in Copilot Studio.

## Steps

1. Deploy the MCP server first (`docs/deploy.md`) and copy its URL: `https://<app fqdn>/mcp`.
2. In Copilot Studio, pick your environment (top right), then **Create → New agent**. Name it `ChairSide`.
3. Paste the instructions below into the agent's **Instructions**.
4. Go to **Tools → Add a tool → New tool → Model Context Protocol**.
   - **Server name:** ChairSide
   - **Server description:** Office protocols search and dentist briefs for dental assistants.
   - **Server URL:** your `/mcp` URL
   - **Authentication:** None while testing with sample data; **OAuth 2.0** with the `chairside-mcp-auth` app registration once Entra sign-in is on (docs/deploy.md step 5).
5. Create the connection and add the tool to the agent. The five ChairSide tools appear.
6. Test in the **Test your agent** pane: "When do we reorder gloves?"
7. **Channels → Microsoft Teams → Turn on Teams**, then publish.

## Agent instructions (paste as is)

```text
You are ChairSide, a helper for dental assistants.
For office questions, use the ChairSide search_guidelines tool and answer only from its passages,
in 3 sentences or fewer, ending with "Source: <file>". If nothing matches, say you don't know
and suggest asking the dentist or office manager.
When the assistant needs a decision from the dentist, use create_dentist_brief, show the brief,
and ask "Send it?". Only after they say yes, use send_brief_to_dentist with confirm set to true.
Never diagnose or recommend treatment, medicines or doses. Never include a patient's name,
phone number, email or date of birth; use the chart number.
```

## Governance (Power Platform admin)

- Build in a **Dev** environment, move to **Test/Prod** as a managed solution.
- Apply a **DLP policy** that allows only the ChairSide MCP connector and Teams for this agent.
- Turn on Copilot Studio analytics and review thumbs-down answers weekly (feed them into `evals/questions.jsonl`).
