# /// script
# requires-python = ">=3.11"
# ///
import unittest

from docs_examples import partition_python_members


class PartitionPythonMembersTestCase(unittest.TestCase):
    def test_members_without_conflicts_share_one_environment(self) -> None:
        self.assertEqual(
            partition_python_members(["anthropic", "openai", "groq"], []),
            [["anthropic", "openai", "groq"]],
        )

    def test_conflicting_members_get_separate_environments(self) -> None:
        conflicts = [{"semantic-kernel", "anthropic"}, {"semantic-kernel", "openai"}]
        self.assertEqual(
            partition_python_members(["anthropic", "groq", "openai", "semantic-kernel"], conflicts),
            [["anthropic", "groq", "openai"], ["semantic-kernel"]],
        )

    def test_a_member_joins_the_first_environment_it_fits(self) -> None:
        conflicts = [{"a", "b"}, {"a", "c"}, {"b", "d"}]
        self.assertEqual(
            partition_python_members(["a", "b", "c", "d"], conflicts),
            [["a", "d"], ["b", "c"]],
        )

    def test_a_conflict_of_three_needs_all_three(self) -> None:
        conflicts = [{"a", "b", "c"}]
        self.assertEqual(
            partition_python_members(["a", "b", "c"], conflicts),
            [["a", "b"], ["c"]],
        )


if __name__ == "__main__":
    unittest.main()
