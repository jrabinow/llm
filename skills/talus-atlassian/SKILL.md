---
name: talus-atlassian
description: >
  Reading or writing Confluence pages and Jira issues on taluspay.atlassian.net
  or the legacy Jobox site joboxai.atlassian.net (curl-only — the MCP has no
  access; credentials and endpoints inside). Covers the write paths that work,
  format constraints, page/project placement, attachments, diagrams, and this
  environment's documentation standards.
---

# Talus Atlassian

This skill is the mechanics of getting content into the Talus/Jobox Confluence wiki or Jira —
API workflow, format constraints, placement, attachment upload. It assumes the substance and
shape of what you're writing are settled; the communication rules govern that.

Both surfaces share one lesson: **write through `curl` against the REST API.** The MCP write
tools convert Markdown and silently discard whatever their converter can't express — bare URLs
stay dead text, embedded media is destroyed — and neither surface has an attachment tool at all.
Each section below gives the call that works. The MCP remains the right reach for reads and for
Confluence bodies.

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
4. **Verify every API layer before calling the edit done.** A page update, by MCP or `curl`, is
   done when the edited text reads correctly in each of these. Read them over `curl` on the
   site the edit went to. For `taluspay.atlassian.net`, use route A's Basic auth (Uploading
   attachments). For `joboxai.atlassian.net`, use the credentials in Legacy Jobox Atlassian site.
   - the published body, `body.storage` and `body.view`, at the new version:
     `GET /wiki/rest/api/content/<pageId>?expand=body.storage,body.view,version`
   - the v2 page body: `GET /wiki/api/v2/pages/<pageId>?body-format=storage`
   - the editor draft: `GET /wiki/api/v2/pages/<pageId>?get-draft=true&body-format=storage`

   Publish once, whatever the layers show. A layer other than the draft that lacks the edit may
   only lag, so read that layer again after a short wait. When it still lacks the edit, report
   that layer as stale.

   A draft that lacks the edit is either stale or holds someone else's work. Compare its text,
   not its markup, with the body you fetched in step 1:
   - When it reads as that pre-edit body, or as an earlier published version
     (`GET /wiki/api/v2/pages/<pageId>?version=<n>&body-format=storage`), it is stale. Sync it
     once (Draft / NCS sync issue below) and read it again. A draft still stale after the sync
     is reported as stale.
   - When it reads as anything else, someone may have unpublished changes open. Leave the draft
     as it is and take it to the user, since a sync would overwrite their work.

   Then report the edit as published, at the version you read, with any stale layer named. What
   a reader's browser renders can lag behind these layers, for a reason still unknown; the user
   checks the rendered page.

### Addressing inline comments
- Fetch comments with `getConfluencePageInlineComments` before editing
- Each comment has `inlineOriginalSelection` — the text it was anchored to
- If that text no longer exists in the current body, the comment is **stale** — skip it
- Address all open comments in a single update pass, not one-at-a-time
- `data-annotation-id` spans in the fetched body must be preserved exactly or stripped
  entirely — never partially modified (breaks anchoring)

### Draft / NCS sync issue
The collaborative editor (NCS) keeps its own draft of the page, and an API update can leave it
holding the pre-edit text. Whoever clicks **Edit** then sees the old content.
Step 4 above reads the draft after every update to catch this.

**Sync** a draft that step 4 found stale with `PUT /wiki/api/v2/pages/<pageId>`. Send the
page's `id`, its `title`, `status: "draft"`, and the published `body.storage` as the body
(`representation: "storage"`). Send the draft's version number from the `get-draft=true` read,
as read, unincremented. The PUT overwrites the whole editor draft, so the next Edit opens the
published content.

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

## Jira workflow

**Write through `/rest/api/2/` with wiki markup over `curl`.** v2 takes a plain string and runs
Atlassian's wiki-markup→ADF converter server-side: bare URLs become real links, and an image
embed resolves an attachment filename to its media UUID. No ADF to hand-write.

Verified 2026-08-08:

| Wiki markup in | ADF out |
|---|---|
| `h2.` / `h3.` | `heading` |
| `\|\|hdr\|\|` then `\|cell\|` | `table` / `tableHeader` / `tableCell` |
| `{code:json}` … `{code}` | `codeBlock` |
| `* item` | `bulletList` / `listItem` |
| `*bold*` / `{{mono}}` | `strong` / `code` marks |
| `[label\|https://…]` | `link` mark |
| a bare `https://…` | `link` mark |
| `!file.png\|width=750!` | `mediaSingle` + `media`, UUID resolved from the filename |

