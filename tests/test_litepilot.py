import tempfile
import unittest
from pathlib import Path
from litepilot import Store, calculate, dispatch, ask_ai, valid_url

class CalcTest(unittest.TestCase):
    def test_arithmetic(self):
        self.assertEqual(calculate("2+3*4"), 14)
        self.assertEqual(calculate("-(2**3)+10"), 2)
        self.assertEqual(calculate("5//2"), 2)
    def test_unsafe(self):
        for query in ["__import__('os')", "2**999999", "True", "[1]", "1e400", "1j"]:
            with self.subTest(query=query):
                with self.assertRaises(ValueError):
                    calculate(query)
    def test_zero_division(self):
        with self.assertRaises(ZeroDivisionError):
            calculate("1/0")

class StoreTest(unittest.TestCase):
    def test_notes_tasks_persist(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"db.sqlite"
            db = Store(path)
            self.assertEqual(db.note("100% Hindi नमस्ते"), 1)
            self.assertEqual(db.note("other"), 2)
            self.assertEqual(db.todo("study"), 1)
            self.assertTrue(db.done(1))
            self.assertFalse(db.done(1))
            db.close()
            db = Store(path)
            self.assertEqual(db.notes("%"), [(1,"100% Hindi नमस्ते")])
            self.assertEqual(db.todos(), [(1,"study",1)])
            db.close()
    def test_dispatch(self):
        db = Store(":memory:")
        try:
            self.assertIn("Saved", dispatch("/note hey",db))
            self.assertIn("hey", dispatch("/notes",db))
            self.assertIn("Added", dispatch("/todo homework",db))
            self.assertIn("Task completed", dispatch("/done 1",db))
            self.assertIn("[x]", dispatch("/todos",db))
            self.assertEqual(dispatch("/calc 4*7",db), "28")
            self.assertEqual(dispatch("/ask hi",db, ai=lambda q:"answer:"+q), "answer:hi")
            with self.assertRaises(ValueError):
                dispatch("/done abc",db)
        finally:
            db.close()
    def test_search_escaped(self):
        db=Store(":memory:")
        urls=[]
        try:
            dispatch("/search a & b",db,opener=lambda u:urls.append(u) or True)
            self.assertIn("a+%26+b",urls[0])
        finally:
            db.close()

class SafetyTest(unittest.TestCase):
    def test_no_ai_without_config(self):
        with self.assertRaises(ValueError):
            ask_ai("hello",{})
    def test_reject_invalid_url(self):
        for url in ["file:///etc/passwd","javascript:alert(1)","https://u:p@example.com"]:
            with self.assertRaises(ValueError):
                valid_url(url)
        self.assertEqual(valid_url("https://example.com"),"https://example.com")
    def test_api_https_required(self):
        with self.assertRaises(ValueError):
            ask_ai("hello", {"LITEPILOT_API_URL":"http://example.com",
                             "LITEPILOT_API_KEY":"test","LITEPILOT_MODEL":"test"})

if __name__=="__main__":
    unittest.main()
