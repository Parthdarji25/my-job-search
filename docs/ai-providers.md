# AI providers

This page lists which AI models JobPilot may use, for which data, and how much is free. Checked against official docs on **2027-01-01**.

```mermaid
flowchart LR
  T[Agent asks for a task]:::api --> P{Personal data?}:::api
  P -->|yes| G[Groq]:::ext
  G -->|limit or error| C[Cloudflare]:::ext
  P -->|no, public job text| M[Gemini]:::ext
  M -->|limit or error| G
  C -->|limit or error| H[You do it by hand]:::web
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```

The diagram shows that personal data has no route to Gemini, including when another provider fails. The server refuses to start with a route that breaks this rule.

## Which model does what

Agents ask for a **task** and never name a model. The table is the file `apps/api/app/ai/models.yaml`.

| Task | Used for | First model | Backup 1 | Backup 2 | When nobody answers |
|---|---|---|---|---|---|
| `write` | Resume changes, letter, interview pack, better answer | Groq 120B | Cloudflare 120B | Groq Qwen (weaker) | You write it by hand |
| `explain` | Why a job fits, assistant, follow-up questions | Groq Qwen | Groq 120B | Cloudflare 20B (weaker) | The score without words, a plain answer |
| `classify` | Emails, what the assistant was asked, topics | Groq 20B | Cloudflare 20B | none | Keyword rules in code |
| `extract_public` | Missing details of public listings | Gemini Flash-Lite | Groq 20B | none | Rules in code |
| `extract_pasted` | The Add form from pasted text | Groq 20B | Cloudflare 20B | none | You fill in the form |
| vectors | Meaning of jobs and profiles | Cloudflare `bge-m3` | none | none | The score leaves this part out |

- "Using a backup model" is shown only for a weaker model, because its quality may differ.
- A provider is skipped for 5 minutes after 3 failures, and until the next day when its free amount is used up.
- All models must answer in a fixed JSON shape. Groq enforces the shape itself. Cloudflare's list of models with a JSON mode does not name these models, so the shape stands in the question and code checks the answer.
- `uv run python -m app.jobs.ai_status`, in the folder `apps/api`, shows what is left today.

## What each person gets

| Limit | Value | Setting |
|---|---|---|
| AI runs per day | 15. A run that no model answered is given back | `runs_per_user_per_day` |
| Tokens per call | 6,000, question and answer together | `call_tokens` |
| Same question again | Answered from the cache for 30 days, per person | `cache_days` |

With your own computer as the provider, set `OLLAMA_URL`. Then a local model answers first. This never works in production.

## Data policy

| Provider | May receive | Why | Source |
|---|---|---|---|
| Groq | Personal, public | The agreement lets Groq use inputs only to provide the service (sections 4.2 and 8.2). Inputs are not kept by default; up to 30 days for abuse or fault checks | [Agreement](https://console.groq.com/docs/legal/services-agreement), [Your data](https://console.groq.com/docs/your-data) |
| Cloudflare Workers AI | Personal, public | "Cloudflare does not use Customer Content processed by Workers AI to train AI models" and zero retention | [Data usage](https://developers.cloudflare.com/workers-ai/platform/data-usage/) |
| Gemini, unpaid | Public job text only | Google uses submitted content to improve its products and says not to submit personal information | [Terms](https://ai.google.dev/gemini-api/terms#unpaid-services) |

Groq's agreement does not use the words "no training". The limit to "provide the Cloud Services" is our reading of it. Turn on **Zero Data Retention** in Groq's Data Controls as an extra safeguard.

## Models and free limits

| Provider | Model | Requests/min | Requests/day | Tokens/min | Tokens/day | Status |
|---|---|---|---|---|---|---|
| Groq | `openai/gpt-oss-120b` | 10 | 100 | 8,000 | 200,000 | Production |
| Groq | `openai/gpt-oss-20b` | 10 | 100 | 8,000 | 200,000 | Production |
| Groq | `qwen/qwen3.8-27b` | 10 | 100 | 8,000 | 200,000 | **Preview**: may be withdrawn at short notice |
| Gemini | `gemini-3.5-flash-lite` | see your project | see your project | see your project | see your project | Stable |

Groq's table calls these Developer plan base limits. They match the free limits in the brief. Your own limits page is the authority.

Cloudflare gives 10,000 Neurons a day, shared by all models, resetting at 00:00 UTC. JobPilot keeps 3,000 for embeddings.

| Cloudflare model | Neurons per million input tokens | Neurons per million output tokens |
|---|---|---|
| `@cf/openai/gpt-oss-120b` | 31,818 | 68,182 |
| `@cf/openai/gpt-oss-20b` | 18,182 | 27,273 |
| `@cf/baai/bge-m3` | 1,073 (from $0.0118 at $0.011 per 1,000 Neurons) | none |

Source: [Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/), [Groq limits](https://console.groq.com/docs/rate-limits), [Groq models](https://console.groq.com/docs/models).

## What this means
- A 4,000-token request with a 1,500-token answer on Cloudflare's 120B model costs about 230 Neurons, so the 7,000 left for text allow about 30 a day.
- Qwen is a preview model, so its backup must always work. Every limit and model ID is configuration.
