| Input | Output | Cache | n | TTFT s | New input tok/s | Decode tok/s | Cached % | Accepted % |
|---:|---:|---|---:|---|---|---|---:|---:|
| 8192 | 256 | cold | 1 | 5.26 [5.26–5.26] | 1568.60 [1568.60–1568.60] | 96.30 [96.30–96.30] | 0.00 | 98.60 |
| 8192 | 256 | warm | 1 | 0.08 [0.08–0.08] | — | 91.60 [91.60–91.60] | 99.94 | 98.60 |
| 272000 | 256 | cold | 1 | 205.34 [205.34–205.34] | 1325.90 [1325.90–1325.90] | 79.70 [79.70–79.70] | 0.00 | 98.60 |
| 272000 | 256 | warm | 1 | 0.16 [0.16–0.16] | — | 77.80 [77.80–77.80] | 100.00 | 98.60 |

4/4 outputs exactly match a prefix of the requested sequence.

- Free system MiB 33411.00 [31918.00–33688.00]
- Page file MiB 312.00 [312.00–312.00]
- Engine RSS MiB 18839.00 [18357.00–19045.00]
- GPU MiB 6816.00 [6344.00–6816.00]
- GPU °C 61.00 [43.00–64.00]
- GPU watts 36.72 [4.06–53.69]
- GPU busy % 99.00 [0.00–100.00]
- SM MHz 1702.00 [180.00–2122.00]
- Power cap active in 436/438 samples
- Software thermal slowdown in 0/438 samples

| Task | Exact | TTFT s | Total s | Cached tokens |
|---|---|---:|---:|---:|
| retrieval | True | 207.2545 | 207.6769 | 0 |
| correction | True | 3.3583 | 3.7593 | 270336 |
| rollover | True | 1.4651 | 1.5632 | 0 |
| python | False | 0.3667 | 0.4736 | 0 |
| sort | True | 0.3506 | 0.4727 | 0 |
| patch | False | 0.3974 | 0.448 | 0 |
| json | False | 0.4913 | 0.6845 | 0 |
| scope | True | 0.3142 | 0.381 | 0 |

### Pi trials

| Run | Pi | Session s | Tool calls | Timeout | Independent tests | Invariant | Verified |
|---:|---|---:|---:|---|---|---|---|
| 1 | 1.11.0 | 72.36 | 13 | False | 35 passed in 0.03s | PASS | True |
| 2 | 1.11.0 | 22.02 | 9 | False | 35 passed in 0.03s | PASS | True |
| 3 | 1.11.0 | 22.32 | 7 | False | 35 passed in 0.04s | PASS | True |
