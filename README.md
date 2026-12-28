# Mining the Grocery Cart at Scale

A comparative study of frequent itemset algorithms (Apriori, PCY, SON and FP-Growth) on
Instacart orders, in single-core Python and in Spark.

CS550 Massive Data Mining project by Sridevi Mudiyanur Ramamurthy and Zeba Afreen
(Rutgers University). [Report (PDF)](docs/report.pdf) | [Slides (PPTX)](docs/slides.pptx)

## Key findings

Measured on a 10% user sample: 320,935 baskets, 3.2 million order-product records and
41,364 products.

- **Correctness:** all implementations return identical frequent itemsets in all eight settings.
- **Apriori** has the lowest single-core runtime at every product-level threshold.
- **PCY** removes more than 99% of candidate pairs at the product level and cuts modeled
  pass-2 memory by up to 31x. On dense aisle baskets, its bitmap costs more memory than it saves.
- **FP-Growth** uses the most memory, but is fastest on aisle baskets at the lowest threshold.
- **SON** on Spark works best with few partitions, because false positives and job overhead
  both grow with the partition count.
- **Recommendation:** a user's own purchase history beats the mined rules. With popularity
  backfill, the rules modestly beat global popularity only for items the user has not bought
  before (recall@10 of 4.21% vs. 3.92%).

![Single-core Python results](docs/tierA.png)

![Next-basket recommendation results](docs/recommend.png)

`results_0.1/` holds the outputs reported in the paper. The raw Instacart CSVs are not
included because of their size and Kaggle's terms.

---

## 1. Setup

```bash
pip install -r requirements.txt     # numpy, pandas, matplotlib, pyspark 4.0.1
java -version                       # Spark needs Java 17 or 21
```

We ran everything with Python 3.11, PySpark 4.0.1 and Java 17 on Windows. With Python
3.13 on Windows, Spark's Python workers crashed for us, so use Python 3.11. On Windows,
run every command below with `py -3.11` instead of `python`.

Download the Instacart Market Basket Analysis dataset from Kaggle and put the six CSVs
directly in `data/`:

```
data/orders.csv
data/order_products__prior.csv
data/order_products__train.csv
data/products.csv
data/aisles.csv
data/departments.csv
```

## 2. Reproduce the reported 10% results

Run these from this folder, in order. They are exactly the settings used in the report:
a 10% sample of users with random seed 0; supports 1%, 0.5%, 0.1% and 0.05% at the
product level and 5%, 2%, 1% and 0.5% at the aisle level; Spark partitions
1, 2, 4, 8, 16, 32 at the product level and 1, 2, 4, 8 at the aisle level.

```bash
python tests/test_correctness.py
python -m fim.data --data data --out cache_0.1 --sample-frac 0.1
python -m fim.bench_python --cache cache_0.1 --level product --supports 0.01,0.005,0.001,0.0005 --out results_0.1
python -m fim.bench_python --cache cache_0.1 --level aisle   --supports 0.05,0.02,0.01,0.005    --out results_0.1
python -m fim.bench_spark  --cache cache_0.1 --level product --supports 0.01,0.005,0.001,0.0005 --partitions 1,2,4,8,16,32 --out results_0.1
python -m fim.bench_spark  --cache cache_0.1 --level aisle   --supports 0.05,0.02,0.01,0.005    --partitions 1,2,4,8       --out results_0.1
python -m fim.verify --results results_0.1
python -m fim.pcy_analysis --cache cache_0.1 --level product --support 0.001 --out results_0.1
python -m fim.recommend --cache cache_0.1 --support 0.001 --out results_0.1/recommend.csv
python -m fim.plots --results results_0.1
python scripts/report_figures.py results_0.1 results_0.1/report_figures
python scripts/report_tables.py  results_0.1 results_0.1/report_tables
```

On Mac or Linux, `bash run_all.sh real 0.1` runs the same commands
(`PY="py -3.11" bash run_all.sh real 0.1` to pick the interpreter).
`bash run_all.sh synthetic` runs the whole pipeline on small fake data in Instacart format
to check a setup.

Runtimes vary between machines and between runs; the frequent itemsets do not.
The Spark product-level sweep took about 3 hours on our laptop. `bench_spark` saves its
CSV after every configuration, so an interrupted run keeps what it finished.

---

## 3. What each file does

| File | What it does |
|---|---|
| `fim/data.py` | Parses the CSVs into baskets: sorted tuples of dense integer IDs, at product or aisle level, cached as NumPy CSR arrays. `--sample-frac` samples users (seed 0), so each sampled user's history stays complete. Also builds the recommendation split (held-out basket = the user's Instacart train order). |
| `fim/common.py` | Shared code: the threshold `min_count(s, n)`, which rounds `s·n` to nine decimals before the ceiling and has a minimum of 1, plus candidate generation and counting for itemsets of size three and above. |
| `fim/apriori.py` | Apriori. |
| `fim/pcy.py` | PCY with 1,000,003 buckets by default; the bitmap is stored as one byte per bucket. |
| `fim/fpgrowth.py` | FP-Growth in Python: merges identical baskets, then two passes over the weighted baskets to build the tree, then recursive mining. |
| `fim/spark_algos.py` | SON (two MapReduce rounds, our Apriori in each partition at the same fractional support `s`) and Spark MLlib FP-Growth. |
| `fim/bench_python.py` | Tier A benchmark: peak memory (tracemalloc, MiB) in one run, then the median of 3 timed runs. |
| `fim/bench_spark.py` | Tier B benchmark: one untimed warm-up, then the median of 3 end-to-end timed runs. Timed runs include `rdd.count()`, and for MLlib, DataFrame creation. Also records a separately measured two-job Spark baseline. |
| `fim/verify.py` | Checks that all saved outputs are identical for every level and support. |
| `fim/pcy_analysis.py` | PCY bucket sweep. |
| `fim/recommend.py` | Rules and next-basket recommendation for both repeat-purchase policies, with and without popularity backfill. |
| `fim/plots.py` | Quick-look PNG figures. The recommendation chart uses the backfilled rows, as in the report. |
| `scripts/report_figures.py` | The exact PDF figures used in the report. |
| `scripts/report_tables.py` | The report's appendix tables (LaTeX). |
| `scripts/make_synthetic.py` | Small fake data in Instacart format, for testing. |
| `tests/test_correctness.py` | Every algorithm against brute force on small random data; SON and MLlib against Apriori. |

## 4. Outputs in `results_0.1/`

* `tierA_product.csv`, `tierA_aisle.csv`: Tier A runtime (median and all three runs), peak memory in MiB, passes, candidates, modeled pass-2 memory.
* `tierB_product.csv`, `tierB_aisle.csv`: Tier B end-to-end runtime, two-job Spark baseline, SON candidates and false positives.
* `pcy_buckets_product_s0.001.csv`: PCY bucket sweep.
* `recommend.csv`: hit rate, recall and precision at 10 (averages over users) and average list length, for each policy, method and backfill setting.
* `itemsets/`: every algorithm's frequent itemsets, used by `fim.verify`.
