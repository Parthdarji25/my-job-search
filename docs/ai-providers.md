# AI providers

This page lists which AI models JobPilot may use, for which data, and how much is free. Checked against official docs on **2027-01-01**.

```mermaid
flowchart LR
  T[Agent asks for a task] --> P{Personal data?}
  P -->|yes| G[Groq]
  G -->|limit or error| C[Cloudflare]
  P -->|no, public job text| M[Gemini]
  M -->|limit or error| G
  C -->|limit or error| H[Manual path]
```

The diagram shows that personal data has no route to Gemini, including when another provider fails.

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
