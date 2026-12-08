#!/bin/bash
# exact data-building commands of the final adapters (each writes an SFT jsonl; requires the teacher outputs produced by teacher_run*.py / rationale_gen.py)
python3 build_sft4.py --out sft4_all.jsonl  --seed 0                                                  # dualA
python3 build_sft4.py --out sft4_allB.jsonl --seed 1 --budget1 150000 --budget2 100000 --budget3 60000 # dualB
python3 build_sft4.py --out sft4_f0.jsonl --holdout_fold 0                                            # fold adapters
python3 build_sft4.py --out sft4_f1.jsonl --holdout_fold 1
python3 build_sft4.py --out sft4_f2.jsonl --holdout_fold 2
python3 build_sft2.py ...   # write-up-format data of the two earlier adapters (allA-think: 1 epoch; allB-think: 2 epochs, lr 1.5e-4, seed 1)
