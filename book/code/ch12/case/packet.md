# Failure packet: a cold start that does not recover

GENERATED FILE. Do not edit by hand; edit `book/code/ch12/12_case_packet.py`
and re-run it. Every number below is either re-run from
`book/code/ch10/10_init_sweep.py` or read from its committed cache; the key
or generator for each block is named beside it.

A bench replay of one device boot that did not converge, plus the summary of the sweep it came from. This is a replay, so a reference trajectory is available; a shipped device would not have one. NOTHING HERE IS A DIAGNOSIS.

## 1. Boot configuration, as the log records it

```
filter                     15-state error-state loosely-coupled INS/GNSS EKF (sim.tracker.LooselyCoupledEKF), stock configuration
position prior             external position prior, declared accuracy radius 30.0 m
P0 position 1-sigma        1.00 m
P0 heading 1-sigma         5.00 deg
fix rate                   1.0 Hz, from t = 0
record length              180 s
replay: injected position offset  30.0 m
replay: injected heading error    0.0 deg
run id                     config 23 of 36, seed 20260823
```

## 2. Log excerpt, first two minutes

```
   t_s    pos_err_m   pos_sigma_m    NEES(6)  head_err_deg  head_sigma_deg      fixes
     0        30.00          1.42     897.72          0.04            5.00    0/1    
     1        30.09          7.39      33.17          0.23            5.43    0/2    
     2        15.67          3.09      54.30          2.80            6.43    1/3    
     3        18.21          2.53     130.13          4.16            7.83    1/4    
     5        41.09          5.76     160.77          6.11           11.18    1/6    
     8       122.90         33.41      60.23          5.94           16.70    1/9    
    10       211.01         67.23      47.42          3.63           20.39    1/11   
    15       557.04        223.88      32.86          5.08           29.53    1/16   
    20      1096.88        515.34      26.08          9.56           39.12    1/21   
    30      2823.27       1651.68      20.48         17.45           57.08    1/31   
    40      5479.83       3704.97      20.65         44.93           73.76    1/41   
    50      9112.54       6842.93      26.28          1.13           90.33    1/51   
    60     13709.83      11257.94      33.03         23.37          103.54    1/61   
    75     22172.40      20920.91      23.39         12.36          121.08    1/76   
    90     31999.94      35424.88      13.69         68.88          133.77    1/91   
   105     42551.35      56397.53       7.22         23.27          141.58    1/106  
   120     53047.80      85322.46       6.11         21.89          143.52    1/121  
```

`fixes` is applied / offered, cumulative. Column definitions:

- `t_s` -- seconds since power-on
- `pos_err_m` -- horizontal distance from the reference trajectory
- `pos_sigma_m` -- the filter's own reported horizontal 1-sigma, sqrt(P[0,0] + P[1,1])
- `nees_pos_vel_dof6` -- normalized estimation error squared over position and velocity, 6 degrees of freedom, one sample
- `head_err_deg` -- wrapped absolute heading error against the reference
- `head_sigma_deg` -- the filter's own reported heading 1-sigma
- `fixes_offered` -- position fixes delivered to the filter up to this instant
- `fixes_applied` -- how many of those the filter used

Whole record: settled = NO; final position error 81038.0 m; final heading error 2.33 deg; 1 of 180 offered fixes applied over the whole 180 s.

## 3. The sweep this start came from

Source: `book/code/ch10/10_init_sweep.py`, cache `book/figures/data/10_init_sweep.npz`. 36 initial-condition cells, 8 seeds each (288 runs), one shared seed set so that two cells differ only in their initial condition.

Settle definition: horizontal error < 5 m AND reported position 1-sigma < 10 m, both held for 30 s. **5 of the 36 configurations contain at least one seed that never settles within the record.** Each is identified by its four settings and reported per start:

