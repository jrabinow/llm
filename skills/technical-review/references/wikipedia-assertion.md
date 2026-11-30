# Assertion (software development) (Wikipedia)

Source: https://en.wikipedia.org/wiki/Assertion_(software_development)
Fetched: 2026-10-20
Cited by the Technical Standards page under: Fail fast and loud ("You may be more familiar with the assert statement")
Form: summary of the article (CC BY-SA 4.0)

---

An assertion is a predicate attached to a point in a program that must always be true when execution reaches that point. A checked assertion evaluates the predicate at runtime; when it is false the program treats itself as broken and fails, usually by throwing or aborting.

What the article establishes that bears on review:

- **Assertions state invariants.** A precondition at the start of a block names the states the code expects to run in; a postcondition at the end names the state it promises. Class invariants are the same idea applied to an object. In design by contract (Eiffel, C++26 contracts) these are part of the interface, and checked assertions stay in sync with the code where comments would drift.
- **The failure surfaces where the assumption broke.** A failed assertion reports its own location, so the error is found directly instead of through its later, obscure effects. The article's Java example asserts that a count is non-negative before relying on it.
- **Unreachable branches get an assertion too.** A `default` case or a branch the design says can't happen asserts, so an unhandled case stops the program instead of letting it continue in an invalid state.
- **Assertions are not error handling.** They mark situations that are logically impossible if the program is correct. Conditions that can really occur, such as an allocation failing or bad input arriving, are handled as errors. Using an assertion for those is a bug.
- **No side effects inside an assertion.** Many runtimes can disable assertions (C's `NDEBUG`, Python's `-O`, Java without `-ea`), so an assertion whose expression does work, such as an assignment, changes behaviour when assertions are off.
- **Assertions are often off in production.** Java's `assert` runs only when the JVM is started with `-ea`, and C and C++ builds can strip assertions entirely. Code that must keep checking in production builds its checks so they are always active, outside the language's switchable assertion mechanism.
