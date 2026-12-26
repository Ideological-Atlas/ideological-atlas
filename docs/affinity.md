# Affinity

There are two calculations, on purpose.

| Comparison | Code | Aim |
| --- | --- | --- |
| Two people | `services/affinity.py` | Show common ground, so it falls gradually |
| A person or a profile with a profile of the catalogue | `services/idea_affinity.py` | Tell ideologies apart, so clashes take away |

## Why the catalogue has its own

Until 26 December 2026 both used the gradual one. Two profiles picked at random shared 62 % on average,
so nearly the whole catalogue looked "compatible". For moderate left-wing or centre profiles, none of the
494 comparable profiles fell below 30 %, and Falangism, British fascism and Leninism were all between
55 % and 60 %.

- Each question goes from 100, the same answer, to -100, 140 points away or more. At 70 points it is 0.
  What the margins accept counts half, as between two people.
- It weighs 50 plus the strength of the stance of the profile, so a firm one counts up to three times as
  much as one in the middle. Between two profiles the weight is the average of both.
- Context answers move the result 10 points at most, both ways. They used to add up to 15.
- The result never goes below 0, and it still uses a single level.
- The percentage of each single question keeps the gradual calculation: it only tells how close both
  answers are.

| Compared as if they were visitors, last level | Before | After |
| --- | ---: | ---: |
| Social democracy with Falangism | 48 % | 11 % |
| Social democracy with British fascism | 62 % | 26 % |
| Liberalism with Leninism | 30 % | 0 % |
| Falangism with Fascism | 98 % | 95 % |
| Social democracy with Progressivism | 100 % | 100 % |

To change the constants, measure the whole catalogue again: opposite families should stay under 30 % and
profiles of one family should keep around 80 % or more.
