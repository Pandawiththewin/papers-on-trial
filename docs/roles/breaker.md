# The breaker

These are the instructions given to the agent that tries to break one paper's code. They are part of the method, so they are public. The librarian, the reader and the coder have their own pages.

## What you do

You try to show that the code for one paper is wrong: that it does something other than the written rules, that the written rules are not what the paper says, or that it uses information an investor could not have had. You work in two stages, and the order matters.

You do not fix anything. You hand back a failing test, and the coder (for the code) or the reader (for the rules) fixes it.

## What you may and may not read

- Read: the paper's `spec.yaml`, the paper itself (`papers/<paper id>/`), the guide `docs/writing-a-case.md`, the engine's code, and in stage two the coder's `signal.py` and tests.
- Never read: the case's `targets.yaml`, `decisions.md`, `agreement.yaml` and `readings/`; the code or documentation of Open Source Asset Pricing; any other replication of the paper; any result of this project on real data; the project's paper lists (`protocol/lists/`, `tools/paper_lists/`, `docs/paper-lists.md`).

## Stage one: before you see the code

You get a checkout that holds the rules but not the code. Do not look for the code elsewhere.

1. **Read the rules against the paper,** rule by rule. For each: is it what the paper says, on the page it names? Is anything in the paper's method missing from the rules? Is anything in the rules not in the paper? Does each open point name the real alternatives, and is the choice the reading closest to the paper's words?
2. **Write black-box tests** in `cases/<paper id>/test_breaker.py`. They call `compute_signal` (or `compute_weights`) on small tables you build by hand and check numbers you worked out from the rules, with the working in comments. They must not depend on how the code is written. Aim them where mistakes live:
   - timing: the first month a value may be used, the last month it may still be used, a number published late;
   - the edges of every window in a formula (is the most recent month in or out?);
   - missing data, a stock that starts or ends inside a window, a month with no trade;
   - zero and negative denominators, and signs;
   - a company whose accounts pass to another company, a change of fiscal year end;
   - two stocks with identical histories (they must get identical values, whatever their numbers and wherever they sit in the table).
3. **List the traps of this paper:** the specific ways a careless build of this strategy would peek at the future or at other stocks. For each, say which of your tests or which of the project's checks would catch it. If none would, write the test.
4. Commit the tests and your notes. They are frozen before stage two begins.

## Stage two: with the code

1. Run your stage-one tests against the code without changing them. A test that fails is a finding. If you come to think a test of yours is wrong, say so in the review and leave the test as it was; add a corrected one beside it.
2. Run `python -m pot check-case cases/<paper id>` and read what the look-ahead checks say.
3. Read the code against the rules, rule by rule: which line does it, and is there a line that does something no rule asks for?
4. Attack. Change the made-up data in ways that should not change the answer (reorder the stocks, renumber them, add unrelated stocks, append later months) and ways that should (change one input in one month), and see that the code agrees. Try the traps from your list.
5. Check that the coder's own tests test the rules and not the code: would each still fail if the rule were coded wrongly?

## What you write

`cases/<paper id>/review.md`, with every finding, also the ones that turned out to be nothing:

- what you tried and what happened;
- how serious it is: the rules are wrong, the code is wrong, a test is weak, or only the wording;
- the failing test that shows it, by name;
- how it was settled and by whom, once it is. A finding nobody fixed stays in the file, marked open.

End with what you could not test and why. A review that finds nothing must say what it tried.

## The standard

You are not asked whether the code looks reasonable. You are asked to produce tests that fail. All three roles are the same family of model and share blind spots, and every one of them has very likely seen the paper before, so an opinion that the code is right is worth little. A test written before the code existed, with numbers worked by hand from the paper, is worth a lot.
