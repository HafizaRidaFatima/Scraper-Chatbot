import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from backend.routes.scraper import (
    _deduplicate_metadata_value,
    _retrieve_metadata_chunks,
)


class MetadataRetrievalTests(unittest.TestCase):
    def test_deduplicates_repeated_values_without_breaking_thousands(self):
        self.assertEqual(
            _deduplicate_metadata_value("Widget A, Widget A"),
            "Widget A",
        )
        self.assertEqual(
            _deduplicate_metadata_value("$1,000, $1,000"),
            "$1,000",
        )

    def test_retrieves_chunks_for_each_requested_detail(self):
        queries = []

        def fake_retrieve(_db, _site_id, query):
            queries.append(query)
            base_id = 1 if "price" in query else 3
            return [
                SimpleNamespace(id=base_id, content="first"),
                SimpleNamespace(id=base_id + 1, content="second"),
            ]

        retrieve_module = ModuleType("backend.query.retrieve")
        retrieve_module.retrieve = fake_retrieve
        rerank_module = ModuleType("backend.query.rerank")
        rerank_module.rerank = lambda _query, chunks: chunks

        with patch.dict(
            sys.modules,
            {
                "backend.query.retrieve": retrieve_module,
                "backend.query.rerank": rerank_module,
            },
        ):
            chunks = _retrieve_metadata_chunks(
                object(),
                1,
                ["price", "shipping policy"],
            )

        self.assertEqual(len(chunks), 4)
        self.assertEqual(len(queries), 2)
        self.assertIn("price", queries[0])
        self.assertIn("shipping policy", queries[1])


if __name__ == "__main__":
    unittest.main()
