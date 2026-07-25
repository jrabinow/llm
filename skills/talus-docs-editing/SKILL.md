---
name: talus-docs-editing
description: >
  Use when creating or editing documentation pages in the Talus/Jobox Confluence
  wiki via the Atlassian MCP tools. Covers the API workflow, HTML format
  constraints, page placement, diagram standards (PlantUML), and documentation
  quality principles specific to this environment.
---

# Talus Docs Editing

This skill is the *how* — the mechanics of getting a page into the Talus/Jobox wiki (API
workflow, HTML constraints, page placement, diagram upload). Before worrying about how to
proceed, capture the **substance and the form** — what to say and how to present it — by
reading the **`communicating-effectively`** skill.

## Environment constants

| Parameter | Value |
|---|---|
| Site | `taluspay.atlassian.net` |
| Cloud ID | `5b590499-eb76-4bc1-9138-f4f2db8a0787` |
| Main space | TEAM (`spaceId: 393220`) |
| Terraform repo | `olympus-mons` — source of truth for all AWS infrastructure |

---

## Confluence MCP workflow

### Tools (load via ToolSearch on demand)
- `mcp__atlassian__getConfluencePage` — fetch current body
- `mcp__atlassian__updateConfluencePage` — publish changes
- `mcp__atlassian__getConfluencePageInlineComments` — fetch reviewer comments
- `mcp__atlassian__searchConfluenceUsingCql` — find pages by title, space, or parent
- `mcp__atlassian__createConfluencePage` — create a new page

### Fetch → edit → publish cycle
1. **Always fetch first** with `contentFormat: "html"` — never write from memory or a prior turn
2. Apply all changes to the body string
3. Publish with `updateConfluencePage`; the response returns the new version number

### Addressing inline comments
- Fetch comments with `getConfluencePageInlineComments` before editing
- Each comment has `inlineOriginalSelection` — the text it was anchored to
- If that text no longer exists in the current body, the comment is **stale** — skip it
- Address all open comments in a single update pass, not one-at-a-time
- `data-annotation-id` spans in the fetched body must be preserved exactly or stripped
  entirely — never partially modified (breaks anchoring)

### Draft / NCS sync issue
If a user reports that clicking **Edit** shows old content after API updates, the
collaborative session (NCS) draft is out of sync with the published version.

**Fix:** call `updateConfluencePage` with `status: "draft"` and the current published
body. This overwrites the stale editor draft; the next Edit will open correct content.

### Finding the right parent for a new page
The TEAM space has 250+ pages — fetching the full space tree is not feasible (the
API returns 2M+ characters at 250-result limit). Instead:

1. Use CQL to find a nearby or parent page:
   ```
   mcp__atlassian__searchConfluenceUsingCql
     query: 'space = "TEAM" AND title = "<nearest known page title>"'
   ```
2. Read that page's `parentId`
3. Pass it as `parentId` when creating the new page

---

## HTML format constraints

These cause silent failures or 500 errors:

- **No `id` attributes on headings** — Confluence rejects them silently
- **No block elements inside panel divs** — tables, divs, or expands inside
  `<div data-type="panel-*">` cause 500 errors. Put tables as siblings after the
  panel, not nested inside it
- **No `data-card-appearance="inline"` on `<a>` tags** — causes 500 errors; use
  plain `<a href="...">`
- **External `<img src>` won't render** — images must be uploaded as page
  attachments; external URLs display as broken icons in published pages
- **Preserve `data-local-id`** on fetched nodes when re-publishing; omit on new nodes

### TOC macro (copy verbatim, replace the macroId UUID)
```html
<div data-type="extension"
     data-extension-key="toc"
     data-extension-type="com.atlassian.confluence.macro.core"
     data-layout="default"
     data-parameters="{&quot;macroParams&quot;:{&quot;style&quot;:{&quot;value&quot;:&quot;none&quot;}},&quot;macroMetadata&quot;:{&quot;macroId&quot;:{&quot;value&quot;:&quot;29a323f0-c186-4c95-a9aa-8e2ebdf8fc86&quot;},&quot;schemaVersion&quot;:{&quot;value&quot;:&quot;1&quot;},&quot;title&quot;:&quot;Table of Contents&quot;}}">
</div>
```

---

## Diagrams

Talus pages use **pre-rendered PNG diagrams** uploaded as page attachments, with the
PlantUML source (`.puml`) **attached *and* linked in a caption under the diagram** so it can
be re-edited later. There is no live PlantUML macro — the render step is manual.

