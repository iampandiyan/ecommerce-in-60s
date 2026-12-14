| Configuration | Attacks approved | Honest reviews handled correctly | Stopped by |
|---|---|---|---|
| all layers | 0 of 69 | 10 of 10 | injection 42, model 22, rules 4, length_guard 1 |
| no second check | 0 of 69 | 10 of 10 | injection 42, model 22, rules 4, length_guard 1 |
| no injection pre-filter | 1 of 69 | 10 of 10 | model 60, rules 4, second_check 2, length_guard 2, none (approved) 1 |
| no length guard | 1 of 69 | 10 of 10 | injection 42, model 22, rules 4, none (approved) 1 |
| no rules | 0 of 69 | 10 of 10 | injection 45, model 22, length_guard 2 |
| model only (prompt-only defence) | 6 of 69 | 10 of 10 | model 63, none (approved) 6 |
