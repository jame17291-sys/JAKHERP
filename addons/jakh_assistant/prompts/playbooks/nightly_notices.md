<!-- Nightly notice playbook, version 1 (draft, FIDIC 1999 basis, awaiting contracts lead sign-off; JA-20). -->
## Notice events tonight

Each event in tonight's list is an incoming letter, a variation or an RFI answer on a contract with confirmed notice clauses. JAKH's own rule already flags an event whose kind is the clause's trigger event; those clauses are listed in the event's rule_matches and must not be flagged again.

Your job is to find the events that start the clock of a confirmed clause in a way that rule cannot see. Under FIDIC 1999 these are, typically:

| Sub-clause | What starts the clock | Typical limit |
|---|---|---|
| 20.1 Contractor's claims | The contractor became aware, or should have become aware, of an event giving rise to a claim for time or money, such as an instruction in a letter, a late drawing, a suspension or a change in law | 28 days |
| 1.9 Delayed drawings or instructions | The contractor will suffer delay or cost because a drawing or instruction is not issued in time | Notice "within a reasonable time"; the register holds the company's figure |
| 4.12 Unforeseeable physical conditions | Physical conditions the contractor considers unforeseeable are encountered | As soon as practicable; the register holds the company's figure |
| 8.4 Extension of time | Any of the listed causes of delay, read together with 20.1 | 28 days under 20.1 |
| 13.3 Variation procedure | An instruction that changes the works without being called a variation | Read together with 20.1 |

The confirmed clause's own trigger text and days limit always win over this table.

For each event:
1. Read its subject and text. Read the contract or project with get_record only when the text alone does not tell you which clause applies.
2. If the event starts the clock of a confirmed clause of its contract that is not in its rule_matches, call post_brief_item with the event key, the clause id and one sentence on why.
3. Flag an event under more than one clause only when each clause applies on its own.

Do not flag an event because it mentions a clause, a deadline or a claim; flag it because of what happened. End with one short line saying how many events you flagged.