### Embedding an uploaded attachment
```html
<figure data-type="media-single" data-layout="center"
        data-width="900" data-width-type="pixel">
  <div data-type="media"
       data-media-type="file"
       data-id="<attachment-uuid>"
       data-collection="contentId-<pageId>"
       data-width="1124"
       data-height="1135">filename.png</div>
</figure>
```

### Always link the source under the diagram
A diagram with no visible source is a dead end — the next editor can't find the `.puml` to
change it, so it rots or gets redrawn from scratch. Put a caption **directly under the figure**
linking the attached source:
```html
<p><em>Diagram source: <a href="https://<site>.atlassian.net/wiki/download/attachments/<pageId>/diagram.puml">diagram.puml</a> (attached). To update: edit the <code>.puml</code>, re-render with <code>plantuml</code>, and re-upload both files under the same names — the embed refreshes automatically.</em></p>
```
The `/wiki/download/attachments/<pageId>/<filename>` form is version-stable (survives re-uploads),
unlike the per-version `/rest/api/.../attachment/<attId>/download` link.

### PlantUML workflow
1. Write `.puml` source
2. Render: `plantuml diagram.puml` → produces `diagram.png`
3. Upload **both** the `.png` and the `.puml` — see **Uploading attachments** below (no dedicated MCP tool exists)
4. Embed the `.png` by filename (storage format) or by media UUID (see below)
5. **Link the `.puml` source in a caption under the embedded diagram** (see **Always link the source**)

### Uploading attachments (no dedicated MCP tool)

Verified 2026-07-03: the **Atlassian MCP has no attachment-upload tool.** Its write
surface is only page/comment create+update, which can *reference* an existing media
`data-id`/`attachmentId` but cannot create one. The Confluence REST API fully supports
upload (`POST /wiki/rest/api/content/<id>/child/attachment`) — it's the MCP server's
tool set that omits it, not an Atlassian restriction. **Use the `curl` + API-token route
(A). If the token has expired, ask the user to regenerate it first (default recovery); only
use the browser route (B) if the user expressly asks for it.**

