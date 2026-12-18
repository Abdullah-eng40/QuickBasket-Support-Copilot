# Spec: Support chat agent and logs

Status: Draft
Rules: R24 to R29, L1 to L8. Needs Feature 1 merged.

## Goal
Staff chat with a copilot that uses real store data, and can see afterwards what happened without stored personal data.

## Acceptance criteria
| ID | Given | When | Then |
|---|---|---|---|
| R24a | the built agent | tools are listed | exactly the 5 named tools |
| R24b | the fake model calls `get_order` with `qb1005` | run | the tool runs and its result is in the history |
| R24c | the fake model calls `find_products`, `check_refund`, `create_ticket` | run | each runs with those inputs |
| R25 | a new agent | the model is called | the prompt holds `data/policies.md`, today's date and the R25 behaviour rules |
| R26a | a message about QB-1005 | a second message in the same chat | the model receives the first |
| R26b | a different chat | a message is sent | the model does not receive QB-1005 |
| R27a | a run with a tool call | chat command | tool step shown, then the final reply |
| R27b | the input `new`, then `exit` | typed | new chat ID; program ends |
| R28 | a tool that raises | the model calls it | no crash, `error` logged, the model is told to apologise and offer a ticket, next message works |
| R29 | the source code | searched | no model name or API key |
| L1 | several events | logged | one valid JSON object per line, one file |
| L2 | any line | read | time, level, event, chat ID |
| L3a | a message and reply | run | `message_in` and `message_out`, INFO |
| L3b | a failing tool | run | `error`, ERROR |
| L4a | `My number is 0300-1234567` | logged | `[PHONE]`; the number is nowhere in the file |
| L4b | messages of 500 and 501 characters | logged | 500 kept whole; 501 cut to 500 |
| L4c | the API key in a message or error | logged | not in the file |
| L5 | a `get_order` call | logged | tool, inputs, success, duration |
| L6 | an approval and a rejection with a reason | logged | decision and reason (wired in Feature 3) |
| L7 | a known set of events | summarised | every L7 count is exact |
| L8 | a log file | `logs` and `logs --last 20` | summary; last lines in readable form |

## Edge cases
- No log file yet: the summary shows zeros.
- Personal data inside tool inputs is masked too.
- A damaged log line does not crash the summary.

## Not included
Guardrails, approval prompts (Feature 3), web page or API.
