import unittest
from unittest.mock import AsyncMock, patch
from xml.etree import ElementTree

from opds_abs.feeds.series_feed import SeriesFeedGenerator


def make_item(item_id, series):
    metadata = {"title": item_id, "authorName": "Author", "authors": [{"name": "Author"}]}
    if series != "absent":
        metadata["series"] = series
    return {"id": item_id, "addedAt": 0, "media": {"metadata": metadata, "ebookFormat": "epub"}}


class SeriesFeedTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.generator = SeriesFeedGenerator()
        self.items = [
            make_item("ten", {"sequence": "10"}),
            make_item("null", {"sequence": None}),
            make_item("one-and-half", {"sequence": "1.5"}),
            make_item("missing", {}),
            make_item("no-series", "absent"),
            make_item("null-series", None),
            make_item("two", {"sequence": 2}),
        ]
        self.expected = ["null", "missing", "no-series", "null-series", "one-and-half", "two", "ten"]

    async def test_feed_sorts_missing_sequences_before_paginating(self):
        with (
            patch("opds_abs.feeds.series_feed.PAGINATION_ENABLED", True),
            patch("opds_abs.feeds.series_feed.get_cached_series_details",
                  new=AsyncMock(return_value={"name": "Series"})),
            patch("opds_abs.utils.cache_utils.get_cached_series_items",
                  new=AsyncMock(return_value=self.items)),
            patch("opds_abs.feeds.series_feed.get_download_urls_from_item",
                  new=AsyncMock(return_value=[{"ino": "file"}])),
        ):
            ids = []
            for page in range(1, 4):
                response = await self.generator.generate_series_items_feed(
                    "user", "library", "series", page=page, per_page=3
                )
                self.assertEqual(response.status_code, 200)
                root = ElementTree.fromstring(response.body)
                ids.extend(entry.find("{http://www.w3.org/2005/Atom}id").text
                           for entry in root.findall("{http://www.w3.org/2005/Atom}entry"))

        self.assertEqual(ids, self.expected)

    async def test_filter_items_uses_same_sequence_order(self):
        details = {"name": "Series", "books": [{"id": item["id"]} for item in self.items]}
        with (
            patch("opds_abs.feeds.series_feed.get_cached_series_details",
                  new=AsyncMock(return_value=details)),
            patch("opds_abs.feeds.series_feed.get_cached_library_items",
                  new=AsyncMock(return_value=self.items)),
            patch("opds_abs.feeds.series_feed.fetch_from_api", new=AsyncMock()) as fetch,
        ):
            items, result_details = await self.generator.filter_items_by_series_id(
                "user", "library", "series"
            )

        self.assertEqual([item["id"] for item in items], self.expected)
        self.assertEqual(result_details["name"], "Series")
        fetch.assert_not_awaited()
