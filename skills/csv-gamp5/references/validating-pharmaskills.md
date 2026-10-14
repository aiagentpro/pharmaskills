# Validating PharmaSkills for your own use

PharmaSkills v1 is not validated software and is not 21 CFR Part 11 or EU Annex 11 compliant.
The project cannot validate it for you, because validation is specific to your intended use,
environment and procedures. To use it in a GxP-relevant workflow you do the following.

1. **Define intended use and GxP impact.** Write down which task (for example drafting a CSR
   section that a medical writer reviews) and what decisions depend on the output. If output is
   always reviewed by a qualified person, impact is usually medium or lower; record the reason.
2. **Assess the supplier.** It is open source (Apache-2.0) with no vendor service agreement.
   Assess the repository, release process, test and benchmark results, issue history and
   licence, and record what you rely on and what you do not.
3. **Pin and inventory.** Pin the PharmaSkills version and the dependency lock file, and
   inventory the model, skills and configuration used. Record the model identifier per run.
4. **Write requirements** (URS) for the functions you use, with acceptance criteria.
5. **Risk assess** each function (FMEA style): failure modes such as fabricated values, wrong
   numbers, missed sections, banner missing. Map each to a control and a test.
6. **Verify.** Run the shipped deterministic checks (`pharmaskills doctor`, `skills lint`,
   `eval run`, the tool accuracy suite) in your environment as installation evidence (IQ).
   Run operational tests (OQ) with your own synthetic or de-identified inputs against known
   answers. Run performance tests (PQ) on representative real documents with human review and
   record the defects found.
7. **Close Part 11 and Annex 11 gaps.** PharmaSkills provides no user management, e-signatures
   or full audit trail beyond its run manifest and `.history/` archive; keep records and
   signatures in your validated document or quality system, and define who reviews outputs.
8. **Control change.** Re-assess on every PharmaSkills release, dependency update and model
   change; re-run acceptance tests; keep a change record.
9. **Monitor.** Track output defects found in review, review a sample periodically, and define
   triggers for pausing use.
10. **Train and document.** Train users on the limits, the draft banner and the review duty;
    keep the validation summary report approved by QA before GxP use.
