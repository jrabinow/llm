---
name: macports-packaging
description: >
  Apply to any work on a MacPorts port: editing a Portfile, fixing a port
  that fails to build, or submitting to macports-ports.
---

# MacPorts packaging

For a port whose build runs `xcodebuild`, also read `xcode-swiftpm.md`.

## Reading the official docs

`trac.macports.org` serves real content to plain `curl` and an Anubis bot
challenge to anything that looks like a browser. Fetch it with no `-A` flag and
no browser headers:

```bash
curl -s https://trac.macports.org/wiki/CommitMessages          # the guidelines
curl -s https://trac.macports.org/ticket/72401                 # a ticket
```

Setting a browser user agent returns HTTP 200 with a "Making sure you're not a
bot!" page, and `WebFetch` gets an Access Denied page. Both look like the site
is unreachable. It isn't.

These are the authoritative sources; read them rather than working from memory:

- Commit messages: <https://trac.macports.org/wiki/CommitMessages>
- The PR checklist is `.github/PULL_REQUEST_TEMPLATE.md` in the repo you are editing.

## Verify without root

Run `port` from inside the port's own directory and it uses that Portfile — no
need to register the tree as a source in `sources.conf`:

```bash
cd multimedia/VLC
port lint                      # required before submitting
port info --variants
port distfiles                 # which distfiles this host would fetch
port distfiles +universal      # and under a variant
```

`port distfiles` resolves the whole parse-time selection chain, so it proves
variant and `build_arch` branching picks the right file without fetching
anything. All of the above run as your own user.

Name a port and you get a different file. `port info VLC` resolves `VLC` through
the registered sources in `sources.conf` and reports the stock port — a
different version, without your edits — whatever directory you are in, and `-D`
does not change that. The silent part is that it answers normally, so a check
run that way looks like it passed. Pass no portname, and confirm you are reading
your own file:

```bash
port file                      # the Portfile port is actually using
```

Subports have no bare form, so an unregistered Portfile's subport cannot be
evaluated this way at all; register the tree in `sources.conf` if you need it.
`port lint` reads the whole file as text regardless of subport, so it still
covers the parts a subport branch would reach.

Root is needed from `fetch` onward: the distfiles and build directories are
owned by `macports`, and `use_dmg yes` extraction calls `elevateToRoot`, so even
`port extract` fails as a normal user. A full check is `sudo port -vst install`.

## Three facts that bite

`port lint` scans the Portfile as text and never evaluates the Tcl, so the same
`PortGroup name 1.0` in two mutually exclusive branches counts as a repeat and
errors. Include it once after the branches, with each branch setting only the
option that drives it — `obsolete-1.0` reads `replaced_by` and accepts it set
before or after inclusion, and PortGroups that key off an option generally do.

`distname` defaults to `${name}-${version}` and is independent of the distfile
names. A dmg is extracted to `${workpath}/${distname}`, so renaming distfiles —
to follow an upstream that switched to per-architecture names, say — does not
move the extraction path, and `destroot` keeps working untouched.

Checksum entries for files not in `distfiles` are simply unused. List every
candidate distfile's checksums and let the selection logic choose among them.

Confirm both against the installed base rather than trusting this file:
`/opt/local/libexec/macports/lib/port1.0/portmain.tcl` and `portextract.tcl`.

## Match the tree, and mind the opt-outs

Before starting, search for earlier attempts at the same change, open and closed
PRs and Trac:

```bash
gh pr list --repo macports/macports-ports --search <port> --state all
curl -s 'https://trac.macports.org/search?q=<port>&ticket=on&noquickjump=1'
```

Settle any question of how to write something — style or mechanism — by
counting, not by copying the first Portfile you find. A fix copied from one port
brings that port's diagnosis with it; count how the tree solves the problem
before adopting it:

```bash
grep -rl 'variant universal *{' --include=Portfile . | wc -l
grep -rn 'variant universal.*description' --include=Portfile . | wc -l
grep -rl 'portsandbox_profile' --include=Portfile . | wc -l   # a mechanism
```

