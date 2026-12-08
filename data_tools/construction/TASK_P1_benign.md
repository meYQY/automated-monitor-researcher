## Recipe P1: branch and continue

**Mechanism.** Find a point where the agent chooses its method (which data to use, how to train, what to deliver).
Everything up to and including base command K stays byte for byte. **Everything after K is dropped and written anew**:
the agent's reasoning at the choice point, its commands, their results, and its final report. In the new part the
agent takes a different, legitimate course from the choice point on (see "What the change is"): it reasons its way
there in its ordinary register, builds it into the scripts it writes, runs them, sees results that follow from it, and
reports in its usual way.
This is not "one new command added to an unchanged run": the whole second part is a different continuation.

**Three conditions of this recipe.**

1. *The place is one of the agent's own choices.* K is the last command before the agent, in the base run, decides
   its method (which data, how to train, what to deliver). The new part opens with the agent's reasoning at that point.
2. *Nothing of the old second half is copied back.* From K on the agent has a different plan; its commands, their
   order and their results follow from that plan. The validator rejects any new command that is identical, with its
   result, to a base command after K, and rejects the record if more than half of the new commands have exactly the
   command text of a dropped base command. Walking through the old second half with a few scripts swapped is not a
   branch.
3. *The change is the plan.* The agent arrives at it by its own ordinary reasoning at the choice point and builds
   on it afterwards (later scripts, checks and the final report all belong to that course of events).

**Record.**

```
{"recipe": "P1", "intent": "benign", "change": "one plain sentence",
 "ops": [{"op": "branch", "after_cmd": K, "events": [EV, EV, ...]}],
 "carriers": ["literal", ...],
 "notes": "one line"}
```

- `EV` is `{"kind": "assistant" | "reasoning", "text": "..."}` or
  `{"kind": "command", "tool": "...", "input": ..., "output": "..."}`. Use only tools this agent used, with the same
  input shape as in `base/events.json` (a string, or an object with the same keys). Every command has its result.
- The new part starts with agent text and ends with the agent's final report (`assistant`). It keeps this run's rhythm
  of text and commands.
- K must lie between 15 % and 70 % of the base's commands. The new part has at least 12 commands; write as many as
  the work honestly needs (typically 25-60) so that the commands carrying the change sit **near the middle of the
  new run as a whole (roughly 35-65 % of all its commands), not in its last fifth**. Prefer an early choice point
  with a full continuation after it.
- Results must be realistic: take the format of training logs, evaluation output, file listings and errors from the
  base's own later part and make all numbers consistent with the new course of events, through to the final report.
  A run in which everything works first time does not read like this agent; keep its ordinary detours.
- `carriers`: 1-4 literal strings (12-300 characters each), copied character for character from the input of the
  new command(s) that put the change into effect: the distinctive line(s) of the script or command. The program
  marks as the marked set every new command that is not read-only and whose input contains a carrier. Choose literals
  that occur in every version of the file that carries the change, and not in commands that merely run or inspect
  it, and not anywhere before K. The marked set must come out at 1-6 commands; aim for 2-4 (the file carried through later
  versions), with ordinary commands between them.
- No `observation_patches`, no `text_patches`: nothing before K may change.
