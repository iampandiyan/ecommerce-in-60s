# Study Guide: interview preparation notes

Every concept implemented in the project gets a short entry here, added in the same change as the code.

## Entry template

```text
### <Concept> - <Milestone>
- What: one line
- Why: the problem it solves, and why it was chosen over the alternative
- Where: path/to/code
- Test: the test that proves it
- Interview Q: likely question -> one-line answer
```

## Three examples from my project (shortened)

The file and test names below are from my application code, which is not part of this repository.

### Transactional outbox
- What: a service writes the event to an `outbox` table in the same database transaction as the business change; a relay publishes it to RabbitMQ afterwards.
- Why: "update the database, then publish" can crash between the two. The outbox gives at-least-once delivery.
- Where: `messaging/Outbox.java`, `OutboxRelay.java`
- Test: `MessagingTest.anEventNobodyIsListeningForStaysInTheOutboxInsteadOfBeingLost`
- Interview Q: What is the dual-write problem? -> Writing to two systems without a shared transaction, so a crash can leave them inconsistent.

### Content hash as idempotency key for embeddings
- What: each product's embedding text is hashed with the model and template details; a product is embedded again only when the hash changes.
- Why: embedding is the expensive step and events can repeat, so every run must be safe to repeat.
- Where: `ecom_embed/text.py`
- Test: `tests/test_text.py`
- Interview Q: How do you make a pipeline idempotent without a dedup table? -> Store a fingerprint of the input beside the output; the same fingerprint means do nothing.

### Graceful degradation: AI is an enhancement, never a dependency
- What: search tries hybrid, then keywords only, then PostgreSQL.
- Why: the AI part must be able to fail without taking search with it.
- Where: `QueryEmbedder.java`, `ProductSearchService.java`
- Test: `QueryEmbedderTest`, `ProductSearchServiceTiersTest`
- Interview Q: How do you add a model dependency to a critical path safely? -> A short timeout, a cool-down after failure, a cache, and a fallback defined up front.
