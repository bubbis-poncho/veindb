| Fixture | Rows | Metric | vein/2 | vein/3 |
|---|---:|---|---:|---:|
| vectors | 4,096 | vectors recall_at_5 | 0.16 | 0.16 |
| vectors | 4,096 | vectors peak_rss_kib | 22,408 | 21,676 |
| vectors | 4,096 | vectors write_bytes | 22,269,952 | 40,267,776 |
| vectors | 4,096 | approx p50 / p95 / p99 ns | 105,144 / 154,536 / 230,098 | 100,043 / 180,367 / 196,707 |
| vectors | 4,096 | dense p50 / p95 / p99 ns | 964,564 / 1,416,650 / 2,035,354 | 933,124 / 1,440,292 / 1,773,464 |
| vectors | 4,096 | exact p50 / p95 / p99 ns | 1,160,162 / 1,550,356 / 2,355,114 | 1,065,148 / 1,503,143 / 2,032,463 |
| vectors | 4,096 | hnsw_build single ns | 1,095,636,200 | 563,935,028 |
| vectors | 4,096 | sparse p50 / p95 / p99 ns | 38,061 / 54,862 / 84,283 | 22,631 / 36,412 / 41,602 |
| history | 4,096 | ingest ops_per_second | 252,844.33 | 201,928.99 |
| history | 4,096 | ingest written_per_props_byte | 9.6778 | 16.0908 |
| history | 4,096 | ingest store_bytes | 431,356 | 754,723 |
| history | 4,096 | ingest peak_rss_kib | 8,080 | 8,692 |
| history | 4,096 | ingest write_bytes | 1,019,904 | 1,695,744 |
| history | 4,096 | ingest single ns | 16,199,691 | 20,284,358 |
| history | 4,096 | pin peak_rss_kib | 5,304 | 4,860 |
| history | 4,096 | pin write_bytes | 73,728 | 73,728 |
| history | 4,096 | as_of p50 / p95 / p99 ns | 2,155,158 / 2,348,844 / 2,348,844 | 27,631 / 35,511 / 35,511 |
| history | 4,096 | branch_edit p50 / p95 / p99 ns | 3,775,485 / 5,769,747 / 5,769,747 | 456,196 / 505,228 / 505,228 |
| history | 4,096 | retain reclaimed_bytes | -9,660 | -443,941 |
| history | 4,096 | retain peak_rss_kib | 6,248 | 7,288 |
| history | 4,096 | retain write_bytes | 40,960 | 937,984 |
| history | 4,096 | retain single ns | 9,062,465 | 13,689,391 |
| history | 4,096 | restore peak_rss_kib | 8,360 | 10,244 |
| history | 4,096 | restore write_bytes | 561,152 | 913,408 |
| history | 4,096 | restore single ns | 18,155,871 | 20,105,301 |
| notes | 100,000 | ingest ops_per_second | 325,252.22 | 191,999.77 |
| notes | 100,000 | ingest written_per_props_byte | 14.1744 | 27.9785 |
| notes | 100,000 | ingest store_bytes | 10,342,257 | 18,276,943 |
| notes | 100,000 | ingest peak_rss_kib | 15,068 | 21,244 |
| notes | 100,000 | ingest write_bytes | 38,113,280 | 75,231,232 |
| notes | 100,000 | ingest single ns | 307,453,709 | 520,833,962 |
| notes | 100,000 | reads peak_rss_kib | 13,004 | 11,732 |
| notes | 100,000 | reads write_bytes | 0 | 0 |
| notes | 100,000 | count_scan single ns | 4,142,539 | 4,305,335 |
| notes | 100,000 | first_point p50 / p95 / p99 ns | 1,420 / 5,000 / 5,980 | 4,360 / 7,101 / 11,161 |
| notes | 100,000 | latest p50 / p95 / p99 ns | 82,691,347 / 90,233,247 / 90,233,247 | 18,650 / 37,251 / 37,251 |
| notes | 100,000 | reopen p50 / p95 / p99 ns | 297,241 / 391,644 / 730,736 | 417,365 / 511,118 / 572,241 |
| notes | 100,000 | warm_point p50 / p95 / p99 ns | 540 / 770 / 950 | 600 / 1,270 / 1,460 |
| notes | 100,000 | updates ops_per_second | 2,268.12 | 2,316.74 |
| notes | 100,000 | updates written_per_props_byte | 204.8 | 210.6514 |
| notes | 100,000 | updates peak_rss_kib | 4,320 | 4,952 |
| notes | 100,000 | updates write_bytes | 573,440 | 589,824 |
| notes | 100,000 | delete p50 / p95 / p99 ns | 393,834 / 470,017 / 470,017 | 394,294 / 435,605 / 435,605 |
| notes | 100,000 | updates single ns | 51,143,665 | 50,070,296 |
| notes | 100,000 | upsert p50 / p95 / p99 ns | 388,844 / 477,857 / 778,088 | 385,614 / 476,507 / 506,638 |
| notes | 1,000,000 | ingest maximum sampled open descriptors | 70 | 118 |
| notes | 1,000,000 | ingest ops_per_second | 310,157.5 | 146,397.14 |
| notes | 1,000,000 | ingest written_per_props_byte | 25.2351 | 62.838 |
| notes | 1,000,000 | ingest store_bytes | 76,231,797 | 156,137,778 |
| notes | 1,000,000 | ingest peak_rss_kib | 29,324 | 30,524 |
| notes | 1,000,000 | ingest write_bytes | 703,778,816 | 1,752,481,792 |
| notes | 1,000,000 | ingest single ns | 3,224,168,377 | 6,830,734,750 |
| notes | 1,000,000 | reads peak_rss_kib | 77,732 | 80,492 |
| notes | 1,000,000 | reads write_bytes | 0 | 0 |
| notes | 1,000,000 | count_scan single ns | 41,895,693 | 42,054,218 |
| notes | 1,000,000 | first_point p50 / p95 / p99 ns | 1,870 / 7,051 / 7,910 | 4,900 / 7,040 / 8,950 |
| notes | 1,000,000 | latest single ns | 660,995,489 | 605,550,851 |
| notes | 1,000,000 | reopen p50 / p95 / p99 ns | 1,303,246 / 2,076,344 / 2,792,440 | 2,388,355 / 2,872,773 / 3,072,040 |
| notes | 1,000,000 | warm_point p50 / p95 / p99 ns | 570 / 1,000 / 1,270 | 580 / 740 / 930 |
| notes | 1,000,000 | updates ops_per_second | 2,177.51 | 2,311.47 |
| notes | 1,000,000 | updates written_per_props_byte | 190.6759 | 199.1503 |
| notes | 1,000,000 | updates peak_rss_kib | 8,664 | 15,004 |
| notes | 1,000,000 | updates write_bytes | 552,960 | 577,536 |
| notes | 1,000,000 | delete p50 / p95 / p99 ns | 405,434 / 443,416 / 443,416 | 376,084 / 445,006 / 445,006 |
| notes | 1,000,000 | updates single ns | 53,271,781 | 50,184,560 |
| notes | 1,000,000 | upsert p50 / p95 / p99 ns | 403,044 / 467,307 / 1,098,970 | 402,534 / 453,266 / 488,228 |
| notes | 10,000,000 | ingest maximum sampled open descriptors | 609 | 1064 |
| notes | 10,000,000 | ingest ops_per_second | 126,001.33 | 58,197.85 |
| notes | 10,000,000 | ingest written_per_props_byte | 83.4771 | 131.241 |
| notes | 10,000,000 | ingest store_bytes | 749,876,492 | 932,121,400 |
| notes | 10,000,000 | ingest peak_rss_kib | 62,252 | 88,304 |
| notes | 10,000,000 | ingest write_bytes | 24,115,597,312 | 37,914,062,848 |
| notes | 10,000,000 | ingest single ns | 79,364,240,104 | 171,827,659,294 |
| notes | 10,000,000 | reads peak_rss_kib | 739,840 | 237,672 |
| notes | 10,000,000 | reads write_bytes | 0 | 0 |
| notes | 10,000,000 | count_scan single ns | 431,028,771 | 775,921,056 |
| notes | 10,000,000 | first_point p50 / p95 / p99 ns | 17,211 / 24,821 / 33,531 | 25,991 / 32,942 / 38,171 |
| notes | 10,000,000 | latest single ns | 6,231,638,251 | 6,602,576,906 |
| notes | 10,000,000 | reopen p50 / p95 / p99 ns | 12,835,620 / 18,753,203 / 28,048,877 | 22,058,034 / 32,724,337 / 42,429,196 |
| notes | 10,000,000 | warm_point p50 / p95 / p99 ns | 790 / 1,080 / 1,250 | 890 / 1,410 / 2,640 |
| notes | 10,000,000 | updates ops_per_second | 2,397.61 | 2,377.61 |
| notes | 10,000,000 | updates written_per_props_byte | 197.9733 | 214.3573 |
| notes | 10,000,000 | updates peak_rss_kib | 59,000 | 105,272 |
| notes | 10,000,000 | updates write_bytes | 593,920 | 643,072 |
| notes | 10,000,000 | delete p50 / p95 / p99 ns | 411,515 / 551,760 / 551,760 | 393,594 / 689,935 / 689,935 |
| notes | 10,000,000 | updates single ns | 48,381,535 | 48,788,555 |
| notes | 10,000,000 | upsert p50 / p95 / p99 ns | 368,053 / 420,356 / 482,257 | 366,814 / 432,706 / 467,667 |
