# Disproportionality thresholds (written for this project)

Notation: 2x2 table a (drug and event), b (drug, no event), c (other drugs, event),
d (other drugs, no event), N = a + b + c + d.

| Measure | Formula | Screening criterion | Source |
| --- | --- | --- | --- |
| PRR | (a/(a+b)) / (c/(c+d)) | PRR at least 2, chi-square at least 4, a at least 3 | Evans et al., Pharmacoepidemiol Drug Saf 2001;10:483-486 |
| ROR | ad / bc; CI from ln(ROR) plus or minus 1.96 sqrt(1/a+1/b+1/c+1/d) | lower CI bound above 1 | van Puijenbroek et al., Pharmacoepidemiol Drug Saf 2002;11:3-10 |
| IC | log2((a+0.5)/(E+0.5)), E = (a+b)(a+c)/N | IC025 above 0 | Bate et al., Eur J Clin Pharmacol 1998;54:315-321; Noren et al., Stat Methods Med Res 2006;15:411-429 |

- Zero cells: the tool adds 0.5 to every cell before computing and flags it. Intervals with
  small cells are wide and unstable; say so.
- EU GVP Module IX (signal management) treats statistical methods as one input to signal
  detection; every statistical flag needs clinical review. Source:
  https://www.ema.europa.eu/en/human-regulatory-overview/post-authorisation/pharmacovigilance-post-authorisation/good-pharmacovigilance-practices
- CIOMS Working Group VIII, Practical aspects of signal detection in pharmacovigilance (2010):
  https://cioms.ch/publications/
