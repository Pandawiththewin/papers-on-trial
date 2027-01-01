# Settling two readings

## Version 1: one reader, and the breaker as the second reading

Since 2027-01-01 version 1 of the project covers the 15 whole-market papers only, with a deadline of two weeks. The deadline forces a leaner way of reading. This part holds for those 15 papers. The steps further down were written for papers with two readers and do not apply to them.

1. **One reader** reads the paper and writes `spec.yaml`, `targets.yaml` and `decisions.md`.
2. **The breaker's first stage is the second reading.** Before any code exists, the breaker holds the rules against the paper, rule by rule (`docs/roles/breaker.md`, stage one).
3. **The lead settles the breaker's findings in writing,** each with its reason, before the coder starts. The lead goes by the rule below: the reading closest to the paper's words, then the simplest one, never the one expected to earn more.
4. **Three different models** do the reading, the code and the attack, where usage allows: Opus 5.6 reads, Sonnet 5.6 codes, Fable 5.2 attacks. When the week's Fable is used up, the breaker is Opus 5.6 in a fresh context: a new session that has seen nothing of the reader's work but the rules.
5. **Each case records which model did which step,** in its `decisions.md` under the heading "Who did what". A case where the reader and the breaker were the same model says so there.

**This is weaker than two independent readings.** The breaker sees the first reader's rules before it has formed a reading of its own, so a mistake that looks reasonable is easier to miss. Nobody can measure how often two readers would have agreed. All three models are of one family and have very likely met these papers before.

## With two readers

In the pilot every paper is read twice, by two readers that never see each other's work (reader a and reader b, two different models). This page says how their two readings become the one set of files that the coder and the checks use. It is part of the method, so it is public.

### The steps

1. **Compare.** The command `python -m pot compare-readings cases/<paper id>` lays the two readings side by side and writes `agreement.yaml`: every field of `spec.yaml` that the engine acts on (universe, sample, sign, sort, weights, months), the number of rules and of open points, and every number in `targets.yaml` (in both readings with the same value, in both with different values, in one only).
2. **Decide.** The lead, which is the session that runs the project and is neither of the two readers, decides every difference in writing and with a reason. This happens before any code exists and before any result exists. The lead has not read the paper, so it chooses between the readers' texts by the readers' own rule: the reading closest to the paper's words, and where the words do not decide, the simplest one, never the one expected to earn more. Where neither text settles a point, the question goes back to a reader with the page number. The lead does not write a rule from what it remembers of the paper.
3. **Look up what is a fact about the data.** A difference that turns on what a data file held at the time (which exchanges, which kinds of share) is not decided by either reading. It is settled from the data provider's own documentation. Until that is found, the choice is marked as open in `decisions.md` and the other reading is declared as a check to run beside the main one.
4. **Write.** One of the two readers writes the settled `spec.yaml`, `targets.yaml` and `decisions.md` from the decisions, and reads the paper again where a decision asks for it. Both original readings are kept unchanged in `readings/a/` and `readings/b/`.
5. **Merge in two parts.** The settled `spec.yaml` goes to the main branch first. The paper's numbers (`targets.yaml`), `decisions.md` and both readings follow only after the coder's `signal.py` is merged, so the coder's checkout never holds what the paper found.

### What agreement shows, and what it does not

Two readers can agree and both be wrong. They are models of the same family, and both have very likely met a famous paper before, so they share what they remember of it. Agreement between them is evidence that the paper's text is not ambiguous. It is not evidence that the reading is right. That is why the breaker reads the rules against the paper a third time, and why the rebuilt strategy is compared with the numbers the paper itself reports.

### After the pilot

This concerns the stock papers, which are not part of version 1. Whether each of the other ninety papers is read twice is decided after the pilot, from how often two readings differed in a way that would have changed the portfolio. The decision and its reason are recorded in the design before those papers are read.
