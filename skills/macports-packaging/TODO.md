# TODO

## Build-test Xcode ports without root

Build an Xcode project outside MacPorts, as your own user, confined so that
nothing reads or writes the user's home directory. It answers "does the
patched project compile and link" without `sudo port install`.

`HOME` alone does not redirect `xcodebuild`. Observed on syncthing-macos
2.1.2-1: base set `HOME=${workpath}/.home`, and the sandbox log still showed
`xcodebuild` writing SwiftPM caches under `/opt/local/var/macports/home`, the
account's home from the user record. `CFFIXED_USER_HOME` is Apple's override
for the home that Foundation reports; whether `xcodebuild` and SwiftPM honour
it is untested.

Enforce the confinement with a sandbox rather than trusting either variable.
Any attempt on the home directory then surfaces as a `deny` line in
`log show --predicate 'sender == "Sandbox"'` instead of a real write:

```sh
cd $SCRATCH/src    # extracted distfile, patches and post-patch edits applied
CFFIXED_USER_HOME=$SCRATCH/home HOME=$SCRATCH/home TMPDIR=$SCRATCH/tmp \
sandbox-exec -p '(version 1) (allow default)
  (deny file-read* file-write* (subpath "/Users/<user>"))
  (deny file-write*) (allow file-write* (subpath "'$SCRATCH'")
    (subpath "/private/var/folders") (literal "/dev/null"))' \
  xcodebuild -workspace <name>.xcworkspace -derivedDataPath $SCRATCH/dd \
             -configuration Release -scheme <scheme>
```

To settle before relying on it:

- Whether `xcodebuild` fails when denied reads of its preferences in
  `~/Library`. That would be a limit of the method, not a defect in the port.
- Whether a project with Swift packages can resolve under this profile, or
  whether the method is limited to projects without them.

It tests the project, not the port. Anything that depends on the MacPorts
build sandbox — `build.type`, `portsandbox_profile` — still needs a real
`sudo port -vst install`.
