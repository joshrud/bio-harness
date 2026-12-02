---
name: pk-pd
description: "Pharmacokinetics and pharmacodynamics: concentration-time profiles, non-compartmental analysis (Cmax, AUC, half-life, clearance), dose proportionality, exposure-response."
---
# PK / PD

1. Profiles: `pk_profile` (time, conc, group = dose, subject for spaghetti), log y.
2. NCA: `pk_nca` (subject, time, conc, dose, group) -> per-subject Cmax, Tmax, AUClast, AUCinf, t1/2, CL/F, Vz/F with lambda_z diagnostics and flags (%extrap > 20%, adj R² < 0.8); `results.<name>_summary` has geometric means and CV% per group; the summary includes a power-model dose-proportionality slope.
3. Plot parameters: `boxplot` of AUC by dose (log y), `scatter` of AUC vs dose (log-log).
4. Exposure-response: join exposure (AUC/Cmax) to response; `scatter` + `correlation`, `regression` (logistic for binary response), `dose_response` (Emax) for continuous effects.

Use actual sampling times when available. BLQ handling: pre-dose BLQ = 0, others missing, unless the protocol says otherwise; say what was done. Population PK modelling is upstream (NONMEM, Monolix, nlmixr2).
