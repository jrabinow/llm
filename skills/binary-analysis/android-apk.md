# Android APK analysis

A malware or behaviour verdict runs the whole triage. A patch needs only
triage steps 1–2, then [Patching and re-signing](#patching-and-re-signing).
Analysis is static; running the app, under Frida or otherwise, waits for the
user to ask.

## Handling the artifact

The APK and everything decoded from it is untrusted. `$W` below is the job's
temp directory (`$CLAUDE_JOB_DIR/tmp`, else a fresh `mktemp -d`). Decode into
an empty directory there and keep your scripts outside it. Python that reads
the artifact runs with `-I`. A trusted tool that imports its own sibling
modules — blutter is one — runs from its own directory without `-I`, with the
artifact passed in as a path argument.

```sh
shasum -a 256 app.apk
apktool d -o $W/decoded app.apk
```

## Triage

Each step ends when every lead it surfaces is cleared, confirmed or
unexplained. A feature counts when the app evidently has it: in its UI
strings, its store listing, or its own source file names.

1. **Manifest.** Tie every permission and exported component to a feature.
   A permission that controls other apps or the device — accessibility, device
   admin, overlay, notification listener, SMS — needs a feature that cannot
   work without it.
2. **Locate the app's own code.** It lives in the package of the launcher
   Activity and the `Application` class, obfuscated or not. A cross-platform
   framework moves it into its bundle: Flutter compiles it to
   `lib/<abi>/libapp.so`, and the Java side becomes plugin glue. Other
   single-letter packages are usually libraries.
3. **Risky-API sweep.** Grep the smali for every API that loads or executes
   code, or reaches data or device capability the features don't need. Trace
   each hit: the library its class belongs to, its callers
   (`grep -rl 'Lpkg/Class;' $W/decoded/smali* | grep -v /pkg/`), and whether the
   permission it needs is declared.
4. **Native libraries.** Identify each `.so` as a known component from its name,
   exports and `strings`.
5. **Payload hunt.** `unzip -l app.apk` for dex, jar, zip or high-entropy blobs
   beyond the `classes*.dex` files. Decode an embedded payload and triage it as
   its own artifact.
6. **Network.** Pull URLs and IPs from the dex and native strings. Each host
   belongs to the app's vendor or a library it ships; cleartext `http://` is a
   weakness to report.
7. **Signature.** `apksigner verify --print-certs -v app.apk`, and record the
   signer DN and SHA-256 digest. A digest that differs from an official copy of
   the app is a finding. `keytool -printcert -jarfile` says "Not a signed jar
   file" for a v2-only APK, which is normal.
8. **Verdict.** Lead with the call, then list the confirmed behaviours, the
   unexplained items and the weaknesses, then the depth reached: string-level
   or decompiled.

### Leads that recur across AndroidX, Flutter and media plugins

| Hit | Usual source |
|---|---|
| `getDeviceId` | `KeyEvent` / `MotionEvent` / `Context` input-device ids |
| `getImei`, `TelephonyManager.getDeviceId` | AndroidX `TelephonyManagerCompat`, typically with no callers |
| `DevicePolicyManager`, `MediaProjectionManager` as `const-class` | AndroidX `ContextCompat` system-service map |
| `REQUEST_INSTALL_PACKAGES` string | permission_handler's permission table |
| `"su"` | media3 CMCD key "startup" |
| `Runtime.exec` in `com/arthenica/ffmpegkit` | FFmpegKit pipe setup |
| `GET_SIGNING_CERTIFICATES` / `buildSignature` | package_info_plus, or the AndroidX font provider |

## Flutter: decompiling libapp.so

String-level triage of `libapp.so` yields the app's source file list
(`package:<app>/...`), the Dart packages it uses, and its URLs and API paths.
Decompile when the verdict needs what a request actually sends.

blutter builds one decompiler per Dart version, so read the version and
snapshot hash first. They name the binary to look for in
`$tparty/blutter/bin/blutter_dartvm<version>_android_arm64`, and they go in
the report.

```sh
L=$W/decoded/lib/arm64-v8a
strings $L/libflutter.so | grep -m1 '(stable)'
strings -n 20 $L/libapp.so | grep -m1 -E '^[0-9a-f]{32}'   # hash + build flags
```

**blutter** is cloned at `$tparty/blutter` (`$tparty` is the user's directory
for third-party tools) with its own `.venv`. On macOS its MacPorts
dependencies are `cmake ninja pkg-config capstone icu`; pyelftools and requests
go in the venv. `blutter.py` swaps in Homebrew's `llvm@16` only below macOS 15;
on later versions the default clang builds it. It reads arm64 only — an APK
without `lib/arm64-v8a` stays at string level, and the verdict says so.

```sh
cd "$tparty/blutter"
.venv/bin/python blutter.py $W/decoded/lib/arm64-v8a $W/blutter
```

The first run for a Dart version clones and builds the Dart SDK — several
minutes, so run it in the background. Output in `$W/blutter`:
`asm/<package>/<path>.dart` (annotated assembly per source file), `pp.txt`
(object pool, every pooled string), `objs.txt`, and `blutter_frida.js` (a Frida
template for this build that hooks the function addresses you add to it).

### Reading the output

- **Payload keys and call graph of one file:**
  ```sh
  grep -hoE '"[^"]{1,160}"|; \[package:[^]]+\] [A-Za-z_:.<>]+' file.dart \
    | sed 's/^; //' | grep -vE 'StackOverflow|_compact_hash|flutter/src/' | awk '!s[$0]++'
  ```
  A request's body keys appear as string literals beside the `post` / `get` call.
- **Static fields:** `Field <Class.name>: static … (offset: 0xNNN)` names the
  field; `StoreStaticField(0xNNN` finds its writers; `LoadStaticField(0xNNN)`
  its readers.
- **Compile-time constants:** a `static const` string — a base URL, say —
  lives in the initial field table, so it is absent from `pp.txt` and present
  in raw `strings`. A field with no `StoreStaticField` writer is fixed at
  compile time; the server cannot redirect it.
- **Coverage sweep:** run the risky-API rule of triage step 3 over
  `asm/<app_package>` in Dart terms — TLS overrides (`badCertificateCallback`),
  `Process::`, `Isolate::spawnUri`, `DynamicLibrary` and the like.
- **Vendor plugins:** list each plugin's method names from its
  `*_method_channel.dart` strings, then find the native handler by grepping the
  smali for the channel name string.

## Patching and re-signing

1. **Check for self-signature checks** in the app's own code, Java and Dart:
   `GET_SIGNING_CERTIFICATES`, `signingInfo`, package_info's `buildSignature`.
   If the app reads its own signature, stop and take the choice — patch the
   check out, or abandon the re-sign — to the user.
2. **Edit a copy of `$W/decoded`**, then diff each changed file against the
   original; the diff is exactly the lines you meant to change.
3. **Build and sign:**
   ```sh
   apktool b -o $W/unsigned.apk $W/patched
   zipalign -f -p 4 $W/unsigned.apk $W/aligned.apk
   apksigner sign --ks key.jks --ks-key-alias patch --ks-pass file:key.pass --out out.apk $W/aligned.apk
   apksigner verify -v out.apk
   ```
   The keystore and its password file live with the output, somewhere durable
   the user picks. Reuse an existing one for later versions of the same app: a
   build signed with the same key installs over the last.
4. **Report the consequences:** the new key means the original app must be
   uninstalled first, which deletes its data; then whatever the patch removes.

**Cutting network access** is a manifest patch: delete the `INTERNET`
uses-permission and confirm with `aapt dump permissions out.apk`. The OS then
refuses every socket the app's own process opens, on every code path. Work the
app hands to another process — a link opened in the browser, a DownloadManager
request — still reaches the network; name those paths in the report, along
with the features that stop working.
