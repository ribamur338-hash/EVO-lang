# Repair demonstration

The entry file deliberately contains a misspelled module member.

    python evo.py lint projects/repair/main.evo --hints
    python evo.py fix projects/repair/main.evo

The second command previews a diff without writing. Review it before running
`python evo.py fix projects/repair/main.evo --apply`, which edits this entry
file. The corrected program prints 36. Restore the original typo to repeat
the demonstration. The repair planner never executes the candidate.
