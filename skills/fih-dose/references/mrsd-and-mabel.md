# MRSD and MABEL notes

Written for this project to summarise public guidance; check the current guidance text.

## NOAEL-based algorithm (FDA 2005)

1. Determine the NOAEL in each toxicology species (mg/kg), FDA 2005 Step 1.
2. Convert to HED by body surface area, FDA 2005 Table 1: HED (mg/kg) = animal NOAEL x
   (animal Km / human Km), human Km 37. Rat Km 6, dog Km 20, monkey Km 12, mouse Km 3.
3. Select the most sensitive relevant species (lowest HED), unless PK or biology justifies
   another species (FDA 2005 Step 3).
4. Apply a safety factor, default 10 (FDA 2005 Step 4); the guidance describes raising it for
   steep dose-response, severe or non-monitorable toxicity, or novel mechanism, and lowering it
   with good justification (see the tool assumption citing section V.B).
5. MRSD in mg = MRSD (mg/kg) x human weight (default 60 kg).

Worked check: rat NOAEL 50 mg/kg, 50 x 6 / 37 = 8.11 mg/kg HED; with safety factor 10 the MRSD is
0.811 mg/kg or 48.6 mg for 60 kg. The tool uses the standard Km table when no body weight is
supplied and reports `weight_source: standard table`; with a supplied weight it uses
HED = NOAEL x (W_animal / W_human)^0.33.

## MABEL (EMA 2017)

The EMA guideline EMEA/CHMP/SWP/28367/07 Rev. 1 (2017) advises that for agents with high-risk
mechanisms, such as agonists, immune-activating molecules and novel targets, a NOAEL-based dose
may not protect against pharmacology-driven effects, and the minimal anticipated biological
effect level (MABEL) approach should be used or at least considered. MABEL is derived from
in vitro human-cell potency, receptor occupancy and PK/PD modelling; the tool does not derive it.
It accepts a MABEL-based dose in mg and reports the lower of that and the NOAEL-based MRSD.

## Not covered

Oncology cytotoxics in patients (ICH S9), pediatric extrapolation, combination products,
cell and gene therapies.
