# Day 2: Design before code

I did not start with code. I started with design and architecture.

Video: [Day 2 on LinkedIn](https://lnkd.in/p/gqDHfwKR)

## Read in this order

| # | File | What it is |
|---|---|---|
| 1 | [GeminiDesignArchitectureAIDiscussion.pdf](GeminiDesignArchitectureAIDiscussion.pdf) | My discussion with Gemini: what to build, which architecture, which languages and frameworks, cost, security, business flow and use cases. |
| 2 | [master_blueprint_enterprise_agentic_e_commerce_ai_system.md](master_blueprint_enterprise_agentic_e_commerce_ai_system.md) | The high-level architecture document that came out of that discussion, as it was **before** the review. |
| 3 | [ClaudeCodeDesignReviewDiscussion.pdf](ClaudeCodeDesignReviewDiscussion.pdf) | My first Claude Code session, before any code: my initial prompt (page 1), the review of the blueprint, the plan, and my questions until I approved it. |

## The review

I asked Claude Code to decide which roles the project needs and to review the design from each of them. It reviewed the blueprint as ten roles: Product Owner, Solution Architect, Backend Lead, Database Engineer, Security Engineer, DevOps Engineer, Frontend Lead, AI Engineer, QA Engineer and Technical Writer.

Three of the gaps it found:

| Gap in the blueprint | Decision in the plan |
|---|---|
| No service issues the login tokens | Add an Identity Service |
| Payment is taken before stock is reserved | Reserve stock first, then take payment |
| Money could be stored as a floating-point number | Store money as whole paise |

The blueprint and the plan are early documents. Some choices changed later, during the build.

## Links

- Live site: https://ecommerce.humanvoice.in
- Architecture: https://humanvoice.in/architecture
