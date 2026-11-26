# Query plans

Measured with `backend/perf.py` on PostgreSQL 17 in Docker: 100,000 leave requests (made with
`generate_series`), 5,000 employees, 4,899 pending requests. Each query runs once first, so the data is
already in memory. Times change a little from run to run; the number of buffers (8 kB pages read) is steadier.

| Query | Before | After | Buffers before | Buffers after | Index |
|---|---|---|---|---|---|
| Pending queue of a manager | 3.672 ms | 0.071 ms | 1590 | 198 | `ix_leave_requests_pending` (partial) |
| History of an employee | 2.155 ms | 0.023 ms | 1539 | 23 | `ix_leave_requests_history` (composite) |
| Employee name search | 1.320 ms | 0.017 ms | 72 | 10 | `ix_employees_name` (pg_trgm) |

## Pending queue of a manager

The index only has PENDING rows, about 5% of the table, so it is small. `employee_id` comes first because the
query looks up each team member; `start_date, id` come next because that is the sort order.

Before:

```
Limit  (cost=2877.21..2877.26 rows=20 width=156) (actual time=3.645..3.647 rows=20 loops=1)
  Buffers: shared hit=1590
  ->  Sort  (cost=2877.21..2877.33 rows=47 width=156) (actual time=3.645..3.646 rows=20 loops=1)
        Sort Key: leave_requests.start_date, leave_requests.id
        Sort Method: top-N heapsort  Memory: 27kB
        Buffers: shared hit=1590
        ->  Hash Join  (cost=74.32..2875.96 rows=47 width=156) (actual time=3.235..3.636 rows=49 loops=1)
              Hash Cond: (leave_requests.employee_id = employees.id)
              Buffers: shared hit=1590
              ->  Seq Scan on leave_requests  (cost=0.00..2789.00 rows=4813 width=156) (actual time=3.204..3.460 rows=4899 loops=1)
                    Filter: (status = 'PENDING'::text)
                    Rows Removed by Filter: 95101
                    Buffers: shared hit=1539
              ->  Hash  (cost=73.70..73.70 rows=49 width=8) (actual time=0.025..0.026 rows=49 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 10kB
                    Buffers: shared hit=51
                    ->  Bitmap Heap Scan on employees  (cost=4.66..73.70 rows=49 width=8) (actual time=0.011..0.021 rows=49 loops=1)
                          Recheck Cond: (manager_id = 7)
                          Heap Blocks: exact=49
                          Buffers: shared hit=51
                          ->  Bitmap Index Scan on ix_employees_manager_id  (cost=0.00..4.65 rows=49 width=0) (actual time=0.007..0.007 rows=49 loops=1)
                                Index Cond: (manager_id = 7)
                                Buffers: shared hit=2
Planning:
  Buffers: shared hit=5
Planning Time: 0.109 ms
Execution Time: 3.672 ms
```

After:

```
Limit  (cost=390.22..390.27 rows=20 width=156) (actual time=0.055..0.057 rows=20 loops=1)
  Buffers: shared hit=198
  ->  Sort  (cost=390.22..390.35 rows=50 width=156) (actual time=0.055..0.056 rows=20 loops=1)
        Sort Key: leave_requests.start_date, leave_requests.id
        Sort Method: top-N heapsort  Memory: 27kB
        Buffers: shared hit=198
        ->  Nested Loop  (cost=4.94..388.89 rows=50 width=156) (actual time=0.010..0.048 rows=49 loops=1)
              Buffers: shared hit=198
              ->  Bitmap Heap Scan on employees  (cost=4.66..73.70 rows=49 width=8) (actual time=0.006..0.015 rows=49 loops=1)
                    Recheck Cond: (manager_id = 7)
                    Heap Blocks: exact=49
                    Buffers: shared hit=51
                    ->  Bitmap Index Scan on ix_employees_manager_id  (cost=0.00..4.65 rows=49 width=0) (actual time=0.004..0.004 rows=49 loops=1)
                          Index Cond: (manager_id = 7)
                          Buffers: shared hit=2
              ->  Index Scan using ix_leave_requests_pending on leave_requests  (cost=0.28..6.42 rows=1 width=156) (actual time=0.000..0.001 rows=1 loops=49)
                    Index Cond: (employee_id = employees.id)
                    Buffers: shared hit=147
Planning:
  Buffers: shared hit=13
Planning Time: 0.084 ms
Execution Time: 0.071 ms
```

