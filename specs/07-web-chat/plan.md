# Plan: Customer web chat

## Files
- `web/` static HTML, CSS and JavaScript (or an explicitly approved alternative).
- `copilot/api.py` only for static hosting/origin integration if needed.
- UI/API contract checks that do not call a live model.

## Implementation order
1. Write checks for required controls, route payloads, source/ticket rendering and absence of embedded secrets.
2. Build login/logout and bearer-token handling against the backend contract.
3. Build message list, send state, typing indicator and error handling.
4. Add source and ticket rendering, own-ticket view, human handover and new-chat action.
5. Add responsive layout and verify at phone-sized dimensions.

## Security
- Store only the session token needed by the active browser session; clear it on logout.
- Never place API keys, customer records, Pinecone credentials or model credentials in web assets.
- Every customer-specific operation goes through authenticated backend endpoints.
