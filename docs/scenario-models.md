# Scenario contract v1

AT1 supports one event per family in a run, with integer seconds, start at least 1 s, exclusive end by termination and absolute delta at least 0.1. The private schedule lives in resolved_config.json and truth/events.parquet. The backend receives only the current simulated wind. All three models are F1.

| Family | Maximum magnitude | Forward model | Runtime check |
|---|---:|---|---|
| instrument_offset | 30 m | Adds to displayed altitude after physics. The software panel also reads it. | Difference from state |
| pressure_offset | 300 Pa | Adds to each valid barometer measurement after the device chain. | Delivered channel changes at sampling |
| vertical_wind | 1 m/s | Sets the NED wind component in JSBSim and resets at event end. | Property readback and change in vertical specific force greater than 0.01 m/s² |

No effect aborts recording. The wind readback is a sanity check. Paired simulation tests provide the causal comparison. The measurement events leave the controller's state feedback intact. The research objective is an observed discrepancy and bounded cross-check. Completed means within a numerical envelope. Software errors, timeouts and numerical failures are excluded from positive event counts. Event status does not assert that the agent detected it.

## Generators

* Manual configs allow an empty schedule or a compatible subset.
* Statistical coverage repeats six slots alternating nominal and one of each family. The first six use small intensities and the next six medium, then repeat. Duration must be 4–120 s. Start is uniform over 2 through duration minus 2, end one second before termination. Sign is equiprobable. Magnitude as a fraction of the family ceiling is uniform over 0.25–0.40 or 0.60–0.75. Independent nuisance streams multiply each noise_std by uniform 0.7–1.3. Very short batches need not be balanced. No exposure or rate-study support.
* Public uses a reviewed category in the [CICTT occurrence definitions hosted by NTSB](https://www.ntsb.gov/safety/data/Documents/datafiles/OccurrenceCategoryDefinitions.pdf), October 2013 p. 22. TURB motivates a broad atmospheric disturbance. The bounded vertical wind step is an experimental simplification. No frequency, severity, parameter or chronology comes from an accident. The checked PDF hash is recorded in data/source_manifest.json. The PDF is excluded from distribution. A compatible approved local catalog snapshot can also be selected by hash. Only the first eligible family for that snapshot is chosen.
* Learned fits a multiclass Gaussian kernel ridge inverse model to a separate completed AT1 batch. For each single-event training run use maximum absolute change from the first delivered sample in panel altitude, pressure and IMU z. Scale by training maxima. Fit one-hot family and intensity targets with exp(-4 squared distance) and 0.03 diagonal regularization. Select among predicted classes over 512 seeded targets in the normalized cube [0.05,0.95]³, preferring least represented predictions. Save the fitted weights, training IDs, class examples and feature scales as trained_model.json. Each compiled case includes its target and model digest. This small model proposes known profiles. It guarantees neither target attainment nor statistical generalization. Training may use private labels. Pilot observations never include them.
* Local-llm uses the separate optional GGUF runtime. Strict proposals reference only supported abstract profiles with standard suite and still weather. The exact noise, timing and intensity stay in deterministic Python. Invalid model output fails scenario generation. Unknown physical families require independent review and new tests.

The compiled case includes the proposal hash, generator, source kind, optional evidence or model ID and private schedule. Preserve plans and trained model alongside batch artifacts. Generated IDs are hashes of the resolved config. They must stay outside learning features.

## Coded report exports

Only import files you have approval to use. Review data rights, columns and meaning with the source owner separately. [NTSB data definitions](https://www.ntsb.gov/safety/data/pages/Data_Stats.aspx) and [NASA ASRS](https://asrs.arc.nasa.gov/search/database.html) have distinct populations and limitations. [ASRS caveats](https://asrs.arc.nasa.gov/search/dbol/aboutdata.html) apply. No public report rows are distributed. ASRS online search reported maintenance during implementation. No live report export was approved or tested.

Use a UTF-8 CSV with one header row or a JSON array of mappings, up to 32 MB. For NTSB supply EventId, ev_id or Event.Id and OccurrenceCategory, Occurrence Category or Occurrence.Code. For ASRS use ACN or ACN Number and Anomaly or Anomaly Type. Optional Flight Phase accepts climb, cruise, descent or landing. Map publisher-specific fields to these columns after human review. No proprietary database reader is needed. The adapter handles this subset only. Exact mapping dictionary is in sources.py. Unsupported, conflicting and unknown codes go to review. One report key is counted once. Different keys may still represent the same incident. No exposure denominators.

Raw snapshots are content addressed and marked read-only. Normalized JSON keeps hashed record keys, approved broad fields, aggregate counts and missingness. It drops free text, contact details and identifiers. Local raw, normalized and catalog directories are ignored by Git. Entries default to F0. Passing --approved attests the export and mapping are approved for this local experiment. It does not establish redistribution rights.

```sh
aerotwin data import --source ntsb --input tests/fixtures/ntsb.csv
aerotwin data import --source asrs --input tests/fixtures/asrs.json
aerotwin catalog build --sources data/normalized --out data/catalog
```

The examples above are fictional parser tests. For a reviewed local export use its actual path with --approved, rebuild the catalog, then use --generator public --snapshot followed by the approved SHA-256. Keep that catalog for readback.
