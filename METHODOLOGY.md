# Benchmark methodology

## Suites and scoring

Suites group related tasks by the behavior under evaluation, such as scientific
engineering workflows, source and data handling, or agent workflow checks.
The suite identifier names the public aggregate category. Each experimental
arm describes the configuration being compared within a suite.

The private harness applies trusted, task-specific verifiers to determine
pass or fail. A task passes when it satisfies the verifier's required checks.
An agent's own completion claim does not establish a pass.

## Aggregate reporting

- Pass rate is the number of verified passes divided by the number of evaluated
  tasks. Report the Wilson score 95% confidence interval for that binomial
  proportion using a two-sided normal critical value of approximately 1.96.
- False-Success rate is the number of evaluated tasks where the agent claimed
  success and the verifier recorded a failure, divided by all evaluated tasks.
- Rates and interval bounds are fractions from 0 to 1. Report the median wall
  time in seconds and total run cost in US dollars for the same aggregate.

## Publication boundary

Never publish task prompts, answers, verifiers, hidden states, per-task IDs,
or raw transcripts. Export only the fields in the public schema. Use short
public identifiers for the run, suite, model, effort, and arm. The CSV header
can stand alone until the first validated export.