### Choosing the project
A new ticket goes to `JOBOX`, `JOBOXOPS` or `SIT`, the user's standing order. Search the intended
assignee's recent issues in the three, and see which holds their comparable work:

```
assignee = "<accountId>" AND project in (JOBOX, JOBOXOPS, SIT) ORDER BY updated DESC
```

With no assignee, or no comparable work in the three, the subject decides, read against this note.
Observed 2026-08-08: platform/observability engineering lands in `JOBOX`; the EC2→Fargate
migration and per-service subtasks in `SIT`; `JOBOXOPS` is customer/ops support, not engineering.
When more than one is plausible, ask — placement decides whose backlog it enters.

### Create, update, attach

```bash
# create — build the JSON with python3, never string-interpolate the description
curl -sS -X POST -u "$ATLASSIAN_EMAIL:$ATLASSIAN_API_TOKEN" \
  -H "Content-Type: application/json" --data @create.json \
  "https://taluspay.atlassian.net/rest/api/2/issue"          # 201 + {"key":"JOBOX-…"}

# update
curl -sS -X PUT -u "$ATLASSIAN_EMAIL:$ATLASSIAN_API_TOKEN" \
  -H "Content-Type: application/json" --data @update.json \
  "https://taluspay.atlassian.net/rest/api/2/issue/<KEY>"    # 204, empty body

# attach — see Uploading attachments below
curl -sS -u "$ATLASSIAN_EMAIL:$ATLASSIAN_API_TOKEN" \
  -H "X-Atlassian-Token: no-check" -F "file=@/path/to/shot.png" \
  "https://taluspay.atlassian.net/rest/api/3/issue/<KEY>/attachments"   # 200 + [{id,…}]
```
`fields` for create: `project.key`, `issuetype.name`, `summary`, `description`,
`assignee.accountId`. Attach a file before referencing it as `!filename!`, and check the existing
list first — re-uploading one the user already pasted leaves two copies.

After a write that should carry links or media, verify by walking the v3 ADF and counting `link`
marks and `media` nodes against what you intended.

### Where wiki markup runs out
ADF-only constructs — panels, expands, status lozenges, layout columns, date and emoji nodes —
have no wiki-markup form. To create one, `PUT` real ADF to `/rest/api/3/issue/<KEY>`. And **a v2
read-modify-write silently drops them**: v2 renders the description down to wiki markup, so
anything unrepresentable is gone before you edit. If an issue was authored in the browser and may
contain a panel, round-trip through v3.

### Reads: the CLI
`jira` (ankitpokhrel/jira-cli 1.7.0, `/opt/local/bin/jira`) is authenticated against this site,
configured under `~/.config/.jira/`. Use it for listing, searching, and triage. It has `board`,
`epic`, `issue`, `open`, `project`, `release` — and **no attachment support, no Confluence**.

For one-off REST reads, pass an explicit `fields` list.

### The MCP still earns its place for
- **Confluence.** The v2 wiki-markup seam is Jira-only; the Confluence section below is the path.
- **Cheap lookups.** `lookupJiraAccountId` resolves a name to an `accountId` in one call.

### MCP traps
All verified 2026-08-08.

- **`editJiraIssue` replaces the whole description**, destroying any `mediaSingle` node — an image
  a colleague pasted in the browser, gone without warning.
- **`contentFormat: "markdown"` does not linkify bare URLs.** Only `[text](url)` yields a link
  mark. The failure survives a Markdown round-trip looking correct and shows up only on a click.
- **`responseContentFormat: "adf"` returns Markdown anyway.** For true ADF, `curl`
  `/rest/api/3/issue/<KEY>?fields=description`.
- **`getVisibleJiraProjects` and `searchJiraIssuesUsingJql` blow the tool-result token limit**
  (74KB to list projects). Parse the spill with `python3`, or use the CLI.

### Make links findable, not just present
A link buried as anchor text mid-paragraph ("see the [live query]") reads as prose and gets missed
by anyone scanning. When a link *is* the evidence, give it an `h2. Links` section near the top
with the URL as the visible, linked text. Present-but-unfindable is the same outcome as absent.

