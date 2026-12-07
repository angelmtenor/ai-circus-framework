# 13 — A small data platform - Concepts

Source: AI Open Training, module 13-data-platform (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/README.md

After building gold, the pipeline compares each customer's features with the last published run
and sends a `customer.updated` event for each one that changed. The key is the customer id, so
all events of one customer stay in order. The value carries the features (never the label: it is
only known later, and a model must not see it).

[`scorer.py`](https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/13-data-platform/lab/src/crm_platform/scorer.py) consumes them as the consumer group `scorer`: it
asks the prediction service for that one customer and stores the score. Two guarantees make this
robust, and both are worth remembering:

- **At least once.** The scorer commits its position in the stream only after the score is
  stored. If it crashes in between, it reads the event again. Scoring twice is harmless, because
  it overwrites the same document. That makes the operation **idempotent**.
- **The stream is a buffer.** If prediction is down, the scorer waits and retries. The events
  wait in Redpanda (you will see the **lag** grow), and nothing is lost.

The pipeline itself sends events *before* it moves the pointer. If sending fails, the run is
retried and the events are sent again: at least once, end to end.

### Batch or streaming?

| | Nightly batch: score all 789 | Events: score what changed |
|---|---|---|
| Freshness | up to a day | seconds after the data lands |
| Work per day | 789 predictions | 12 on a normal day here |
| Moving parts | a job | a broker, a consumer, offsets, lag |
| Good for | reports, training, anything that needs a full, consistent snapshot | alerts, user-facing scores, anything someone acts on now |

Most platforms use both. Here the first run of all is a full load (789 events), and every day
after that is incremental.

### Lineage and the registry

Every run writes `runs/<date>/_run.json`: the input keys with their row counts and SHA-256
checksums, the outputs, each check of the gate, the code version and the outcome. That record
answers "where did this number come from?" months later.

Retraining reads the **published** gold only, so every model learns from data that passed the
gate. The MLflow run records which lake run it came from (`data.run`), and the **registry** keeps
every version of `churn-model`. A new version takes the `champion` alias only if it is at least as
good as the current champion. Otherwise it stays registered as a challenger. Serving the champion
is the next step: a challenge here, a pipeline in module 15.
