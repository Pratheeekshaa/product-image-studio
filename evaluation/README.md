# Evaluation protocol

Do not fill labels using the model being evaluated. Have reviewers label reference/output pairs independently.
Use a development group to choose settings, and different product IDs for testing. Keep all variants of a product in one split.

Compare raw inpainting, product restoration, and restoration plus selection using the same seeds and candidate budgets. The notebook saves both raw and restored candidates. A selection failure (none acceptable) must be reported, not discarded.

Use `annotations.csv` for per-rule outcomes. Run `python evaluation/evaluate.py your_labels.csv`.
`false_acceptance_rate` is violating examples incorrectly passed / all known violating examples.
Review and not-evaluated rates are separate. Recall treats deferred violations as not automatically detected; decided accuracy excludes deferrals. Compare systems at similar review rates.

Also collect blinded human ratings for scene integration, product identity and aesthetic preference, plus elapsed time, number of designer edits, and generation settings. There is no claim of improved sales.

Pixel similarity alone is not an adequate metric when the source product is pasted back. Evaluate boundary errors, incorrect shadows, occlusion, and scene support as well.

No study results are included. This repository is an experimental application, not evidence that any proposed method is novel or superior.
