# Production vector qualification

Measured [a606e1f](https://github.com/bubbis-poncho/veindb/commit/a606e1f6ceeace398786d45d64fd08585e4c5320) on AMD Ryzen 9 5900X 12-Core Processor, 22 logical CPUs visible, Linux-7.0.0-31-generic-x86_64-with-glibc2.36. Reported CPU 0 level-three cache size was 32768K. Both binaries used blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a). See [the protocol](../../docs/WAVES-21-23.md) for case selection, fixture sources, test conditions and limitations.

## Warm retrieval

Times are pooled medians in milliseconds per group. Each speedup is the median of 24 same-round time ratios. FP compares the current flat policy with a flat batch. FS compares one-query flat groups with the same batch. PB compares bounded packed with a packed batch. PS compares one-query packed groups with the same batch. Values above one favor batching. The scalar controls have their inputs prepared before the timer. Read counts are original database gets for current bounded, one-query packed and grouped packed respectively.

| Case | n × d | Queries | k | Flat | Flat batch | Bounded | Single packed | Packed batch | FP | FS | PB | PS | Gets |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| code1 | 1023 × 384 | 1 | 5 | 0.252 | 0.259 | 0.958 | 0.387 | 0.389 | 0.97× | 1.00× | 2.46× | 1.00× | 35 / 6 / 6 |
| code8 | 1023 × 384 | 8 | 5 | 2.037 | 0.731 | 8.002 | 3.083 | 1.588 | 2.78× | 2.85× | 5.05× | 1.94× | 310 / 48 / 40 |
| code16 | 1023 × 384 | 16 | 5 | 4.083 | 1.453 | 17.101 | 6.308 | 2.960 | 2.81× | 2.87× | 5.78× | 2.13× | 652 / 100 / 66 |
| words8 | 8192 × 100 | 8 | 5 | 3.948 | 1.730 | 7.567 | 5.583 | 2.437 | 2.28× | 2.62× | 3.11× | 2.30× | 412 / 52 / 52 |
| words16 | 8192 × 100 | 16 | 5 | 7.892 | 3.418 | 15.328 | 11.150 | 4.774 | 2.31× | 2.64× | 3.21× | 2.33× | 867 / 104 / 103 |
| holdout | 98304 × 100 | 8 | 10 | 53.725 | 20.778 | 65.500 | 63.388 | 26.152 | 2.58× | 2.79× | 2.52× | 2.43× | 1173 / 108 / 108 |
| single | 4096 × 384 | 1 | 5 | 0.998 | 1.023 | 2.421 | 1.223 | 1.223 | 0.98× | 1.00× | 1.98× | 1.00× | 58 / 7 / 7 |
| tail | 1024 × 128 | 7 | 1 | 0.594 | 0.391 | 0.996 | 0.780 | 0.513 | 1.52× | 1.63× | 1.94× | 1.52× | 42 / 8 / 8 |
| wide | 1024 × 1536 | 4 | 10 | 4.047 | 1.378 | 26.189 | 10.226 | 7.346 | 2.94× | 2.95× | 3.57× | 1.39× | 275 / 76 / 72 |
| mixed | 1024 × 768 | 8 | 10 | 4.011 | 1.400 | 25.855 | 9.456 | 6.775 | 2.87× | 2.90× | 3.81× | 1.39× | 500 / 122 / 120 |
| top64 | 4096 × 384 | 8 | 64 | 8.130 | 2.991 | 79.089 | 26.782 | 19.940 | 2.72× | 2.78× | 3.97× | 1.34× | 2892 / 746 / 679 |
| top100 | 2048 × 384 | 16 | 100 | 8.344 | 3.225 | 175.518 | 61.256 | 40.600 | 2.59× | 2.66× | 4.31× | 1.50× | 6959 / 2185 / 1492 |
| ties | 256 × 384 | 16 | 5 | 1.040 | 0.366 | 94.658 | 94.553 | 7.092 | 2.84× | 2.88× | 13.28× | 13.31× | 4096 / 4096 / 256 |
| boundary | 1024 × 384 | 8 | 5 | 2.066 | 0.745 | 23.411 | 19.654 | 13.754 | 2.78× | 2.82× | 1.71× | 1.43× | 874 / 716 / 534 |
| filtered | 4096 × 384 | 8 | 5 | 1.240 | 0.399 | 6.977 | 2.723 | 1.748 | 3.11× | 3.17× | 3.98× | 1.56× | 237 / 60 / 54 |
| disjoint | 4096 × 384 | 8 | 5 | 1.251 | 1.246 | 6.354 | 2.502 | 2.488 | 1.00× | 1.01× | 2.55× | 1.00× | 214 / 52 / 52 |
| full | 2048 × 384 | 32 | 5 | 16.096 | 5.713 | 48.414 | 22.859 | 12.000 | 2.82× | 2.89× | 4.03× | 1.91× | 1302 / 238 / 227 |

## First use and refresh

Times are medians in milliseconds across the three processes. First delivery estimates add ingestion, reopen, build of the selected projection, first group on that projection and reference answer encoding within each process, then take the median. Flat is built and searched first in a shared process, with OS caches intact. Refresh includes the query group after a committed replacement. Rebuild uses a new flat projection with repeated flat policy calls. Whole trial measures elapsed wall time across launch, both indexes, every query and control, replacement commit, comparisons, rebuild, close and JSON output. It excludes generating fixture files and deleting temporary stores.

| Case | Ingest | Open | Flat build | Packed build | Flat delivery | Packed delivery | Flat refresh | Packed refresh | Rebuild | Whole trial |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| code1 | 35.498 | 0.501 | 17.840 | 18.974 | 54.212 | 55.275 | 0.304 | 0.402 | 18.352 | 145.005 |
| code8 | 34.727 | 0.523 | 18.681 | 19.480 | 55.842 | 56.205 | 0.783 | 1.590 | 20.217 | 455.786 |
| code16 | 34.073 | 0.497 | 18.323 | 19.244 | 54.332 | 56.841 | 1.491 | 2.882 | 22.222 | 798.943 |
| words8 | 155.275 | 0.555 | 44.387 | 49.015 | 201.947 | 207.260 | 1.905 | 2.743 | 48.418 | 1017.301 |
| words16 | 152.255 | 0.594 | 44.074 | 49.481 | 201.942 | 208.272 | 3.603 | 5.013 | 52.265 | 1724.999 |
| holdout | 1892.029 | 1.657 | 584.814 | 617.099 | 2496.967 | 2536.480 | 22.791 | 27.845 | 605.475 | 12114.054 |
| single | 172.416 | 0.524 | 95.401 | 103.942 | 272.684 | 281.294 | 1.146 | 1.373 | 95.306 | 681.798 |
| tail | 28.260 | 0.544 | 8.026 | 8.334 | 36.526 | 37.279 | 0.441 | 0.559 | 8.047 | 161.088 |
| wide | 163.372 | 0.506 | 79.244 | 88.407 | 243.235 | 258.134 | 1.524 | 7.218 | 83.470 | 1386.561 |
| mixed | 99.573 | 0.508 | 42.661 | 47.821 | 144.055 | 154.755 | 1.489 | 6.893 | 46.294 | 1193.065 |
| top64 | 213.628 | 0.530 | 93.577 | 102.266 | 309.953 | 337.082 | 3.387 | 20.041 | 100.117 | 3197.747 |
| top100 | 94.332 | 0.508 | 46.275 | 50.472 | 144.664 | 186.067 | 3.297 | 40.789 | 53.750 | 4579.862 |
| ties | 21.005 | 0.505 | 5.680 | 5.435 | 27.574 | 34.024 | 0.419 | 7.233 | 6.381 | 2084.038 |
| boundary | 55.702 | 0.501 | 22.932 | 24.900 | 79.886 | 94.801 | 0.798 | 13.984 | 24.416 | 1164.967 |
| filtered | 180.242 | 0.530 | 92.895 | 102.888 | 273.065 | 284.539 | 0.518 | 1.891 | 93.658 | 740.384 |
| disjoint | 178.964 | 0.552 | 93.355 | 102.021 | 274.205 | 284.025 | 1.363 | 2.598 | 93.354 | 763.237 |
| full | 92.097 | 0.526 | 47.269 | 50.794 | 146.652 | 154.293 | 5.810 | 12.253 | 61.412 | 3193.339 |

## Capacity

The first two columns are estimated retained bytes. Scratch is the packed batch's peak logical byte reservation. Pending is the maximum observed unresolved pair count. Ambiguous counts intervals requiring threshold verification. The two fixed capacities use the same total byte budget. Times are median group milliseconds. RSS is the largest process high-water mark including trial data, both projections and the later fresh rebuild.

| Case | Flat bytes | Packed bytes | Scratch | Pending | Target | Ambiguous | 512 ms | 2,048 ms | RSS KiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| code1 | 3470272 | 728632 | 51864 | 41 | 512 | 0 | 0.389 | 0.387 | 16516 |
| code8 | 3470272 | 728632 | 86608 | 339 | 512 | 0 | 1.584 | 1.592 | 16384 |
| code16 | 3470272 | 728632 | 116112 | 513 | 512 | 0 | 2.952 | 2.955 | 16520 |
| words8 | 9175296 | 3506432 | 40452 | 460 | 512 | 0 | 2.434 | 2.444 | 28508 |
| words16 | 9175296 | 3506432 | 51840 | 513 | 512 | 0 | 4.777 | 4.788 | 28604 |
| holdout | 110100736 | 42074368 | 42040 | 512 | 512 | 0 | 25.995 | 26.249 | 171648 |
| single | 13893888 | 2916608 | 51900 | 64 | 512 | 0 | 1.228 | 1.228 | 24636 |
| tail | 1376512 | 467200 | 37796 | 46 | 512 | 0 | 0.513 | 0.510 | 9832 |
| wide | 12910848 | 1908992 | 193172 | 339 | 512 | 0 | 7.366 | 7.358 | 37448 |
| mixed | 6619392 | 1122560 | 138416 | 513 | 512 | 0 | 6.787 | 6.780 | 26528 |
| top64 | 13893888 | 2916608 | 155120 | 2048 | 2048 | 0 | 36.130 | 20.001 | 25372 |
| top100 | 6947072 | 1458432 | 218924 | 2051 | 2048 | 0 | 45.904 | 40.664 | 20756 |
| ties | 868608 | 182528 | 108516 | 512 | 512 | 0 | 7.100 | 7.092 | 10108 |
| boundary | 3473664 | 729344 | 79468 | 513 | 512 | 647 | 13.747 | 13.790 | 18272 |
| filtered | 13893888 | 2916608 | 83388 | 271 | 512 | 0 | 1.750 | 1.753 | 24924 |
| disjoint | 13893888 | 2916608 | 83556 | 36 | 512 | 0 | 2.489 | 2.481 | 25228 |
| full | 6947072 | 1458432 | 166264 | 514 | 512 | 0 | 12.057 | 12.025 | 20600 |

## Mathematical cosine

Each eligible candidate is evaluated exactly. Times are per query, pooled across three processes including all threshold and filter variations within each case. Each answer was independently checked for ordered IDs and pre-limit membership. Peak is the largest logical reservation.

| Fixture | Storage | Answers | Candidates | Median µs | Peak bytes |
|---|---|---:|---:|---:|---:|
| examples | flat | 27 | 54 | 7.65 | 19224 |
| examples | packed | 27 | 54 | 7.27 | 19224 |
| examples | hnsw | 27 | 54 | 7.33 | 19224 |
| examples | hnsw_packed | 27 | 54 | 7.28 | 19224 |
| permutation_ties | flat | 1944 | 3888 | 7.29 | 18928 |
| permutation_ties | packed | 1944 | 3888 | 6.39 | 18928 |
| ordinary | flat | 192 | 9216 | 200.99 | 36864 |
| ordinary | packed | 192 | 9216 | 203.57 | 36864 |
| power_extremes | flat | 240 | 1200 | 15.65 | 23384 |
| power_extremes | packed | 240 | 1200 | 15.30 | 23384 |
| dense_ties | flat | 3 | 3072 | 2638.89 | 26960 |
| dense_ties | packed | 3 | 3072 | 2442.89 | 26960 |
| boundaries | flat | 84 | 390 | 13.62 | 22936 |
| boundaries | packed | 84 | 390 | 13.49 | 22936 |
| mixed_exponents | flat | 120 | 960 | 32.25 | 29512 |
| mixed_exponents | packed | 120 | 960 | 31.68 | 29512 |
| random_span | flat | 72 | 2304 | 1999.08 | 39936 |
| random_span | packed | 72 | 2304 | 1866.93 | 39936 |
| wide_128 | flat | 6 | 30 | 54.21 | 35696 |
| wide_128 | packed | 6 | 30 | 48.82 | 35696 |
| wide_384 | flat | 6 | 30 | 144.68 | 52784 |
| wide_384 | packed | 6 | 30 | 149.37 | 52784 |
| wide_768 | flat | 6 | 30 | 252.13 | 78312 |
| wide_768 | packed | 6 | 30 | 246.80 | 78312 |
| wide_1536 | flat | 6 | 30 | 467.95 | 129408 |
| wide_1536 | packed | 6 | 30 | 470.44 | 129408 |
