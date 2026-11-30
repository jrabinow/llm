# Joe Armstrong, "Making reliable distributed systems in the presence of software errors" (PhD thesis, 2003), sections 4.3 to 4.5

Source: https://erlang.org/download/armstrong_thesis_2003.pdf
Fetched: 2026-10-20
Cited by the Technical Standards page under: Fail fast and loud (4.3, 4.4) and Intentional Programming (4.5)
Form: full text of the cited sections

---

4.3        Error handling philosophy
Error handling in Erlang is radically different to error handing in most
other programming languages. The Erlang philosophy for handling errors
can be expressed in a number of slogans:
      • Let some other process do the error recovery.
      • If you can’t do what you want to do, die.
      • Let it crash.
      • Do not program defensively.

4.3.1       Let some other process fix the error
How can we handle errors in a distributed system? To handle hardware
errors we need replication. To guard against the failure of an entire com-
puter we need two computers.
4.3. ERROR HANDLING PHILOSOPHY                                             105



               Computer 1                         Computer 2


      If computer 1 fails, computer 2 notices the failure and corrects
      the error.

    If the first computer crashes the failure is noticed by the second com-
puter which will try to correct the error. We use exactly the same method
in Erlang, only instead of computers we use pairs of processes.

                               {’EXIT’,Pid,Why}
                      Pid 1                        Pid 2



      If process 1 fails, process 2 notices the failure and corrects the
      error.

    If the process Pid1 fails and if the processes Pid1 and Pid2 are linked
together and if process Pid2 is set to trap errors then a message of the
form {’EXIT’,Pid1,Why} will be delivered to Pid2 if Pid1 fails. Why
describes the reason for failure.
    Note also that if the computer on which Pid1 executes dies, then an
exit message {’EXIT’,Pid1,machine_died} will be delivered to Pid2.
This message appears to have come from Pid1, but in fact comes from
the run-time system of the node where Pid2 was executing.
    The reason for coercing the hardware error to make it look like a
sodware error is that we don’t want to have two different methods for
dealing with errors, one for sodware errors and the other for hardware er-
rors. For reasons of conceptual integrity we want one uniform mechanism.
This, combined with the extreme case of hardware error, and the failure
of entire processors, leads to the idea of handling errors, not where they
occurred, but at some other place in the system.
    Thus under all circumstances, including hardware failure it is Pid2’s
job to correct the error. This is why I say “let some other process fix the
error.”
106                    CHAPTER 4. PROGRAMMING TECHNIQUES

    This philosophy is completely different to that used in a sequential
programming language where there is no alternative but to try and handle
all errors in the thread of control where the error occurs. In a sequential
language with exceptions, the programmer encloses any code that is likely
to fail within an exception handling construct and tries to contain all errors
that can occur within this construct.
    Remote handling of error has several advantages:

   1. The error-handling code and the code which has the error execute
      within different threads of control.

   2. The code which solves the problem is not cluttered up with the code
      which handles the exception.

   3. The method works in a distributed system and so porting code from
      a single-node system to a distributed system needs little change to
      the error-handling code.

   4. Systems can be built and tested on a single node system, but de-
      ployed on a multi-node distributed system without massive changes
      to the code.


4.3.2     Workers and supervisors
To make the distinction between processes which perform work, and pro-
cesses which handle errors clearer we oden talk about worker and super-
visor processes:
    One process, the worker process, does the job. Another process, the
supervisor process. observes the worker. If an error occurs in the worker,
the supervisor takes actions to correct the error. The nice thing about this
approach is that:

   1. There is a clean separation of issues. The processes that are sup-
      posed to do things (the workers) do not have to worry about error
      handling.
4.4. LET IT CRASH                                                       107

   2. We can have special processes which are only concerned with error
      handling.

   3. We can run the workers and supervisors on different physical ma-
      chines.

   4. It oden turns out that the error correcting code is generic, that is,
      generally applicable to many applications, whereas the worker code
      is more oden application specific.

   Point three is crucial—given that Erlang satisfies requirements R3 and
R4 (see page 27) then we can run worker and supervisor processes on
different physical machines, and thus make a system which tolerates hard-
ware errors where entire processes fail.


4.4      Let it crash
How does our philosophy of handling errors fit in with coding practices?
What kind of code must the programmer write when they find an error?
The philosophy is let some other process fix the error, but what does this
mean for their code? The answer is let it crash. By this I mean that in
the event of an error, then the program should just crash. But what is an
error? For programming purpose we can say that:

   • exceptions occur when the run-time system does not know what to
     do.

   • errors occur when the programmer doesn’t know what to do.

   If an exception is generated by the run-time system, but the program-
