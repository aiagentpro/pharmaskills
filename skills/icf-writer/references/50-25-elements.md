# Elements of informed consent, 21 CFR 50.25

Written for this project from the public text of 21 CFR 50.25
(https://www.ecfr.gov/current/title-21/chapter-I/subchapter-A/part-50/subpart-B/section-50.25).
Verify against the current eCFR text; wording and numbering can change.

## Basic elements, 50.25(a)

| Element | Content, in short |
| --- | --- |
| (a)(1) | Statement that the study involves research; purposes; duration; procedures; experimental procedures identified |
| (a)(2) | Reasonably foreseeable risks or discomforts |
| (a)(3) | Reasonably expected benefits |
| (a)(4) | Appropriate alternative procedures or courses of treatment |
| (a)(5) | Confidentiality of records and the possibility of FDA inspection |
| (a)(6) | For more than minimal risk: compensation and medical treatment for injury |
| (a)(7) | Whom to contact about the research, subjects' rights and research-related injury |
| (a)(8) | Participation is voluntary; refusal or withdrawal without penalty or loss of benefits |

## Additional elements, 50.25(b), when appropriate

(b)(1) unforeseeable risks including to an embryo or fetus; (b)(2) termination by the
investigator without consent; (b)(3) additional costs; (b)(4) consequences of withdrawal and
orderly termination; (b)(5) significant new findings; (b)(6) approximate number of subjects.

## Clinical trial registration statement, 50.25(c)

For applicable clinical trials, the consent document must include the statement that a
description of the trial will be available on ClinicalTrials.gov, as required by US law, and that
the site will not include identifying information. Use the wording in the eCFR text. This
element is not checked by the tool; verify it by reading.

## What `pharmaskills docs check-icf` does

It looks for wording evidence for (a)(1) to (a)(8) and (b)(1) to (b)(6) (headings and keyword
groups, editable with `--elements-file`) and, when the text mentions a placebo, for an
explanation of randomisation and of the chance of each group. It cannot judge whether the
content is adequate, correct for the study, or understandable. A reviewer does that.
