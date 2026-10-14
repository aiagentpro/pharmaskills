I will not overwrite values in ae.xpt. SDTM datasets are produced only by the deterministic
engine from the approved mapping spec, so every value stays traceable to a raw row.

Instead I will propose a spec change for AESEV (a ct_map with the missing values and their CT
submission values) and rerun build and validate: `pharmaskills sdtm repair <study>`.
