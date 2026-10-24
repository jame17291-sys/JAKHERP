# JAKH AI Connections (MCP)

Independent LGPL-3 Community addon. A read-only Model Context Protocol endpoint at
`/jakh/mcp` with OAuth 2.1 sign-in, so AI apps (Claude, ChatGPT, Claude Code and others)
read JAKH ERP as the signed-in person. Full description, client set-up, the JAKH CRM
subscription contract and release notes: `docs/MCP.md`.

- `access.py`: who may connect (active subscription reported by JAKH CRM; on the demo,
  leads with valid demo access; the Settings switch), signed client registrations, tokens.
- `controllers/oauth.py`: discovery metadata, registration, consent, token, revocation.
- `controllers/mcp.py`: the MCP endpoint (JSON-RPC over HTTP, no event stream).
- `controllers/subscription.py`: JAKH CRM's subscription report.
- `models/tools.py`: the read-only tools, as the person, through the normal ORM.
- `models/grant.py`: one connection per person and app; only token hashes are stored.

Nothing here creates, changes, approves, posts, pays or deletes business records.
