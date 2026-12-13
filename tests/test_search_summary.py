import unittest
from unittest.mock import patch

from app.scraper import api_scraper
from app.schemas.property import PropertySearchRequest
from app.services import property_service


class SearchSummaryTests(unittest.TestCase):
    def test_summary_separates_pre_bedroom_candidates_from_returned_listings(self):
        hits = [
            {"_source": {"externalID": "one"}},
            {"_source": {"externalID": "two"}},
            {"_source": {"externalID": "three"}},
        ]
        bedroom_counts = {"one": 5, "two": 3, "three": None}

        def cleaned_listing(source):
            return {"Listing ID": source["externalID"], "Bedrooms": bedroom_counts[source["externalID"]]}

        summary = {}
        with (
            patch.object(api_scraper, "fetch_page", return_value=hits),
            patch.object(api_scraper, "clean_row", side_effect=cleaned_listing),
        ):
            properties = api_scraper.scrape_properties(
                bedrooms=5,
                max_pages=1,
                summary=summary,
            )

        self.assertEqual(len(properties), 1)
        self.assertEqual(properties[0]["Listing ID"], "one")
        self.assertEqual(
            summary,
            {"scanned_hits": 3, "candidate_count": 3, "returned_count": 1},
        )

    def test_search_service_keeps_candidate_summary_with_cached_results(self):
        property_service._cache.clear()
        filters = PropertySearchRequest(place="DHA")
        scraped_summary = {
            "scanned_hits": 25,
            "candidate_count": 34,
            "returned_count": 1,
        }

        def fake_scrape(**kwargs):
            kwargs["summary"].update(scraped_summary)
            return [{"Listing ID": "one"}]

        with patch.object(property_service, "scrape_properties", side_effect=fake_scrape) as scrape:
            results, summary = property_service.search_properties_with_summary(
                filters,
                cache_namespace="summary-test",
            )
            cached_results, cached_summary = property_service.search_properties_with_summary(
                filters,
                cache_namespace="summary-test",
            )

        self.assertEqual(results, [{"Listing ID": "one"}])
        self.assertEqual(cached_results, results)
        self.assertEqual(summary, scraped_summary)
        self.assertEqual(cached_summary, scraped_summary)
        scrape.assert_called_once()


if __name__ == "__main__":
    unittest.main()
