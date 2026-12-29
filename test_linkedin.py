import unittest
from urllib.parse import parse_qs, urlparse

import linkedin


class KeywordMatchingTests(unittest.TestCase):
    def test_parse_keywords_trims_and_deduplicates(self):
        self.assertEqual(linkedin.parse_keywords(" Java Developer, Spring Boot, Java Developer "),
                         ["Java Developer", "Spring Boot"])
        self.assertEqual(linkedin.parse_keywords("React, react"), ["React"])

    def test_parse_keywords_rejects_empty_input(self):
        with self.assertRaises(ValueError):
            linkedin.parse_keywords(" , ")

    def test_title_matching_accepts_typos_and_any_keyword(self):
        self.assertTrue(linkedin.title_matches_keywords("Senior Jvaa Developer", ["Java Developer"]))
        self.assertTrue(linkedin.title_matches_keywords("Senior Java Developer", ["React Developer", "Java Developer"]))
        self.assertTrue(linkedin.title_matches_keywords("Cloud Engineer", ["React Developer", "Cloud Engineer"]))

    def test_title_matching_rejects_unrelated_titles(self):
        self.assertFalse(linkedin.title_matches_keywords("Data Analyst", ["Java Developer"]))

    def test_matching_title_falls_back_to_a_line_with_a_user_keyword(self):
        text = "Consultant availability\nReact developer available for contract\nLocation: USA"
        self.assertEqual(linkedin.matching_title(text, ["React developer", "Cloud Engineer"]),
                         "React developer available for contract")

    def test_build_query_uses_user_keywords_as_alternatives(self):
        query = linkedin.build_query(["React developer", "cloud engineer"])
        self.assertEqual(query, '("React developer" OR "cloud engineer")')
        self.assertNotIn("C2C", query)
        self.assertNotIn("Bench", query)

    def test_post_query_includes_optional_location_and_employment_types(self):
        query = linkedin.build_query(
            ["MERN stack developer"],
            "Gujarat",
            ["full-time", "part-time", "internship"],
        )
        self.assertEqual(
            query,
            '("MERN stack developer") AND "Gujarat" AND ("Full-Time" OR "Part-Time" OR "Internship")',
        )

    def test_employment_type_parser_accepts_supported_values(self):
        self.assertEqual(
            linkedin.parse_employment_types("Full time, part-time, internship, full-time"),
            ["full-time", "part-time", "internship"],
        )

    def test_post_filters_match_location_and_employment_type(self):
        self.assertTrue(linkedin.matches_location("Ahmedabad, Gujarat, India", "Gujarat"))
        self.assertFalse(linkedin.matches_location("Ahmedabad, India", "Gujarat"))
        self.assertTrue(linkedin.matches_employment_type("Full Time | Hybrid", ["full-time"]))
        self.assertFalse(linkedin.matches_employment_type("Contract | Hybrid", ["internship"]))

    def test_jobs_url_applies_location_date_and_type_filters(self):
        params = parse_qs(urlparse(linkedin.build_jobs_url(
            ["MERN stack developer"],
            "Gujarat",
            ["full-time", "part-time", "internship"],
            posting_date="24h",
        )).query)
        self.assertEqual(params["location"], ["Gujarat"])
        self.assertEqual(params["f_TPR"], ["r86400"])
        self.assertEqual(params["f_JT"], ["F,P,I"])

    def test_jobs_url_applies_experience_remote_and_custom_date(self):
        params = parse_qs(urlparse(linkedin.build_jobs_url(
            ["MERN stack developer"],
            experience_level="junior",
            remote_preference="remote",
            posting_date="week",
        )).query)
        self.assertEqual(params["f_E"], ["2,3"])
        self.assertEqual(params["f_WT"], ["2"])
        self.assertEqual(params["f_TPR"], ["r604800"])

    def test_posting_date_and_remote_parsers_allow_no_filter(self):
        self.assertEqual(linkedin.parse_posting_date(""), "any")
        self.assertEqual(linkedin.parse_remote_preference(""), "any")
        self.assertEqual(linkedin.parse_remote_preference("no"), "exclude_remote")
        self.assertTrue(linkedin.matches_remote_preference("On-site role", ""))
        params = parse_qs(urlparse(linkedin.build_jobs_url(
            ["React Developer"], remote_preference="exclude_remote"
        )).query)
        self.assertEqual(params["f_WT"], ["1,3"])

    def test_blank_optional_filters_add_no_constraints(self):
        params = parse_qs(urlparse(linkedin.build_jobs_url(
            ["MERN stack developer"], posting_date="any"
        )).query)
        self.assertEqual(params, {"keywords": ['"MERN stack developer"']})

    def test_posts_query_applies_hiring_experience_and_remote_filters(self):
        params = parse_qs(urlparse(linkedin.build_url(
            ["React Developer"],
            experience_level="junior",
            remote_preference="remote",
            posting_date="week",
        )).query)
        query = params["keywords"][0]
        self.assertIn('"junior"', query)
        self.assertIn('"Remote"', query)
        self.assertIn('"we are hiring"', query)
        self.assertEqual(params["datePosted"], ['"past-week"'])


if __name__ == "__main__":
    unittest.main()
