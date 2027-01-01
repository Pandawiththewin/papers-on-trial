# Settling two readings

In the pilot every paper is read twice, by two readers that never see each other's work (reader a and reader b, two different models). This page says how their two readings become the one set of files that the coder and the checks use. It is part of the method, so it is public.

## The steps

1. **Compare.** The command `python -m pot compare-readings cases/<paper id>` lays the two readings side by side and writes `agreement.yaml`: every field of `spec.yaml` that the engine acts on (universe, sample, sign, sort, weights, months), the number of rules and of open points, and every number in `targets.yaml` (in both readings with the same value, in both with different values, in one only).
2. **Decide.** The lead, which is the session that runs the project and is neither of the two readers, decides every difference in writing and with a reason. This happens before any code exists and before any result exists. The lead has not read the paper, so it chooses between the readers' texts by the readers' own rule: the reading closest to the paper's words, and where the words do not decide, the simplest one, never the one expected to earn more. Where neither text settles a point, the question goes back to a reader with the page number. The lead does not write a rule from what it remembers of the paper.
3. **Look up what is a fact about the data.** A difference that turns on what a data file held at the time (which exchanges, which kinds of share) is not decided by either reading. It is settled from the data provider's own documentation. Until that is found, the choice is marked as open in `decisions.md` and the other reading is declared as a check to run beside the main one.
4. **Write.** One of the two readers writes the settled `spec.yaml`, `targets.yaml` and `decisions.md` from the decisions, and reads the paper again where a decision asks for it. Both original readings are kept unchanged in `readings/a/` and `readings/b/`.
5. **Merge in two parts.** The settled `spec.yaml` goes to the main branch first. The paper's numbers (`targets.yaml`), `decisions.md` and both readings follow only after the coder's `signal.py` is merged, so the coder's checkout never holds what the paper found.

## What agreement shows, and what it does not

Two readers can agree and both be wrong. They are models of the same family, and both have very likely met a famous paper before, so they share what they remember of it. Agreement between them is evidence that the paper's text is not ambiguous. It is not evidence that the reading is right. That is why the breaker reads the rules against the paper a third time, and why the rebuilt strategy is compared with the numbers the paper itself reports.

## After the pilot

Whether each of the other ninety papers is read twice is decided after the pilot, from how often two readings differed in a way that would have changed the portfolio. The decision and its reason are recorded in the design before those papers are read.
