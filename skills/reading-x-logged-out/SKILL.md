---
name: reading-x-logged-out
description: Use when reading X/Twitter content without a login - any x.com or twitter.com link, a post, its replies or quotes, a profile timeline, or search - when WebFetch on x.com returns 402 or 403, or when looking for a working Nitter instance.
---

# Reading X logged out

x.com serves nothing useful to a logged-out client, so go around it. Every alternative gets its data from X itself, by one of two routes:

- **A guest token**: X still issues these, and they read single posts and profiles only.
- **A pool of real X accounts**: the operator's own session cookies. Everything else (replies, timelines, search, quotes) runs on these, so an instance's capacity is its account pool.

Quotes and search both go through X's search endpoint, which X changes often. They break together and come back together, independently of post reads.

## Where to read each thing

Take the id and handle from the link: `x.com/<handle>/status/<id>`. For the content you want, try the columns left to right, moving right when one fails.

| Want | FxTwitter API, curl | vxtwitter, curl | Nitter instance, browser |
|---|---|---|---|
| One post | `/2/status/<id>` | `/<handle>/status/<id>` | `/<handle>/status/<id>` |
| Post and replies | `/2/conversation/<id>` | — | `/<handle>/status/<id>` |
| Author's thread | `/2/thread/<id>` | — | — |
| Quotes | `/2/status/<id>/quotes` | — | `/search?f=tweets&q=quoted_tweet_id%3A<id>` |
| Search | `/2/search?q=<query>` | — | `/search?f=tweets&q=<query>` |
| Timeline | `/2/profile/<handle>/statuses` | — | `/<handle>` |
| Profile | `/2/profile/<handle>` | `/<handle>` | `/<handle>` |

### FxTwitter API: curl

Base `https://api.fxtwitter.com`. Plain JSON, no bot check, so curl and WebFetch both read it. Paged endpoints return `cursor.bottom`; pass it back as `?cursor=<value>` for the next page. The full path list is the [OpenAPI spec](https://api.fxtwitter.com/2/openapi.json).

A call has failed when the body's `code` is anything but 200. A search or quotes call that fails returns `{"code":404,"results":[]}` even for a post with quotes: X's search endpoint broke under FxTwitter. Check [FxEmbed issues](https://github.com/FxEmbed/FxEmbed/issues?q=search) and go to Nitter.

### vxtwitter: curl

Base `https://api.vxtwitter.com`. Guest-token JSON for one post or one profile, run separately from FxTwitter, so it is worth one cheap call before opening a browser.

### Nitter instances: browser

Nitter and its maintained fork Shitter serve the same paths on every instance: swap `x.com` for the instance host. Search takes any X search operator unchanged, which is how quotes work: `quoted_tweet_id:<id>`. Nitter has no `/status/<id>/quotes` route; that path is a 404 everywhere.

Instances sit behind bot checks (Cloudflare, Anubis), which a real browser passes and curl fails with 403, 500 or a challenge page. Open each instance in a new tab through the `mcp__browser__*` tools; [browser-agent](../browser-agent/SKILL.md) covers the mechanics.

Each operator can switch off search or RSS, so one instance may serve posts and refuse search. Try another instance for the missing capability.

A search stops paging after about 120 results, even when more exist. To read further, split the query into time windows with X's search operators: `since:`/`until:` take dates, and `since_time:`/`until_time:` take Unix seconds for windows shorter than a day. Run each window separately, and narrow the windows until new ones add nothing. X still serves only part of a large set: one run on 2026-10-17 reached 234 of about 691 quote posts.

## Finding an instance that works

Instances die, get suspended, or run out of accounts within days. Start from the hosts below; once they fail, or once their test date is more than a week old, go to the upstream lists.

**Starting points, tested 2026-10-17:**
- Quotes and search: `nitter.xitter.cc`, `shi.meowing.de`.
- Posts, replies, timelines: `nitter.tiekoetter.com` (search off).
- `twiiit.com/<path>` redirects to a random instance that answered its check.

**Candidate lists**, hostnames only, none health-checked:
- LibRedirect, regenerated nightly from the next two: `https://raw.githubusercontent.com/libredirect/instances/main/data.json` (keys `nitter` and `shitter`, each with `clearnet`).
- Shitter: `https://codeberg.org/shitter/shitter/raw/branch/master/instances.json`.
- Nitter wiki: `https://raw.githubusercontent.com/wiki/zedeus/nitter/Instances.md`.

**Health signal:** [status.d420.de](https://status.d420.de) checks the Nitter wiki instances. Try the hosts it marks healthy first, and still try the rest: it has marked a working instance unhealthy for days, and it cannot see whether search is enabled or the account pool has room. Its JSON (`/api/v1/instances`) rate-limits after one request.

**Liveness test.** Load one known post through the candidate (the post you came for, or any post FxTwitter just returned), and for quotes or search, run the actual search. The instance works when the page shows that post's text, or a list of results. Judge by the content: every failure below except the 451 can arrive with an HTTP 200.

| Page shows | Meaning | Next |
|---|---|---|
| "Instance has no auth tokens, or is fully rate limited" / "rate limited" | Account pool exhausted | Next instance |
| "Search disabled" | Operator switched search off | Next instance for search; posts still fine |
| Cloudflare or Anubis check | Bot check | Wait 5 seconds and snapshot once more; if still there, next instance |
| Image or text captcha, queue page, login | Wall automation cannot pass | Next instance |
| HTTP 451, "suspended" | Taken down | Drop it |
| Announcement page only (nitter.net) | Not a mirror any more | Drop it |
| DNS failure, 502, 503 | Dead host | Drop it |

Stop after about ten candidates for one capability and report the gap: each surface you tried and what it returned.
