# A function signature takes what the logic uses

Each parameter in a function signature is something the function's logic actually needs. Two
shapes show a signature taking too much:

- **A parameter that only feeds a log line or a message.** If the logic never branches on it or
  computes with it, drop it. The caller can log what it knows.
- **Several values pulled from one object at every call site.** If each caller unpacks the same
  fields of the same object, pass the object.

A signature that takes too much makes every call site do work that belongs inside the function,
and it hides what the function depends on. Several bare values of the same type in a row (three
user ids, say) also compile when two are swapped, so the type checker can't catch the mistake a
smaller signature would never allow.