## History of an employee

`employee_id` comes first because it is compared with `=`. `start_date DESC, id DESC` are the sort order, and `id`
makes the order the same every time when two requests have the same date. For one person's 20 rows the planner
still prefers a bitmap scan and a small sort.

Before:

```
Limit  (cost=2789.43..2789.48 rows=20 width=156) (actual time=2.150..2.151 rows=20 loops=1)
  Buffers: shared hit=1539
  ->  Sort  (cost=2789.43..2789.48 rows=20 width=156) (actual time=2.150..2.150 rows=20 loops=1)
        Sort Key: start_date DESC, id DESC
        Sort Method: quicksort  Memory: 27kB
        Buffers: shared hit=1539
        ->  Seq Scan on leave_requests  (cost=0.00..2789.00 rows=20 width=156) (actual time=0.100..2.146 rows=20 loops=1)
              Filter: (employee_id = 2500)
              Rows Removed by Filter: 99980
              Buffers: shared hit=1539
Planning:
  Buffers: shared hit=1
Planning Time: 0.020 ms
Execution Time: 2.155 ms
```

After:

```
Limit  (cost=78.41..78.46 rows=20 width=156) (actual time=0.013..0.014 rows=20 loops=1)
  Buffers: shared hit=23
  ->  Sort  (cost=78.41..78.46 rows=20 width=156) (actual time=0.013..0.014 rows=20 loops=1)
        Sort Key: start_date DESC, id DESC
        Sort Method: quicksort  Memory: 27kB
        Buffers: shared hit=23
        ->  Bitmap Heap Scan on leave_requests  (cost=4.57..77.98 rows=20 width=156) (actual time=0.007..0.011 rows=20 loops=1)
              Recheck Cond: (employee_id = 2500)
              Heap Blocks: exact=20
              Buffers: shared hit=23
              ->  Bitmap Index Scan on ix_leave_requests_history  (cost=0.00..4.57 rows=20 width=0) (actual time=0.004..0.004 rows=20 loops=1)
                    Index Cond: (employee_id = 2500)
                    Buffers: shared hit=3
Planning:
  Buffers: shared hit=1
Planning Time: 0.020 ms
Execution Time: 0.023 ms
```

## Employee name search

A B-tree cannot help with `'%text%'` because the start is unknown. The trigram index splits names into groups of
three letters. Searches shorter than three letters cannot use it well.

The query is the same SQL the app sends: the search text is a parameter, `ILIKE '%' || :text || '%'`.
PostgreSQL puts the value in before planning, so the plan shows `'%c4ca42%'` and still uses the index.

Before:

```
Limit  (cost=134.51..134.51 rows=1 width=47) (actual time=1.318..1.318 rows=1 loops=1)
  Buffers: shared hit=72
  ->  Sort  (cost=134.51..134.51 rows=1 width=47) (actual time=1.318..1.318 rows=1 loops=1)
        Sort Key: name
        Sort Method: quicksort  Memory: 25kB
        Buffers: shared hit=72
        ->  Seq Scan on employees  (cost=0.00..134.50 rows=1 width=47) (actual time=0.020..1.317 rows=1 loops=1)
              Filter: (name ~~* '%c4ca42%'::text)
              Rows Removed by Filter: 4999
              Buffers: shared hit=72
Planning Time: 0.047 ms
Execution Time: 1.320 ms
```

After:

