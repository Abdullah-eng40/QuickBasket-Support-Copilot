# Spec: Customer web chat

Status: Draft
Rules: W1 to W8. Feature 7 in the Phase 2 client brief.

## Goal
Provide a phone-friendly website chat that authenticates through the backend and displays assistant replies, citations, tickets, and the customer's own ticket list.

## Acceptance criteria
| ID | Given | When | Then |
|---|---|---|---|
| W1 | visitor opens page | login form is shown | customer ID and last four phone digits are requested; failed login has a clear message |
| W2 | customer sends a message | backend is processing | conversation shows user message; send is disabled and typing indicator is visible until response/error |
| W3 | assistant response has sources | rendered | sources appear beneath the answer |
| W4 | response includes ticket | rendered | ticket number and status are visible |
| W5 | customer opens My tickets | data loads | only that customer's ticket status and staff reply are shown |
| W6 | customer chooses Talk to a person | action runs | backend receives a handover request with `asked_for_human` behavior |
| W7a | customer chooses New chat | action runs | a fresh chat ID is created with no prior conversation context |
| W7b | customer logs out | action runs | local session token is forgotten and login screen is restored |
| W8a | built web assets are inspected | secrets are searched | no API keys or backend secrets are present |
| W8b | website is used on a narrow viewport | layout renders | controls and conversation remain usable on phone-sized screens |
| W8c | web app calls backend | request is sent | browser requests go only to configured backend and honor backend CORS |

## Dependencies
Requires Feature 5 backend and Feature 6 customer ticket behavior. Prefer plain HTML/CSS/JS unless the project later approves a framework dependency.

## Not included
Streaming, staff UI, deployment, or any browser-to-model/vector/database connection.