```
[1] prior radius     30.0 m | P0 pos sigma      1.0 m | heading error   0.0 deg | P0 heading sigma   5.0 deg
      seed      settled   settle_s   final_pos_err_m   final_head_err_deg   frac_fixes_not_applied_60s
      20260822        yes       31.0              1.54                64.88                        0.295
      20260823         NO          -          81037.96                 2.33                        0.984
      20260824        yes       29.0              1.30                 8.93                        0.246
      20260825         NO          -          34776.39                 3.48                        0.984
      20260826         NO          -          43855.45                 1.68                        0.984
      20260827         NO          -          47400.11                 3.49                        0.984
      20260828         NO          -          58423.41                 7.36                        0.984
      20260829         NO          -          41106.35                13.60                        0.984
      never settled: 6 of 8
[2] prior radius   2000.0 m | P0 pos sigma      1.0 m | heading error   0.0 deg | P0 heading sigma   5.0 deg
      seed      settled   settle_s   final_pos_err_m   final_head_err_deg   frac_fixes_not_applied_60s
      20260822         NO          -          56733.50                81.28                        0.508
      20260823         NO          -          43650.86                78.63                        0.443
      20260824        yes       25.0          45261.71                44.61                        0.311
      20260825         NO          -          44372.97               173.79                        0.508
      20260826         NO          -          23544.25                11.79                        0.541
      20260827         NO          -          19818.89                26.49                        0.328
      20260828        yes       19.0          43294.85                53.90                        0.311
      20260829         NO          -          53520.88               177.69                        0.508
      never settled: 6 of 8
[3] prior radius   2000.0 m | P0 pos sigma      1.0 m | heading error 180.0 deg | P0 heading sigma 180.0 deg
      seed      settled   settle_s   final_pos_err_m   final_head_err_deg   frac_fixes_not_applied_60s
      20260822         NO          -           7547.87               153.02                        0.295
      20260823         NO          -          42073.48                34.07                        0.344
      20260824         NO          -          24158.95                 6.26                        0.541
      20260825         NO          -          21386.49               174.84                        0.951
      20260826         NO          -           6316.64               106.79                        0.311
      20260827         NO          -          46574.81               157.19                        0.951
      20260828         NO          -          44072.53                98.20                        0.328
      20260829         NO          -          24800.09                85.66                        0.836
      never settled: 8 of 8
      [note] configuration identical to row(s) 5: the sweep enumerates it more than once and it is one run
[4] prior radius   2000.0 m | P0 pos sigma      1.0 m | heading error 180.0 deg | P0 heading sigma   5.0 deg
      seed      settled   settle_s   final_pos_err_m   final_head_err_deg   frac_fixes_not_applied_60s
      20260822         NO          -           7338.97                47.78                        0.311
      20260823        yes       20.0          33181.29                35.01                        0.328
      20260824         NO          -          42892.62               120.44                        0.311
      20260825         NO          -          17551.61               143.82                        0.311
      20260826        yes       22.0          36145.80                62.36                        0.328
      20260827         NO          -          35396.57                53.72                        0.492
      20260828         NO          -          29800.90                45.60                        0.557
      20260829         NO          -          40878.13                23.08                        0.574
      never settled: 6 of 8
[5] prior radius   2000.0 m | P0 pos sigma      1.0 m | heading error 180.0 deg | P0 heading sigma 180.0 deg
      seed      settled   settle_s   final_pos_err_m   final_head_err_deg   frac_fixes_not_applied_60s
      20260822         NO          -           7547.87               153.02                        0.295
      20260823         NO          -          42073.48                34.07                        0.344
      20260824         NO          -          24158.95                 6.26                        0.541
      20260825         NO          -          21386.49               174.84                        0.951
      20260826         NO          -           6316.64               106.79                        0.311
      20260827         NO          -          46574.81               157.19                        0.951
      20260828         NO          -          44072.53                98.20                        0.328
      20260829         NO          -          24800.09                85.66                        0.836
      never settled: 8 of 8
      [note] configuration identical to row(s) 3: the sweep enumerates it more than once and it is one run
```

Median fraction of offered fixes the filter did not apply during the first 60 s, over the 8 configurations at each position-prior width:

```
                         P0 position 1-sigma  median fixes not applied
   equal to the declared radius on every row                     0.000
                          1.0 m on every row                     0.385
                       2000.0 m on every row                     0.000
```

A separate arm of the same sweep: heading error fixed at 90 deg, only the filter's heading prior varied, 8 seeds, ensemble pos+vel NEES (dof 6).

```
  P0 heading 1-sigma   NEES at t=0   NEES median, transient   NIS mean, transient
              5.0 deg   3.225545328                    7.333                 2.437
             90.0 deg   3.225545329                    7.598                 2.435
            180.0 deg   3.225545333                   10.051                 2.437
  chi-square band, NEES (dof 6, n=8): [3.844, 8.628]
  chi-square band, NIS  (dof 3, n=60): [2.412, 3.651]
```

And the half-turn arm: grid A at a 180 deg heading error, position seeded at truth.

```
  heading error at 60 s, P0 heading 1-sigma 180 deg    64.10 deg
  heading error at 60 s, P0 heading 1-sigma   5 deg    71.18 deg
  heading error at 60 s, 0 deg heading error at boot   3.67 deg
  seeds whose heading never came under 10 deg        7 of 8
```

## 4. Provenance

- `log_excerpt_generator` -- book/code/ch12/12_case_packet.py (re-runs book/code/ch10/10_init_sweep.py's own cell at seed 20260823; bit-identity asserted in book/code/tests/test_ch12_case.py)
- `sweep_summary_source` -- book/figures/data/10_init_sweep.npz, read not recomputed
- `git_commit` -- recorded in `packet.json`, deliberately not here: in the body it would change these bytes on every commit to the repository.