```
Limit  (cost=42.92..42.93 rows=1 width=47) (actual time=0.010..0.010 rows=1 loops=1)
  Buffers: shared hit=10
  ->  Sort  (cost=42.92..42.93 rows=1 width=47) (actual time=0.010..0.010 rows=1 loops=1)
        Sort Key: name
        Sort Method: quicksort  Memory: 25kB
        Buffers: shared hit=10
        ->  Bitmap Heap Scan on employees  (cost=38.90..42.91 rows=1 width=47) (actual time=0.009..0.009 rows=1 loops=1)
              Recheck Cond: (name ~~* '%c4ca42%'::text)
              Heap Blocks: exact=1
              Buffers: shared hit=10
              ->  Bitmap Index Scan on ix_employees_name  (cost=0.00..38.90 rows=1 width=0) (actual time=0.007..0.007 rows=1 loops=1)
                    Index Cond: (name ~~* '%c4ca42%'::text)
                    Buffers: shared hit=9
Planning:
  Buffers: shared hit=1
Planning Time: 0.044 ms
Execution Time: 0.017 ms
```

## OFFSET or keyset

Page 96 of an employee with 2,000 requests.

| | Time | Buffers |
|---|---|---|
| OFFSET 1900 | 0.373 ms | 43 |
| Keyset | 0.025 ms | 5 |

OFFSET reads all 2,000 rows, sorts them and throws 1,900 away. Keyset starts from the last row of the previous
page, so the condition goes into the index and it only reads the 100 rows that are left. The API uses keyset: `next_cursor` is the
date and id of the last row.

OFFSET:

```
Limit  (cost=1814.03..1814.08 rows=20 width=156) (actual time=0.344..0.346 rows=20 loops=1)
  Buffers: shared hit=43
  ->  Sort  (cost=1809.28..1814.21 rows=1970 width=156) (actual time=0.262..0.306 rows=1920 loops=1)
        Sort Key: start_date DESC, id DESC
        Sort Method: quicksort  Memory: 314kB
        Buffers: shared hit=43
        ->  Bitmap Heap Scan on leave_requests  (cost=55.68..1701.48 rows=1970 width=156) (actual time=0.031..0.109 rows=2000 loops=1)
              Recheck Cond: (employee_id = 101)
              Heap Blocks: exact=31
              Buffers: shared hit=43
              ->  Bitmap Index Scan on ix_leave_requests_history  (cost=0.00..55.19 rows=1970 width=0) (actual time=0.028..0.028 rows=2000 loops=1)
                    Index Cond: (employee_id = 101)
                    Buffers: shared hit=12
Planning:
  Buffers: shared hit=1
Planning Time: 0.019 ms
Execution Time: 0.373 ms
```

Keyset:

```
Limit  (cost=12.27..12.27 rows=2 width=156) (actual time=0.015..0.017 rows=20 loops=1)
  Buffers: shared hit=5
  ->  Sort  (cost=12.27..12.27 rows=2 width=156) (actual time=0.015..0.016 rows=20 loops=1)
        Sort Key: start_date DESC, id DESC
        Sort Method: top-N heapsort  Memory: 30kB
        Buffers: shared hit=5
        ->  Bitmap Heap Scan on leave_requests  (cost=4.44..12.26 rows=2 width=156) (actual time=0.007..0.010 rows=100 loops=1)
              Recheck Cond: ((employee_id = 101) AND (ROW(start_date, id) < ROW('2018-04-11'::date, 101)))
              Heap Blocks: exact=2
              Buffers: shared hit=5
              ->  Bitmap Index Scan on ix_leave_requests_history  (cost=0.00..4.44 rows=2 width=0) (actual time=0.005..0.005 rows=100 loops=1)
                    Index Cond: ((employee_id = 101) AND (ROW(start_date, id) < ROW('2018-04-11'::date, 101)))
                    Buffers: shared hit=3
Planning:
  Buffers: shared hit=1
Planning Time: 0.019 ms
Execution Time: 0.025 ms
```

## Concurrency

`test_parallel_approvals_cannot_overspend` approves two requests of 2 days at the same moment with 3 days left. With
`FOR UPDATE` on the balance row one of them is refused. When the lock is taken out of `_balance_row`, both are
approved and the test fails.
