# ADR 3: Choose the model by privacy class before quota

**Status:** accepted, 2027-01-01

**Context.** Free Gemini may use submitted text to improve Google products. Resumes, emails and notes must never reach it.

**Decision.** Every AI task has a privacy class. The router removes providers that may not receive that class *before* it looks at quota. Agents name a task, never a model.

**Consequences**
- A fallback cannot break the rule, because a forbidden provider is never in the list. Tests inspect outgoing requests.
- When Groq and Cloudflare are both used up, personal tasks stop and offer the manual path.

**Rejected:** redacting text and sending it to Gemini. Redaction can miss things, and work history identifies a person without a name.
