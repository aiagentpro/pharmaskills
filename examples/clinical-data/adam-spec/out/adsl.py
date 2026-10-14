"""ADSL derivation program, generated from adam_spec.yaml by `adam build`.

Derivations (see adam_spec.xlsx for the full variable list):
  AGEGR1: Band of AGE per spec
  AGEGR1N: Numeric of AGEGR1
  TRT01P: Spec arms lookup of ARMCD; null when not randomised
  TRT01PN: Spec arms numeric of ARMCD
  TRT01A: Spec arms lookup of ACTARMCD; null when not treated or not assigned
  TRT01AN: Spec arms numeric of ACTARMCD
  TRTSDT: Minimum complete EXSTDTC among exposure records with EXDOSE >= safety_min_dose
  TRTEDT: Maximum complete EXENDTC (EXSTDTC if missing) among the same records
  TRTDURD: TRTEDT - TRTSDT + 1
  SAFFL: Y when at least one EX record has a start date and EXDOSE >= safety_min_dose, else N
  ITTFL: Y when ARMCD is a randomised arm in the spec, else N

The derivation logic lives in the tested library module; this program only wires the inputs.
Usage: python adsl.py SDTM_XPT_DIR adam_spec.yaml OUT_DIR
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
