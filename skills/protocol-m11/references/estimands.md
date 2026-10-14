# Estimands: five attributes

Written for this project. Source: ICH E9(R1) Addendum on estimands and sensitivity analysis in
clinical trials (https://www.ich.org/page/efficacy-guidelines), section A.3 on the estimand and
its attributes (verify the subsection number against the current text).

| Attribute | Question it answers | Typical wording |
| --- | --- | --- |
| Population | Which participants is the question about? | "adults with ..., randomised and treated" |
| Treatment | Which conditions are compared? | "A added to background B versus placebo added to B" |
| Variable | What is measured per participant? | "change from baseline in X at week N" |
| Intercurrent events | What happens after randomisation that affects the variable, and how is each handled? | strategy per event |
| Population-level summary | How are variable values compared? | "difference in means with 95 percent CI" |

**Strategies for intercurrent events** (ICH E9(R1) section A.3.2 as we read it): treatment
policy, hypothetical, composite variable, while on treatment, principal stratum. Name the event
and the strategy together ("rescue medicine: hypothetical").

**Checker input convention.** One heading per primary endpoint beginning "Primary endpoint:"
followed by lines labelled Population, Treatment, Variable (or Endpoint), Intercurrent events
and Population-level summary (or Summary measure). A table with the attribute in the first
column and the description in the second also works. YAML input uses `endpoints` and
`estimand`. A `[DATA NEEDED]`, TBD or empty value counts as missing.

**Do not** choose the strategy for an intercurrent event on the sponsor's behalf without
flagging it for statistician and clinician confirmation.