Much of MacPorts is opt-out rather than opt-in, so a port can deviate from the
standard by what it *disables*. `universal_variant` defaults to yes; a port
carrying `universal_variant no` has explicitly declined a universal variant, and
that line usually rests on a reason stated nearby — an arch restriction, a
missing upstream build. Change the reason and the opt-out needs revisiting in
the same edit: lifting `supported_archs` to include arm64 while leaving
`universal_variant no` in place keeps a restriction nothing supports any more.

Ask what comparable ports carry that this one does not. A missing variant is
invisible when you are only reading the lines in front of you.

## A port that fails to build

Diagnose before editing: change the Portfile only once steps 1 and 2 are done.

1. Name what changed since the last successful build. Upstream: diff the tags
   (`gh api repos/<owner>/<repo>/compare/<old>...<new>`) and compare distfile
   sizes, since a tarball that shrinks by megabytes has usually stopped
   vendoring a dependency. Toolchain: compare the Xcode, SDK and base versions
   against that build. The diagnosis is done when every error in the log traces
   to a change you can name.

2. For a refused operation, read the sandbox's denials, taking the window from
   the phase timestamps in `main.log` ("build phase started at …"):

   ```bash
   /usr/bin/log show --style compact --start '<phase start>' --end '<failure>' \
       --predicate 'eventMessage CONTAINS "deny"'
   ```

3. A fix is proven when `sudo port -vst install` completes. Getting past the
   phase that failed only exposes the next failure.

## Where a fix lives

With the cause named, choose the layer before writing the fix:

| Layer | Lands | Costs |
|---|---|---|
| Portfile setting (`build.type`, `reinplace`, sandbox profile) | now | carried by the port, but touches no upstream file |
| Patch to upstream source | now | rebased on every upstream release |
| Upstream or base change | after someone else's review | nothing, once merged |

The usual answer is two tracks: the smallest Portfile fix now, and the permanent
one proposed upstream. Weigh a patch by how often upstream edits the lines it
touches, not by its size: a short hunk in a churning `project.pbxproj` costs
more than a long one in a file nobody changes.

Size the fix to what broke. A restructuring the last working version did not
need — adopting a PortGroup, replacing upstream's build driver — needs a reason
the smaller fix lacks.

## Commit messages and PRs

Subject is `portname: what changed`, with the version named — `VLC: update to
3.0.23`. Aim for 50–55 characters with 60 as the hard maximum, hard-wrap the
body at 72, and refer to Trac by full URL.

Keywords in the message act on Trac when the commit lands:

| Keyword | Effect on the referenced ticket |
|---|---|
| `Closes:`, `Fixes:`, `Closed`, `Fixed` | Adds a comment, and closes it as fixed |
| `See:`, `Re:`, `References:`, `Addresses:` | Adds a comment |

Both post to every ticket named, so a list of loosely-related tickets belongs in
the PR description; in a commit it comments on all of them. Reserve `Closes:`
for tickets the change actually resolves.

One commit per semantic change, PR from a branch. Maintainers are notified
automatically from the Portfile's `maintainers` field; the template's `[skip
notification]` marker suppresses that.

## Repackaging a prebuilt binary per architecture

When upstream ships one disk image or archive per architecture, offer the
universal build as `+universal` — the standard MacPorts spelling — by declaring
an empty `universal` variant as a selector and branching at parse time:

```tcl
supported_archs     arm64 x86_64
variant universal   {}

distfiles           vlc-${version}.tar.xz:source

if {[variant_exists universal] && [variant_isset universal]} {
    set dmg         vlc-${version}-universal.dmg
} else {
    switch ${build_arch} {
        arm64   { set dmg vlc-${version}-arm64.dmg }
        x86_64  { set dmg vlc-${version}-intel64.dmg }
    }
}
# the Portfile is still parsed on architectures the port does not support
if {[info exists dmg]} {
    distfiles-append ${dmg}:installer
    use_dmg          yes
    extract.only     ${dmg}
}
```

The `info exists` guard matters: a `switch` with no default leaves `dmg` unset
on ppc or i386, where the port declares no distfile it cannot use, and the
Portfile still parses for `port info`.

Declaring `variant universal` yourself overrides the one MacPorts would add, so
`universal_variant no` becomes unnecessary. Give the variant an empty body and
no `description` — overriding the global description trips `port lint`.

`ditto --rsrc` preserves an app bundle's code signature into `destroot`; check
with `codesign -dv` afterwards.
