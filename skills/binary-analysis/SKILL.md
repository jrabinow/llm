---
name: binary-analysis
description: >
  Crash debugging and reverse engineering of compiled code. Apply when a native
  binary crashes (segfault, SIGABRT, EXC_BAD_ACCESS, missing symbol), when
  triaging an Android app for malware or hidden behaviour, including Flutter
  apps' libapp.so, or when patching and re-signing an APK.
---

# Binary analysis

Evidence before hypothesis, in every branch. In a crash the evidence is the
backtrace; in reverse engineering it is a code path traced to something that
runs.

A grep hit, a suspicious string or a striking symbol is a *lead*. Tracing it
ends in one of three states, and a report keeps them apart:

- **cleared** — it belongs to a known library and nothing reachable calls it,
  or the permission it needs is not held;
- **confirmed** — reachable code does the thing;
- **unexplained** — tracing could not settle it: an unidentified library, a
  permission with no feature behind it, an unknown host.

| Branch | Read |
|---|---|
| A native binary crashes, aborts, or fails to resolve a symbol | [crash-debugging.md](crash-debugging.md) |
| Triage an Android APK, decompile a Flutter app, or patch and re-sign an APK | [android-apk.md](android-apk.md) |
