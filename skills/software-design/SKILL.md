---
name: software-design
description: >
  Apply when the user is designing or building a software component meant to be
  reused, composed, or maintained over time — a library, CLI, service, script, or
  module. Not for one-off throwaway code with no reuse intent.
---

# Software Design

**Design for change, not for the future.** Requirements will evolve as you learn more about the component's users. Design with the expectation that you're building the first version, not the last — keep components small, interfaces clean, and tests thorough so refactoring is cheap when understanding improves. Design for the needs users have shown, and leave a need you only expect later until it arrives.

## Interface first

Design the interface before the implementation. An interface is a contract — it should be:
- **Minimal**: expose only what callers need
- **Consistent**: follow conventions of the surrounding codebase (naming, signatures, output format)
- **Least Surprise**: behave in ways a user familiar with similar components would expect; avoid gratuitous novelty

If you can't describe the interface in one sentence, the scope is too broad.

**Design for externalizability.** Even if an interface will only ever be used internally, design it as if external developers will use it. This is a forcing function for quality: it prevents hidden assumptions, demands documentation, and stops internal shortcuts from calcifying into coupling. An interface good enough to be public is good enough to be internal — but not the other way around.

## Intentional programming

Code should make the programmer's intention obvious from names and structure alone — without requiring analysis of how it works. When a reader asks "what did the programmer intend by this line?", the name should answer it directly.

When a function can be called with different intentions, give each intention its own name. A single function that can mean "fetch and crash if missing", "search and handle both cases", or "test for presence" forces the reader to infer intent from context. Three functions — `fetch`, `search`, `is_key` — make intention explicit at every call site.

Distinct names also give callers the ability to express precisely what they mean — and crash precisely where something unexpected happens, rather than silently doing the wrong thing.

Keep look-alike code apart when it carries different concepts. Each changes for its own reasons, and a shared version couples them.

## Composability

Components should work as building blocks — CLIs, functions, and APIs alike.

**Be ignorant of context.** A component should know nothing about what feeds it or consumes it. The moment it assumes something about its caller, it stops being freely composable.

**Question every parameter.** Each one is a coupling point — something every caller must know about and supply. Before adding a parameter, ask if it can be eliminated or derived. The same applies to response fields: if a caller doesn't need it, it's noise. Simpler interfaces are easier to compose, and they outlast clever ones: text streams lasted 50 years not because they're powerful but because any program can speak them without coordination.

**No back-doors.** Internal shortcuts that bypass the interface — direct data store reads, shared memory, special-cased internal callers — are hidden coupling. They undermine the interface, make the component untestable in isolation, and are expensive to untangle later. If the interface is worth enforcing externally, enforce it internally too. A component designed to be a platform for others must eat its own dogfood first.

In practice:
- CLIs: read from stdin, write to stdout; emit structured formats when output will be piped
- Functions: minimize parameters; return consistent, predictable shapes
- APIs: avoid requiring context the server could derive; don't assume client state

## Policy and mechanism

Separate the *what* from the *how*. Keep policy (behavior choices, configuration, rules) separate from mechanism (the engine that executes them). Policy changes often; mechanism is stable. Hardwiring them together makes policy rigid and mechanism fragile — and makes it hard to test the mechanism independently.

This extends to backing services: treat databases, queues, and caches as attached resources, not local dependencies. The app should be indifferent to whether its database is local or remote, self-hosted or managed. A component that can only work with one specific backing service has fused its mechanism with its environment.

## Representation

Embed knowledge in data rather than in code. When decisions are baked into logic, understanding them requires mentally executing it; when they live in data, you can inspect them directly.

Get the data structures right and the algorithms become self-evident. If an algorithm feels complex, treat it as a signal that the data structures may need rethinking — data structures, not algorithms, are central to programming. A dumb engine that interprets well-structured data is more powerful than a smart one with embedded rules: the engine is stable and testable once; the knowledge is visible, editable, and generatable by other programs.

## Error handling

Errors are part of the interface. A component that fails silently or with a cryptic message is broken.

**Fail fast and loud.** Detect problems at the earliest possible point and surface them immediately with enough context to act on. Silent failures and swallowed errors are the hardest bugs to diagnose — they let the program continue in a corrupted state and move the failure far from its cause.

- Validate inputs early; reject invalid input at the boundary
- Distinguish caller error (bad input) from system error (unexpected failure) — they warrant different messages and, for CLIs, different exit codes
- Never swallow errors; always surface them with context

**Make invalid state unrepresentable.** The strongest form of error handling is a data model where invalid configurations cannot exist — no runtime check needed because no invalid state is constructable. When that's not achievable, use invariants: explicit assertions on conditions that must always hold, placed as close to the assumption as possible. An invariant that fires is unambiguous — the assumption was wrong, here is exactly where.

**Know your execution context.** Invariants and hard crashes apply where you control the execution environment — a server you can restart in seconds. In a mobile or distributed client, a crash can take days to reach users through a release cycle; defensive recovery may be preferable. Know which context you're in before choosing the strategy.

## Testability

A component you can't test independently is a component you can't safely change.

**Test first when possible.** Writing tests before implementation forces a clear definition of correct behavior — it transforms "does this work?" from a vague question into a verifiable one. Tests are the specification; the implementation is what satisfies it. When test-first isn't possible, write tests immediately after — never defer.

**Test behavior, not coverage.** Code coverage tells you tests ran code; it doesn't tell you they verify it. Think adversarially: what small, plausible changes could be made — a boundary flip, a constant substituted, a condition removed — and would your tests catch them? Those gaps are what matter.

**Maximize signal, minimize redundancy.** Each test should verify a distinct behavior. Tests that would catch exactly the same bugs as others add maintenance cost without adding value. Boundary conditions give more signal per test than interior cases — most bugs live at edges.

- Separate logic from I/O so core behavior can be tested without side effects
- Make side effects explicit (filesystem writes, network calls, process execution)
