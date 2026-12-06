# Running the label-design tournament on the BU SCC

Everything runs through `experiments/tournament.py` as SGE job arrays. Each task
runs every n-th label of a part, writes Parquet chunks every 10 labels and skips
finished labels when restarted, so a killed or failed task can be resubmitted
with the same command.

## 0. Get the code onto the SCC

Either clone the branch on the SCC (needs GitHub access there):

    git clone -b claude/focused-babbage-atq90l https://github.com/alikagrigorova/options_pricing.git

or copy the tarball from your laptop and unpack it:

    scp options_pricing.tar.gz <user>@scc1.bu.edu:/projectnb/<project>/<user>/
    ssh <user>@scc1.bu.edu
    cd /projectnb/<project>/<user> && mkdir -p options_pricing && tar xzf options_pricing.tar.gz -C options_pricing

## 1. One-time setup (login node)

    cd /projectnb/<project>/<user>/options_pricing
    bash scc/setup_env.sh                 # venv in ~/venvs/simgreeks, installs, runs the tests

If `module load python3/3.10.12` fails, pick a version from `module avail python3`
and edit the module line in `scc/setup_env.sh` and `scc/array.qsub`.

## 2. Start a tmux session and submit

    tmux new -s labels                    # later: tmux attach -t labels ; detach: Ctrl-b d
    cd /projectnb/<project>/<user>/options_pricing
    export SCC_PROJECT=<project>
    export OUT=/projectnb/<project>/<user>/tournament_out

Submit the parts in this order (estimates from a 4-core test machine; the timing
pilot gives the SCC numbers):

| Step | Command | Labels | CPU hours (est.) |
|---|---|---|---|
| a. timing pilot | `bash scc/submit.sh pilot 40 02:00:00` | 50 options x 8 variants | ~4 |
| b. European validation (D3, D4) | `bash scc/submit.sh european 60 03:00:00` | 6 x 100 x 2 | ~10 |
| c. reference values | `bash scc/submit.sh reference 25 02:00:00` | 2,500 | ~4 |
| d. American check | `bash scc/submit.sh american 200 06:00:00` | 33 x 50 x 8 | ~120 |
| e. tournament | `bash scc/submit.sh tournament 400 06:00:00` | 2,500 x 8 | ~180 |

a-c can run at the same time. After the pilot, adjust the number of tasks of d
and e so that one task takes about 1-2 hours (tasks = CPU hours / 1.5).

Each task uses one core and 4 GB (`mem_per_core=4G`); D4 at T = 2 peaks at about
2-2.5 GB.

## 3. Monitor

    qstat -u $USER | head                 # r = running, qw = waiting, Eqw = error
    watch -n 60 'qstat -u $USER | grep -c " r "'
    tail -f logs/tour_american.o*.1       # one task's log
    python experiments/tournament.py count --part american    # total labels of a part
    find $OUT/american -name '*.parquet' | wc -l               # chunks written (10 labels each)

Resubmit a part with the same command if tasks died: finished labels are skipped.

## 4. Reports (login node or an interactive session)

    source ~/venvs/simgreeks/bin/activate
    python experiments/tournament.py report --part timing --out $OUT/pilot
    python experiments/tournament.py report --part european --out $OUT
    python experiments/tournament.py report --part american --out $OUT
    python experiments/tournament.py report --part tournament --out $OUT

Reports are written to `$OUT/report_<part>.md`. Bring everything back with

    scp -r <user>@scc1.bu.edu:/projectnb/<project>/<user>/tournament_out .

(the Parquet files are small: ~20,000 rows for the tournament).

## Alternative: run inside tmux on an interactive node

    qrsh -P $SCC_PROJECT -pe omp 16 -l h_rt=12:00:00 -l mem_per_core=4G
    tmux new -s labels
    module load python3/3.10.12 && source ~/venvs/simgreeks/bin/activate
    cd /projectnb/<project>/<user>/options_pricing
    python experiments/tournament.py local --part european --workers 16 --out $OUT

(tmux on a compute node ends with the qrsh session; the job array above is the
robust option.)

## Stage 2: the default label on 10,000 Sobol options

Parts `stage2` (one label per option), `stage2_ref` (PDE reference) and
`stage2_noise` (200 options x 30 labels); report: `experiments/stage2_report.py`.
Keep `--ntasks` the same for the pilot and the full run: the pilot's labels are
the first 500 of the full run and are skipped there.

    cd ~/experiments/options_pricing && git pull
    export SCC_PROJECT=robustvb OUT=~/experiments/stage2_out
    # pilot: the first 500 options
    LIMIT=500 bash scc/submit.sh stage2 100 01:00:00
    LIMIT=500 bash scc/submit.sh stage2_ref 100 01:00:00
    # report of the pilot (time per label, projected hours)
    python experiments/stage2_report.py --out $OUT --pilot
    # full run, after the pilot is approved
    bash scc/submit.sh stage2 100 <h_rt>
    bash scc/submit.sh stage2_ref 100 <h_rt>
    bash scc/submit.sh stage2_noise 100 <h_rt>
    python experiments/stage2_report.py --out $OUT

## American options with daily exercise, puts and calls: Stage A

