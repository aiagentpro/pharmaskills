"""ADAE derivation program, generated from adam_spec.yaml by `adam build`.

Derivations (see adam_spec.xlsx for the full variable list):
  AESEVN: Spec severity map (MILD 1, MODERATE 2, SEVERE 3 by default)
  ASTDT: Complete date; partial dates imputed per spec partial_start (conservative: first dose date when it falls inside the partial period, else first day)
  ASTDTF: D day imputed, M month and day imputed, null when complete
  AENDT: Complete date; partial dates imputed per spec partial_end; null when ongoing
  AENDTF: D day imputed, M month and day imputed, null when complete
  ASTDY: ASTDT - TRTSDT + 1 when ASTDT >= TRTSDT, else ASTDT - TRTSDT
  AENDY: Same rule as ASTDY applied to AENDT
  ADURN: AENDT - ASTDT + 1
  ADURU: DAYS when ADURN is present
  TRTEMFL: Y when TRTSDT <= ASTDT <= TRTEDT + followup_days; missing ASTDT follows missing_start_is_emergent; blank when not treated
  AOCCFL: Y on the first treatment-emergent record per subject ordered by ASTDT, AESEQ

The derivation logic lives in the tested library module; this program only wires the inputs.
Usage: python adae.py SDTM_XPT_DIR adam_spec.yaml OUT_DIR
"""

import sys
from pathlib import Path

from pharmaskills.adam.build import derive_all, load_sdtm, write_outputs
from pharmaskills.adam.spec import load_spec

if __name__ == "__main__":
    sdtm_dir, spec_file, out_dir = (Path(a) for a in sys.argv[1:4])
    spec = load_spec(spec_file)
    frames = load_sdtm(sdtm_dir)
    write_outputs(derive_all(frames, spec), Path(out_dir), spec, frames)
