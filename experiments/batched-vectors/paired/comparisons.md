# Within-round comparisons

Each entry gives the median of 20 elapsed time ratios for the same query group within the same process and rotation. Brackets give the two individual process medians, in order. Above one favors the candidate. A four-way loop uses scalar code for any remainder, including the entire group when B < 4. These are warm samples on a shared machine.

The stronger packed scalar control is the faster by pooled median of modes 5 and 7 per case. The four-way packed and compact paths share the same decisions on these inputs. The last column compares both four-way implementations. Above one in the last column favors packed.

| Shape | B | Current packed / four-way packed | Better scalar packed / four-way packed | Compact / four-way packed | Current flat / four-way flat | Four-way flat / four-way packed |
|---|---:|---:|---:|---:|---:|---:|
| uniform | 1 | 1.95× [1.95, 1.95] | 1.00× [1.01, 1.00] | 1.00× [0.99, 1.00] | 0.99× [0.99, 0.99] | 0.80× [0.97, 0.79] |
| uniform | 8 | 3.59× [3.59, 3.59] | 2.17× [2.16, 2.17] | 2.14× [2.13, 2.14] | 2.94× [3.03, 2.88] | 0.58× [0.62, 0.57] |
| uniform | 32 | 3.53× [3.50, 3.54] | 2.17× [2.13, 2.18] | 2.14× [2.10, 2.15] | 2.85× [2.79, 2.95] | 0.60× [0.61, 0.59] |
| near | 8 | 3.33× [3.30, 3.33] | 2.16× [2.13, 2.16] | 2.15× [2.13, 2.15] | 2.63× [2.58, 2.79] | 0.63× [0.65, 0.59] |
| overlap | 8 | 3.34× [3.34, 3.36] | 2.16× [2.15, 2.17] | 2.14× [2.14, 2.15] | 2.81× [2.72, 2.87] | 0.59× [0.60, 0.58] |
| skew | 8 | 2.81× [2.76, 2.88] | 1.83× [1.79, 1.88] | 1.84× [1.83, 1.87] | 2.72× [2.72, 2.75] | 0.45× [0.45, 0.46] |
| filtered | 8 | 4.08× [4.06, 4.09] | 1.54× [1.54, 1.55] | 1.39× [1.39, 1.40] | 3.14× [3.02, 3.19] | 0.22× [0.23, 0.22] |
| threshold | 8 | 1.51× [1.49, 1.51] | 1.40× [1.39, 1.41] | 1.11× [1.11, 1.11] | 2.53× [2.51, 2.55] | 0.06× [0.06, 0.06] |
| wide_k | 8 | 2.19× [2.19, 2.20] | 0.76× [0.76, 0.76] | 1.15× [1.15, 1.16] | 2.39× [2.38, 2.44] | 0.09× [0.09, 0.09] |
| identical | 16 | 13.12× [12.99, 13.14] | 13.09× [12.97, 13.19] | 1.10× [1.10, 1.10] | 2.70× [2.71, 2.64] | 0.05× [0.05, 0.06] |
| code | 1 | 2.44× [2.44, 2.45] | 1.00× [1.00, 1.00] | 1.00× [0.99, 1.00] | 0.98× [0.98, 0.98] | 0.63× [0.63, 0.64] |
| code | 3 | 2.64× [2.64, 2.63] | 1.01× [1.00, 1.01] | 0.99× [0.99, 1.00] | 1.02× [1.02, 1.02] | 0.62× [0.62, 0.62] |
| code | 4 | 5.03× [5.13, 4.64] | 1.82× [1.86, 1.66] | 1.78× [1.80, 1.73] | 3.05× [3.06, 2.95] | 0.39× [0.39, 0.38] |
| code | 7 | 3.71× [3.70, 3.72] | 1.41× [1.41, 1.41] | 1.35× [1.35, 1.35] | 1.61× [1.63, 1.59] | 0.56× [0.56, 0.56] |
| code | 8 | 4.99× [4.82, 5.07] | 1.89× [1.83, 1.94] | 1.81× [1.78, 1.83] | 2.77× [2.78, 2.77] | 0.43× [0.41, 0.44] |
| code | 16 | 5.69× [5.69, 5.70] | 2.11× [2.10, 2.11] | 1.88× [1.87, 1.88] | 2.87× [2.80, 2.92] | 0.47× [0.47, 0.45] |
