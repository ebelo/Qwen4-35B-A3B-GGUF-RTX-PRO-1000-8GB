"""No GPU, profiler or model needed."""
import sqlite3
from pathlib import Path
import tempfile
import unittest

from trace import analyze, duration, union


class ProfileTests(unittest.TestCase):
    def test_intervals(self):
        self.assertEqual(union([]), [])
        self.assertEqual(union([(5, 8), (0, 2), (1, 5), (6, 7), (8, 8), (11, 14)]),
                         [(0, 8), (11, 14)])
        self.assertEqual(duration([(1, 8), (3, 11), (1, 8)]), 10)

    def test_partial_windows_and_parallel_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'example.sqlite'
            c = sqlite3.connect(db)
            c.executescript("""
                CREATE TABLE StringIds(id, value);
                INSERT INTO StringIds VALUES (1,'route_topk_logits'),(2,'select_walk_kernel'),
                    (3,'gdn_step_commit_layers_kernel'),(4,'cudaGraphLaunch_v10000'),
                    (5,'cudaStreamSynchronize_v3020');
                CREATE TABLE CUPTI_ACTIVITY_KIND_KERNEL
                    (start,end,graphId,correlationId,shortName,globalPid,contextId);
                INSERT INTO CUPTI_ACTIVITY_KIND_KERNEL VALUES (-3,2,1,0,1,1,1),
                    (2,7,1,10,1,1,1),(5,8,1,10,1,1,1),(9,10,2,11,2,1,1),
                    (8,9,3,12,3,1,1),(13,19,1,13,1,1,1);
                CREATE TABLE CUPTI_ACTIVITY_KIND_RUNTIME(start,end,correlationId,nameId);
                INSERT INTO CUPTI_ACTIVITY_KIND_RUNTIME VALUES (0,1,10,4),(2,12,14,5),(12,13,13,4);
                CREATE TABLE CUPTI_ACTIVITY_KIND_MEMCPY(start,end,copyKind,bytes);
                INSERT INTO CUPTI_ACTIVITY_KIND_MEMCPY VALUES (7,11,1,100),(4,5,2,30),(14,18,1,300);
            """)
            c.close()
            summary = analyze(db)
            self.assertEqual(summary['span_ns'], 12)
            self.assertEqual(summary['exclusive_ns'], {'kernel_only': 6, 'copy_only': 1,
                                                       'both': 4, 'neither': 1})
            self.assertEqual(summary['gpu_overlap_ns']['sync'], 9)
            self.assertEqual(summary['bytes_by_copy_start'], {'H2D': 100, 'D2H': 30})


if __name__ == '__main__':
    unittest.main()
