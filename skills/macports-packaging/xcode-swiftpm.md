# Xcode projects and Swift packages

For a port whose build runs `xcodebuild`, directly, through the `xcode 1.0`
PortGroup, or through upstream's own `make`. Each fact names the file that
implements it: base's under `/opt/local/libexec/macports/lib/port1.0/`, the
PortGroup's under `_resources/port1.0/group/` in the ports tree. Check the one
you rely on against the installed version.

## The home directory

Base runs every build with `HOME=${workpath}/.home` (`portutil.tcl`), but
`xcodebuild` takes the home directory from the user record, so its caches go
under `/opt/local/var/macports/home`. Overriding `HOME` or `TMPDIR` changes
nothing.

## Swift package caches

The build sandbox allows writes to the Xcode and SwiftPM cache directories in
that home only when `build.type` is `xcode` (`portsandbox.tcl`). Without it the
build fails in "Resolve Package Graph" with "You don't have permission to save
the file … in the folder "org.swift.swiftpm"".

The `xcode 1.0` PortGroup sets `build.type xcode`. A port that drives
`xcodebuild` itself can set it alone; that also makes `xcodebuild` the default
`build.cmd` (`portbuild.tcl`), so keep an explicit `build` block.

## Nested sandbox

SwiftPM runs package manifests under `sandbox-exec`, which macOS refuses to nest
inside the MacPorts sandbox: `sandbox-exec: sandbox_apply: Operation not
permitted`.

When you control the `xcodebuild` command line, pass
`-IDEPackageSupportDisableManifestSandbox=1
-IDEPackageSupportDisablePluginExecutionSandbox=1`. Otherwise let `sandbox-exec`
run unconfined. Base rebuilds the profile at the start of each phase
(`portsandbox.tcl`, `set_profile`), so append in the pre-proc of every phase
that runs `xcodebuild`: `pre-build`, and `pre-destroot` too when destroot runs
it, as the PortGroup's does.

```tcl
pre-build {
    append portsandbox_profile " (allow process-exec (literal \"/usr/bin/sandbox-exec\") (with no-profile))"
}
```

## Deployment target

An upstream `MACOSX_DEPLOYMENT_TARGET` below the range the installed Xcode
supports fails the build: "The macOS deployment target … is set to 10.13, but
the range of supported deployment target versions is 12.0 to 27.0.x". The
PortGroup passes `MACOSX_DEPLOYMENT_TARGET=${macosx_deployment_target}` on the
command line (`xcode-1.0.tcl`), which overrides the project's value; the
environment variable base sets does not. Without the PortGroup, pass the same
argument yourself, or `reinplace` the `.pbxproj` value to
`${macosx_deployment_target}`.

## Compiling without root

`TODO.md` records an untested way to compile an Xcode project as your own user
inside a sandbox that keeps it out of the home directory. It exercises the
project, not the port, so it never replaces `sudo port -vst install` as
verification.