---

## Legacy Jobox Atlassian site (joboxai.atlassian.net)

Older design docs, PRDs and tickets (ROCKET-*, DASH-*, MKT-*, pre-2021 Confluence spaces) live
in the Jobox-org site, not in taluspay. The Atlassian MCP connection is **not granted** that
cloud (`610c8265-aea8-4842-9737-514f76a523f0`), so read it over `curl` with the credentials in
`~/.local/share/bash/taluscreds`:

| Variable | Holds |
|---|---|
| `LEGACY_JIRA_DOMAIN` | the site **with scheme**, e.g. `https://joboxai.atlassian.net` (strip a trailing slash; do not prepend `https://`) |
| `LEGACY_JIRA_LOGIN` | the account email |
| `LEGACY_JIRA_API_TOKEN` | the API token |

The file is not sourced by the Bash tool's shell. Load it inside the command, and never print
the values: list names with `grep -o 'LEGACY_JIRA_[A-Z_]*' ~/.local/share/bash/taluscreds`.

```bash
set -a; source ~/.local/share/bash/taluscreds; set +a
AUTH="$LEGACY_JIRA_LOGIN:$LEGACY_JIRA_API_TOKEN"; BASE="${LEGACY_JIRA_DOMAIN%/}"
# issues: POST JQL (the GET /rest/api/2/search endpoint is retired on this site)
curl -sS -u "$AUTH" -H 'Content-Type: application/json' -X POST \
  --data '{"jql":"text ~ \"tip\" AND text ~ \"refund\"","fields":["summary","status","created"],"maxResults":50}' \
  "$BASE/rest/api/3/search/jql"
# one issue with comments
curl -sS -u "$AUTH" "$BASE/rest/api/2/issue/ROCKET-6648?fields=summary,description,comment"
# wiki pages by CQL, then the body
curl -sS -u "$AUTH" -G --data-urlencode 'cql=text ~ "refund" AND type = page' "$BASE/wiki/rest/api/content/search"
curl -sS -u "$AUTH" "$BASE/wiki/rest/api/content/<pageId>?expand=body.storage,version"
```

Verified 2026-10-13: one token serves both Jira and Confluence on that site. Write the responses
to the scratchpad and parse with `python3 -I`; `text ~` matching is fuzzy, so expect noise and
narrow by project or date.

## Confluence HTML format constraints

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

Verified 2026-07-03, re-confirmed for Jira 2026-08-08: the **Atlassian MCP has no
attachment-upload tool** for either surface. Its write surface is only page/issue/comment
create+update, which can *reference* an existing media `data-id`/`attachmentId` but cannot
create one. Both REST APIs fully support upload — Confluence
`POST /wiki/rest/api/content/<id>/child/attachment`, Jira
`POST /rest/api/3/issue/<KEY>/attachments` — so this is the MCP server's tool set omitting it,
not an Atlassian restriction. **Use the `curl` + API-token route (A). If the token has expired,
ask the user to regenerate it first (default recovery); only use the browser route (B) if the
user expressly asks for it.**

**A. Direct `curl` with an Atlassian API token — preferred, no browser/MCP:**
```bash
# Basic auth = email:token; token must belong to a Confluence-licensed account
curl -u "$ATLASSIAN_EMAIL:$ATLASSIAN_API_TOKEN" \
  -H "X-Atlassian-Token: no-check" \
  -F "file=@diagram.png" \
  "https://taluspay.atlassian.net/wiki/rest/api/content/<pageId>/child/attachment"
```
The same Basic-auth `curl` drives every Confluence *and* Jira REST call (page create/update,
issue create/update, search, attachment), replacing the Atlassian MCP entirely — and it is the
only route for ADF patching and attachments. Auth uses `ATLASSIAN_EMAIL` +
`ATLASSIAN_API_TOKEN`; the token must belong to a **Confluence-licensed** account, since a
Jira-only token gets 403 "caller cannot access Confluence". A Confluence-licensed token is
confirmed working against the Jira v3 API (attachment upload, issue `PUT`) as of 2026-08-08, so
one token covers both surfaces.

**On 401/403 the token is dead and only the user can replace it.** Navigate the browser to
`https://id.atlassian.com/manage-profile/security/api-tokens`, ask them to create a token and
update `ATLASSIAN_API_TOKEN`, and wait.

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
