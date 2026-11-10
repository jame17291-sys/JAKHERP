import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('saved_menu', ROOT/'deploy/release/inspect_saved_menu_mismatch.py')
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)

class SavedMenuReview(unittest.TestCase):
    def test_aggregates_removed_and_added_actions_without_user_identifiers(self):
        before=M.rows({'123':[[4,'ir.actions.client',5]],'456':[[4,'ir.actions.client',5]]})
        after=M.rows({'123':[[4,'ir.actions.client',6]],'456':[[4,'ir.actions.client',6]]})
        result=M.summarize(before,after,{('ir.ui.menu',4):'sample.menu',('ir.actions.client',5):'sample.old',('ir.actions.client',6):'sample.new'})
        self.assertEqual(result['affected_users'],2)
        self.assertEqual({r['action']:r['users'] for r in result['changes']},{'sample.old':2,'sample.new':2})
        self.assertNotIn('123',str(result));self.assertNotIn('456',str(result))

    def test_unchanged_comparison_is_empty(self):
        data=M.rows({'2':[[4,'ir.actions.client',5]]})
        self.assertEqual(M.summarize(data,data,{})['changes'],[])

    def test_rejects_non_native_models_and_invalid_ids(self):
        for entry in ([[1,'res.users',2]], [['4','ir.actions.client',5]], [[0,'ir.actions.client',1]]):
            with self.assertRaises(RuntimeError):M.rows({'2':entry})
