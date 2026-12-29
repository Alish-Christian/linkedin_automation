import unittest
from unittest.mock import patch

import search_query_generator


class SearchQueryExpansionTests(unittest.TestCase):
    def test_exact_role_groups_keep_user_titles_without_expansion(self):
        self.assertEqual(
            search_query_generator.exact_role_groups(["MERN developer"]),
            [{"original": "MERN developer", "alternative_titles": [], "related_skills": []}],
        )

    def test_expansion_preserves_originals_and_deduplicates_terms(self):
        result = {
            "groups": [{
                "original": "MERN developer",
                "alternative_titles": ["MERN Stack Developer", "MERN stack developer"],
                "related_skills": ["React.js", "Node.js"],
            }]
        }
        with patch("search_query_generator.ai.ask", return_value=result):
            groups = search_query_generator.expand_role_groups(["MERN developer"])
        self.assertEqual(groups[0]["original"], "MERN developer")
        self.assertEqual(groups[0]["alternative_titles"], ["MERN Stack Developer"])
        self.assertEqual(groups[0]["related_skills"], ["React.js", "Node.js"])

    def test_expansion_rejects_missing_input_titles(self):
        with patch("search_query_generator.ai.ask", return_value={"groups": []}):
            with self.assertRaises(ValueError):
                search_query_generator.expand_role_groups(["MERN developer"])


if __name__ == "__main__":
    unittest.main()
