# Phase 1, first schedule (archived)

lr patience 30, stopping patience 100, max 3,000 epochs. Stopped after 4 runs: the
learning rate dropped too early (3 x 192 ended worse than 3 x 128, still improving).
The 4th run (3 x 192) finished after the last push, so only its row from the notebook
is known: val loss 2.445e-06, PDE rel. error price 0.086 %, delta 0.612 %, gamma
8.784 %. Its files are in the old Drive folder options_pricing_nn.
