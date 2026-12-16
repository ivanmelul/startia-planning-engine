# Integrations with existing systems

Many solutions bring data from a system the client already runs: an ERP, an
MRP, accounting, a warehouse or sales system, a database another team owns,
or the files one of them exports. That border is where a solution usually
breaks: the data does not mean what everyone assumed, it changes after it
was read, or the source changes shape without warning. This guide makes the
border explicit before the first line of code, and keeps it checked after.

## When this applies

When the solution reads data from, or writes data to, a system it does not
own. Also when the solution offers an interface that another system calls
(last section). One guide per project; each system gets its own answers.

**No connection before the «sí».** Until the proposal is approved with that
read declared, the agent never connects to the client's system, not even to
take a sample: the client hands the sample over as a file. A credential
offered during the interview is noted by name and not used.

## The questions, per system

They go into the interview with the same rule: one question per message,
concrete, answered in one or two sentences, about the situation and not
about technology. Whatever the real sample can show (encoding, decimal
separator, date format, duplicate keys, how empty values look) is read from
the sample, not asked. For each system:

1. **Which system and who owns it**: who can answer questions about the
   data and who grants access.
2. **How the data comes out today**: a programming interface, a read-only
   database view, a scheduled export file, a manual export. Prefer what
   already exists; do not ask the client to build an interface.
3. **Which data**, with a real sample: a few days of the real export,
   handed over as a file and saved as raw material outside git. If it
   carries personal or commercially confidential data (costs, margins,
   prices, customers), it is anonymized before it reaches the agent.
4. **How often, and how fresh** it has to be; what happens when the source
   is down or late.
5. **Changes after the fact**: whether records are updated or deleted after
   the fact (a corrected invoice, a period that reopens, a cancelled order).
6. **Meaning of the values** the sample cannot show: units of measure,
   currency, time zone, and whether an empty value means zero, unknown or
   not applicable.
7. **Codes that change**: product codes, cost centers, warehouses; who keeps
   the mapping when the source adds or renames one.
8. **Volume and load on the source**: rows per load and size of the
   history; when the solution may read (a window outside peak hours), and
   whether there is a copy or replica to read from instead of the live
   system.
9. **Access**: a read-only account, who issues it, the name of the variable
   or secret that will hold it (never its value), and whether the vendor's
   terms allow reading the database directly.
10. **Tolerance**: how many wrong records the business accepts in one load
    before it should stop and keep yesterday's data, and who is told, by
    what means.
11. **Writing back**: does the solution ever change data in that system? If
    it does, see «Read without touching».

Answers the person does not know go to «Qué falta del cliente». A system
without a real sample yet is `[supuesto]` everywhere it is used.

## In the proposal

Each system is one entry in «Herramientas y datos»: the system, how the data
comes out, read or write, how often, the reading window, the name of the
credential, and how a stopped load is told to someone (the solution's own
screen or log, or a message channel, which is then an external effect
declared there too). Writing back to a system is an external effect,
declared there like any other. The folder of the code that reads the system
is a zone; it is also a sensitive path when what it reads carries personal
data, and the code that writes back always is (rule 5 of the skill).

## The data contract

The first work item that touches a system writes its contract, before the
code that reads it: one machine-readable file per system, in the standard
format the project's language can validate (a record schema for rows and
files; the interface's own description standard when the source already
publishes one). Next to the fields it states what the interview and the
sample showed: the source and how the data is extracted, the key, how
often, units and currency, time zone, encoding, what empty means, the
expected volume, the reading window, and the share of rejected records
that stops a load (question 10). What was not settled is marked as open in
the contract, not guessed; a load with an open threshold does not run.

Changing the contract later is a work item of its own, and its fixture and
tests change with it.

## Tests that can fail

- **A fixture**: a small sample derived from the real one, synthetic or
  anonymized, in the repository; the real sample stays outside git, in the
  project's data folder listed in its file inventory. It carries the edge
  rows the interview and the sample showed: an empty value, a zero, a
  duplicate key, a deleted record, a character in a legacy encoding, a date
  at a time-zone change.
- **The contract test**: the fixture passes the contract, and a broken row
  (a missing field, a wrong type, an unknown code) is rejected. Each of
  these tests is seen failing before the reading code makes it pass.
- **The external truth**: the source system is the external truth of the
  work item (the `-EXT` criterion of `PROJECT_PRACTICES.md` in INGOL, which
  the project names). The client exports, from the source's own report, the
  totals for the period and filters of the real sample, as a file kept with
  it. A test compares the solution's totals over the real sample with that
  file; it runs locally, because both stay outside git, and the result page
  records its output. Where the fixture keeps the real figures, the same
  comparison also runs in the repository.

## Checking every load

The running solution checks each record against the contract before using
it. A record that breaks it is set aside with its reason, never loaded
silently and never fixed by guessing. If the share set aside passes the one
the contract states, the whole load stops, the person responsible is told
by the declared means, and the last good data stays in use. Every load
records when it ran and how many records it read, loaded and set aside.

Running the same load twice gives the same result, without duplicates, and
the raw extract of each load is kept (for as long as the contract says), so
the figures of a past date can be rebuilt after the source corrects or
reopens a period. This check guards data, so it gets the testing depth of a
guarded zone.

## Read without touching

Access to an existing system is read-only by default: a read-only account
and read-only queries, inside the reading window, even when the person
offers broader access. Writing back happens only when the proposal declares
it and the work item's contract names it; that code is a sensitive path and
gets the security review, it is tried first against a test copy of the
system, it can be repeated without changing the result twice, and the
contract says how a wrong write is undone. Tests never reach the real
system: they use the fixture, and the comparison with the external truth
uses the files the client handed over.

## If the solution offers an interface

The same in the other direction. The interface is described in its standard
machine-readable form before the code, and a contract test checks the
solution's real answers against it, including the error answers (a request
too large, a wrong format, too many requests, a missing permission).
