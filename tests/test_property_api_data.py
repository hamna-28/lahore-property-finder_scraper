import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select

import app.database as database
from app.models.property import Property
from app.routes import accounts, properties
from app.schemas.property import PropertySearchRequest
from app.utils.data_cleaner import clean_row


class PropertyApiDataTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database_path = database.DATABASE_PATH
        database.DATABASE_PATH = Path(self.temp_dir.name) / "test.sqlite3"
        database.initialize_database()
        self.user, _ = accounts.create_account(
            "Property Test",
            "property-test@example.com",
            "correct horse battery",
        )

    def tearDown(self):
        database.DATABASE_PATH = self.original_database_path
        self.temp_dir.cleanup()

    def test_clean_row_extracts_api_detail_fields(self):
        source = {
            "externalID": "listing-1",
            "slug": "house-in-lahore",
            "amenities": ["Bedrooms: 3", "Bathrooms: 2", "Parking"],
            "geography": {"lat": 31.5, "lng": 74.3},
            "coverPhoto": "https://zameen.com/images/cover.jpg",
            "photoCount": 8,
            "shortDescription": "Three bedroom home",
            "furnishingStatus": "furnished",
            "completionStatus": "complete",
            "agency": {"name": "Example Agency"},
            "contactName": "Example Agent",
            "phoneNumber": "03001234567",
        }

        row = clean_row(source)

        self.assertEqual(row["Amenities"], source["amenities"])
        self.assertEqual((row["Latitude"], row["Longitude"]), (31.5, 74.3))
        self.assertEqual(row["Images"], [source["coverPhoto"]])
        for field in (
            "coverPhoto", "photoCount", "shortDescription", "furnishingStatus",
            "completionStatus", "agency", "contactName", "phoneNumber",
        ):
            self.assertEqual(row[field], source[field])
        self.assertEqual(row["Bedrooms"], 3)
        self.assertEqual(row["Bathrooms"], 2)

    def test_private_cover_photo_url_uses_public_thumbnail_cdn(self):
        source = {
            "externalID": "listing-1",
            "coverPhoto": {
                "id": 301371065,
                "externalID": "listing-1",
                "url": (
                    "https://zameen-dev.s3.eu-west-1.amazonaws.com/"
                    "image/301371065/photo-hash"
                ),
            },
        }

        row = clean_row(source)

        self.assertEqual(
            row["Images"],
            ["https://media.zameen.com/thumbnails/301371065-800x600.webp"],
        )

    def test_search_results_persist_and_details_are_read_from_sqlite(self):
        source = {"externalID": "listing-1", "contactName": "Saved Agent"}
        property_row = {
            "Listing ID": "listing-1",
            "Contact Name": "Saved Agent",
            "contactName": "Saved Agent",
            "_source": source,
        }

        properties._save_search_results(
            self.user["id"],
            PropertySearchRequest(),
            {"candidate_count": 1, "returned_count": 1},
            [property_row],
        )
        response = properties.property_details("listing-1")

        self.assertEqual(response["property"]["Contact Name"], "Saved Agent")
        self.assertNotIn("_source", response["property"])
        with database.SessionLocal() as session:
            saved = session.scalar(select(Property).where(Property.listing_id == "listing-1"))
        self.assertEqual(saved.data["_source"], source)
        with self.assertRaises(HTTPException) as error:
            properties.property_details("missing-listing")
        self.assertEqual(error.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