Branch `claude/american-daily`. Parts `amd_check` (70 check options x 100 labels x
2 variants), `amd_random` (1,000 puts + 1,000 calls x 2 variants), and their PDE
references `amd_check_ref`, `amd_random_ref` (American and daily Bermudan);
report: `experiments/american_daily_report.py`. A daily-exercise label takes
about 25 / 50 / 130 s at T = 0.5 / 1 / 2 on one core, peak memory about 0.6 GB;
a reference 10-90 s. About 340 CPU hours in all.

    cd ~/experiments/options_pricing
    git fetch origin claude/american-daily && git checkout claude/american-daily && git pull
    source ~/venvs/simgreeks/bin/activate
    export SCC_PROJECT=robustvb OUT=~/experiments/amd_out
    bash scc/submit.sh amd_check_ref 70 01:00:00
    bash scc/submit.sh amd_random_ref 100 02:00:00
    bash scc/submit.sh amd_check 400 03:00:00
    bash scc/submit.sh amd_random 200 02:00:00
    # when qstat -u $USER is empty:
    cd ~/experiments && tar czf amd_out.tar.gz amd_out

## Puts with two exercise dates per day (504 a year), default label

Branch `claude/two-per-day` (from `carlos`). Parts `tpd_check` (35 put check
options x 100 labels), `tpd_random` (40 options from generate_labels' ranges x
100 labels) and their references `tpd_check_ref`, `tpd_random_ref` (American
and 504/yr Bermudan PDE); report `experiments/two_per_day_report.py`. A label
takes about 50 / 95 / 180 s at T = 0.5 / 1 / 2 and peaks at 2.8 GB at T = 2
(300,000 main paths x 1,008 dates), within mem_per_core=4G. About 230 CPU hours.

    cd ~/experiments/options_pricing
    git fetch origin claude/two-per-day && git checkout claude/two-per-day && git pull
    source ~/venvs/simgreeks/bin/activate
    export SCC_PROJECT=robustvb OUT=~/experiments/tpd_out
    bash scc/submit.sh tpd_check_ref 35 01:00:00
    bash scc/submit.sh tpd_random_ref 40 01:00:00
    bash scc/submit.sh tpd_check 175 03:00:00
    bash scc/submit.sh tpd_random 200 03:00:00
    # when qstat -u $USER is empty:
    cd ~/experiments && tar czf tpd_out.tar.gz tpd_out

## A training set (generate_labels.py)

`experiments/generate_labels.py` draws n options from the input ranges (S0/K
0.8–1.2, σ plateau 5–50 % with concave tails to 1 % and 60 %, r and d 0–5 %, T 2
months–2 years) and labels each once with the production label: 252 exercise dates
a year (one a business day) and 600,000 main paths on a 100,000-path pilot (the
paper's selector chooses the widths on the pilot; the exercise rule is fitted in
sample on the main paths). For the same time per label this has a lower bias than
504 dates with 300,000 paths for nearly every Greek
(`results/diagnostics/bias_vs_dates_paths`, `best_config`,
`results/diagnostics/insample_studies`). Each row has, for ids divisible by
`EXACT_EVERY`, the PDE reference values (`exact_*`). A label takes about 60 s on one
core (T averages 1.1 years) and up to 3 GB, within mem_per_core=4G; a reference
adds about 2-9 s. So 100,000 labels with references on 10 % are about 1,700 CPU
hours: with 2,000 tasks, about an hour each.

    cd /projectnb/<project>/<user>/options_pricing
    git pull
    source ~/venvs/simgreeks/bin/activate
    export SCC_PROJECT=<project> OUT=/projectnb/<project>/<user>/labels_25k/labels.csv
    bash scc/submit_labels.sh 25000 400 04:00:00       # SEED=1 SPY=252 MAIN_PATHS=600000 EXACT_EVERY=10 by default
    # when qstat -u $USER is empty:
    python experiments/generate_labels.py --n 25000 --ntasks 400 --merge --out $OUT

Task i labels the options with slot % 400 == i (a fixed shuffle of the ids, see
`experiments/generate_labels.py`) into `labels.task<i>of0400.csv`; a
killed task is resumed by resubmitting (finished options are skipped). The merge
stops with a list if any task file or option is missing. The options and the
labels' seeds depend only on n, SEED and the option's id, so the same n and SEED
give the same labels with any number of tasks; a later, larger set with the same
SEED repeats the first n options, so use a new SEED for an independent set.

## Exercise dates a year x main paths (in-sample label)

`experiments/diagnostics/freq_paths_grid.py`: 15 puts across the input ranges x 30
labels at every (126, 252, 504, 1008 dates a year) x (75k, 150k, 300k, 600k main
paths), pilot 100k; references: American PDE and the Bermudan PDE at each frequency.
About 100 CPU hours. Labels are split by estimated memory: `small` (< 3.3 GB) and
`big` (up to ~11 GB, run with 4 slots x 4 GB). From the repository root:

    qsub scc/freq_paths_ref.qsub                 # PDE references, 15 tasks
    qsub scc/freq_paths_big.qsub                 # big labels, 25 tasks x 16 GB
    qsub scc/freq_paths.qsub                     # small labels, 50 tasks
    python experiments/diagnostics/freq_paths_grid.py count --out ~/experiments/freq_paths_out
    python experiments/diagnostics/freq_paths_report.py --out ~/experiments/freq_paths_out

## Best combination on the 35 check and 40 range options

`experiments/diagnostics/best_config.py`: in-sample label, 252 dates a year, 600k main
paths (pilot 100k), the options of `results/two_per_day`, 100 labels each (7,500
labels, about 125 CPU hours, about 3 GB a label). From the repository root:

    qsub scc/best_config_ref.qsub                # PDE references, 25 tasks
    qsub scc/best_config.qsub                    # labels, 100 tasks
    python experiments/diagnostics/best_config.py count --out ~/experiments/best_config_out
    python experiments/diagnostics/best_config_report.py --out ~/experiments/best_config_out