mer had foreseen this and knows what to do to correct the condition that
caused the exception, then this is not an error. For example, opening a file
which does not exist might cause an exception, but the programmer might
decide that this is not an error. They therefore write code which traps this
exception and takes the necessary corrective action.
108                      CHAPTER 4. PROGRAMMING TECHNIQUES

    Errors occur when the programmer does not know what to do. Pro-
grammers are supposed to follow specifications, but oden the specification
does not say what to do and therefore the programmer does not know
what to do. Here is a example:
    Suppose we are writing a program to produce code for a microproces-
sor, the specification says that a load operation is to result in opcode 1 and
a store operation should result in opcode 2. The programmer turns this
specification into code like:

            asm(load) -> 1;
            asm(store) -> 2.

   Now suppose that the system tries to evaluate asm(jump)—what should
happen? Suppose you are the programmer and you are used to writing
defensive code then you might write:

            asm(load) -> 1;
            asm(store) -> 2;
            asm(X)     -> ??????

    but what should the ??????’s be? What code should you write? You
are now in the situation that the run-time system was faced with when it
encountered a divide-by-zero situation and you cannot write any sensible
code here. All you can do is terminate the program. So you write:

            asm(load) -> 1;
            asm(store) -> 2;
            asm(X)     -> exit({oops,i,did,it,again,in,asm,X})

      But why bother? The Erlang compiler compiles

            asm(load) -> 1;
            asm(store) -> 2.

      almost as if it had been written:
4.5. INTENTIONAL PROGRAMMING                                               109

          asm(load) -> 1;
          asm(store) -> 2;
          asm(X)     -> exit({bad_arg, asm, X}).

   The defensive code detracts from the pure case and confuses the
reader—the diagnostic is oden no better than the diagnostic which the
compiler supplies automatically.


4.5      Intentional programming
Intentional programming is a name I give to a style of programming where
the reader of a program can easily see what the programmer intended by
their code. The intention of the code should be obvious from the names
of the functions involved and not be inferred by analysing the structure of
the code. This is best explained by an example:
    In the early days of Erlang the library module dict exported a function
lookup/2 which had the following interface:

    lookup(Key, Dict) -> {ok, Value} | notfound

   Given this definition lookup was used in three different contexts:

   1. For data retrieval—the programmer would write:

           {ok, Value} = lookup(Key, Dict)

      here lookup is used for to extract an item with a known key from
      the dictionary. Key should be in the dictionary, it is a programming
      error if this is not the case, so an exception in generated if the key is
      not found.

   2. For searching—the code fragment:

           case lookup(Key, Dict) of
               {ok, Val} ->
110                     CHAPTER 4. PROGRAMMING TECHNIQUES

                   ... do something with Val ...
               not_found ->
                   ... do something else ...
           end.

      searches the dictionary and we do not know if Key is present or
      not—it is not a programming error if the key is not in the dictionary.
   3. For testing the presence of a key—the code fragment:

           case lookup(Key, Dict) of
               {ok, _} ->
                 ... do something ...
               not_found ->
                 ... do something else ...
           end.

      tests to see if a specific key Key is in the dictionary.

    When reading thousands of lines of code like this we begin to worry
about intentionality—we ask ourselves the question “what did the program-
mer intend by this line of code?”—by analysing the above three usages of
the code we arrive at one of the answers data retrieval, a search or a test.
    There are a number of different contexts in which keys can be looked
up in a dictionary. In one situation a programmer knows that a specific
key should be present in the dictionary and it is a programming error if
the key is not in the dictionary and the program should terminate. In
another situation the programmer does not know if the keyed item is in
the dictionary and their program must allow for the two cases where the
key is present or not.
    Instead of guessing the programmer’s intentions and analyzing the
code, a better set of library routines is:

      dict:fetch(Key, Dict) = Val | EXIT
      dict:search(Key, Dict) = {found, Val} | not_found.
      dict:is_key(Key, Dict) = Boolean
4.6. DISCUSSION                                                         111

   Which precisely expresses the intention of the programmer—here no
guesswork or program analysis is involved, we clearly read what was in-
tended.
   It might be noted that fetch can be implemented in terms of search
and vice versa. If fetch is assumed primitive we can write:

     search(Key, Dict) ->
         case (catch fetch(Key, Dict)) of
             {’EXIT’, _} ->
                 not_found;
             Value ->
                 {found, Value}
         end.

   This is not really good code, since first we generate an exception (which
should signal that the program is in error) and then we correct the error.
   Better is:

     find(Key, Dict) ->
         case search(Key, Dict) of
             {ok, Value} ->
                 Value;
             not_found ->
                 exit({find, Key}
         end.

   Now precisely one exception is generated which represents an error.
