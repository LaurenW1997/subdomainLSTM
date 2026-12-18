README_2 (18 December 2026, later the same day): one decision and one correction to README.txt

Decision. The mapping model of Louisiana100m that goes online is the one with Tropical Storm Bertha in the training
(models/louisiana100m/mapping_model_with_bertha/, with the water tie made for it). Yixuan decided this on 18 December 2026.
It is the default of make_forecast_time.sh, so nothing has to be set. The sentence of README.txt, section 4, "Which of the two
goes online is for Yixuan to say" is settled by this. mapping_model_without_bertha/ stays in the folder for comparison only
(LOUISIANA_MODEL=without_bertha); it is the one the trial on sv7 used from 5 to 15 December 2026.

Correction. README.txt, section 2, says that nothing is written into this folder. Python writes its __pycache__ folders into
code/ when the folder is writable (it did so during the checks). Nothing else is written; with a read-only copy nothing at all.
