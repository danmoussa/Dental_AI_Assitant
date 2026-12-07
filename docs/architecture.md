# Architecture

GitHub draws the diagrams below automatically (Mermaid).

## The pieces

```mermaid
flowchart LR
    subgraph People
        A[Dental assistant<br/>Teams / tablet]
        D[Dentist<br/>Teams]
    end
    subgraph Clients["AI clients (any MCP client)"]
        CS[Copilot Studio agent]
        CL[Claude / Claude Code]
        VS[VS Code Copilot]
        AG[ChairSide agents<br/>Azure OpenAI / Claude SDK]
    end
    subgraph ACA["Azure Container Apps"]
        MCP[ChairSide MCP server<br/>/mcp  /health]
    end
    subgraph Azure["Azure services (managed identity, no keys)"]
        S[(Azure AI Search<br/>guidelines index)]
        O[Azure OpenAI<br/>chat + embeddings]
        L[App Insights / Log Analytics]
        DV[(Dataverse<br/>briefs, feedback)]
    end
    A --> CS & AG
    CS & CL & VS & AG -->|MCP over HTTPS + Entra ID| MCP
    AG --> O
    MCP --> S
    MCP -->|send brief after confirm| D
    MCP --> L
    MCP -.next step.-> DV
```

## One question, start to finish

```mermaid
sequenceDiagram
    participant A as Assistant
    participant G as Agent
    participant L as LLM (Azure OpenAI)
    participant M as MCP server
    participant S as AI Search
    participant D as Dentist
    A->>G: 1. question
    G->>L: 2. question + system prompt + tool list
    L-->>G: 3. call search_guidelines
    G->>M: 4. search_guidelines(query)
    M->>S: 5. hybrid search
    S-->>M: 6. top passages
    M-->>G: 7. passages + file names
    G->>L: 8. here are the results
    L-->>G: 9. cited answer
    G-->>A: 10. answer + source
    A->>G: 11. need the dentist's OK
    G->>M: 12. create_dentist_brief, then send_brief_to_dentist(confirm=true)
    M->>D: 13. Teams card
    D-->>A: 14. approve / question
```

## Design decisions (and the alternative we didn't pick)

| Decision | Why | Alternative |
| --- | --- | --- |
| MCP server as the core | Write tools once; every AI client can use them under the same rules | Separate plugins per client (duplicated logic and security) |
| RAG, not fine-tuning | Answers cite sources; updating a document updates the bot | Fine-tuning: costly, stale, can't cite |
| Store behind an interface | Local BM25 for tests/CI, Azure AI Search in production | Hard-wire Azure (tests need the cloud) |
| Guardrails in code | Prompts can be bypassed; code can't | Prompt-only rules |
| Human confirms before sending | Clinical context: a person stays accountable | Fully automatic sending |
| Stateless HTTP MCP | Azure can run several copies behind one URL | Sessions pinned to one server |
| Managed identity + RBAC | No keys to leak or rotate | API keys in environment variables |
| Container Apps | Serverless containers, HTTPS, revisions, scale to zero | AKS (more to run), App Service (fine too) |
