# Training addendum

Recorded before fitting, after diagnostic collection. Use one live episode per initialization and objective per round. Update once per scored transition after the initial 64-record buffer fills. Carry pending updates forward. The inherited 250-update target interval exceeds the expected total per short fit. Use a 40-update copy interval for all six live fits, with 250 as a matched fixed-log sensitivity check. These two settings override the inherited defaults in design.json. The resolved settings and both protocol hashes are in plan.json.

The observable and privileged fits share the exogenous workload, architecture, random initialization and exploration seed. Distinct actions can change their subsequent histories. The original fit 37 reference is run frozen on the same validation scenarios. Its training budget and data differ, so differences from it cannot isolate a reward effect.