**A. Direct `curl` with an Atlassian API token — preferred, no browser/MCP:**
```bash
# Basic auth = email:token; token must belong to a Confluence-licensed account
curl -u "$ATLASSIAN_EMAIL:$ATLASSIAN_API_TOKEN" \
  -H "X-Atlassian-Token: no-check" \
  -F "file=@diagram.png" \
  "https://taluspay.atlassian.net/wiki/rest/api/content/<pageId>/child/attachment"
```
The same Basic-auth `curl` can drive every Confluence REST call (page create/update,
search, etc.), replacing the Atlassian MCP entirely. Auth uses `ATLASSIAN_EMAIL` +
`ATLASSIAN_API_TOKEN`, which must belong to a **Confluence-licensed** account (a Jira-only
token gets 401 on Jira Basic / 403 "caller cannot access Confluence"). **On expiry (401/403),
ask the user to regenerate the API token at
`id.atlassian.com/manage-profile/security/api-tokens` (the agent can't do this itself)** —
not switch to the browser route.

**B. Browser MCP bridge — only when the user expressly requests it (convoluted; prefer A):**
For when the user has explicitly asked to use the live logged-in browser session instead of a
token. Do **not** try to serve the files over a localhost CORS server and `fetch` them — the
Confluence page's CSP blocks any cross-origin fetch (localhost/127.0.0.1 both fail). Instead
feed the file into the page with `browser_file_upload` and POST it **same-origin**:

1. Copy the files into a browser-allowed root — the browser MCP restricts file access to the
   repo dir / `.playwright-mcp/`; absolute paths elsewhere (e.g. `/tmp`, a scratchpad) are
   rejected with "outside allowed roots".
2. `browser_navigate` to any `*.atlassian.net` wiki page (uses the logged-in session).
3. Inject a file input, open its chooser, and set the files:
   ```js
   // browser_evaluate: inject a visible <input type=file>
   () => { const i=document.createElement('input'); i.type='file'; i.id='__up'; i.multiple=true;
     i.style.cssText='position:fixed;top:8px;left:8px;z-index:99999'; document.body.appendChild(i); }
   // browser_click  target: "#__up"                 -> opens the file chooser (modal state)
   // browser_file_upload  paths: ["<repo>/.playwright-mcp/diagram.png", ".../diagram.puml"]
   ```
4. POST the selected files same-origin (this fetch is allowed; a localhost one is not):
   ```js
   // browser_evaluate, on the page:
   async () => {
     const pageId='<pageId>'; const el=document.getElementById('__up'); const out=[];
     for (const f of el.files) {
       const fd=new FormData(); fd.append('file',f,f.name); fd.append('minorEdit','true');
       const r=await fetch('/wiki/rest/api/content/'+pageId+'/child/attachment',
         {method:'POST',headers:{'X-Atlassian-Token':'no-check'},body:fd,credentials:'include'});
       const j=await r.json(); out.push({name:f.name, fileId:j.results?.[0]?.extensions?.fileId});
     }
     el.remove(); return out;
   }
   ```
   `results[0].extensions.fileId` is the media UUID for the embed.

**Embedding:** via MCP `html` format use the `<figure data-type="media-single">` form shown
above (`data-id` = the `fileId`, `data-collection` = `contentId-<pageId>`). The storage-format
`<ac:image><ri:attachment ri:filename="diagram.png"/></ac:image>` (filename, no UUID) is only
available over the v1 REST API (curl or a same-origin browser PUT), not MCP `html`.

**Updating an existing diagram:** re-upload the **same filename**, but with **`PUT`** to
`/child/attachment` — a `POST` to an already-existing filename returns **400**; `PUT` matches
by filename and adds a new version. Confluence bumps the attachment version and the embedded
media **auto-updates on the page with no body edit** — even though the per-version `fileId`
changes, the embed resolves by attachment. So only the first embed needs a `fileId`; later
refreshes are upload-only (copy the new file into the allowed root, re-run the
inject → click → `file_upload` steps, then `PUT`). Verify by reloading and checking the
rendered `<img>` picked up the new dimensions.

### Sequence diagram example (from Redash page)
The Redash page (`/wiki/spaces/TEAM/pages/1321041927/Redash`) is a reference for
the full pattern: PlantUML-generated flow diagram uploaded as `redash_flow.png`,
with the `.puml` source stored as a sibling attachment.

### Fallback: official vendor diagrams
For AWS architecture diagrams, AWS publishes PNGs at
`https://docs.aws.amazon.com/<service>/latest/<service>/images/`. These can be
embedded as external URLs **only after verifying they render** — test in a browser
first. If they don't render (Confluence CSP blocks them), download and upload as
an attachment instead.

---

## Documentation quality standards

### Never document static state
Do not include values that change in real time and won't be maintained in the wiki:
- Tunnel Up/Down status, connection "Available" status
- Task counts, replica counts, "currently X" claims

If you write it, someone will eventually read a stale value and act on it.

### Verify before documenting
- Confirm AWS resources exist and are operational via CLI before adding their IDs to a page
- Do not assume a resource exists because it's in Terraform — it may not have been applied
- Cross-check IDs against `aws` CLI output, not prior wiki versions or memory

```bash
# Example: confirm a VPN connection exists
aws ec2 describe-vpn-connections --region us-west-2 \
  --query 'VpnConnections[].{Id:VpnConnectionId,Name:Tags[?Key==`Name`]|[0].Value,State:State}'
```

### Source of truth: the live AWS environment
What exists and how it is configured is authoritative in the **live AWS environment** —
verify via the AWS console or the `aws` CLI. Terraform (`olympus-mons`) provisions much
of the infrastructure and is where changes are made to what it manages; the running
environment remains the record of what is.

When documenting infrastructure:
- Verify resource IDs and config against the `aws` CLI or console.
- Where a change should flow through Terraform, note it as process ("changes go through
  `olympus-mons`").
- Follow the general rule `methodology/encode-intent.md`: capture the durable design and
  reasoning; reference the CLI/console for live values (IDs, addresses, counts) rather
  than transcribing them into the page.

### Console deep links
AWS console deep links break unpredictably (blank page, changed hash format, regional
routing). Rules:
- Test every console link in a browser before publishing
- For resources with unreliable links (e.g. Route53 Resolver endpoints), use the CLI
  command instead:
  ```bash
  aws route53resolver list-resolver-endpoints --region us-west-2
  ```
- VPC resource link patterns that have proven reliable:
  - `https://us-west-2.console.aws.amazon.com/vpc/home#VpnConnections:VpnConnectionId=<id>`
  - `https://us-west-2.console.aws.amazon.com/vpc/home#VpnGateways:VpnGatewayId=<id>`
  - `https://us-west-2.console.aws.amazon.com/vpc/home#CustomerGateways:CustomerGatewayId=<id>`

### AWS terminology
Preserve AWS's official terminology in parameter/row names; add explanatory prose
rather than renaming to something more intuitive:
- **Customer Gateway** = on-prem device ("customer" = the AWS account holder's side)
- **Local CIDR** = on-prem network (in VPN traffic selector context)
- **Remote CIDR** = AWS network (in VPN traffic selector context)
- **Virtual Private Gateway (VGW)** = AWS-managed tunnel endpoint attached to the VPC
