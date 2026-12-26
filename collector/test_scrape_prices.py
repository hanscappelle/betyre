import importlib.util
from pathlib import Path
import sqlite3
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_scraper(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCRAPERS = (
    load_scraper("local_scraper", PROJECT_ROOT / "scrape_prices.py"),
    load_scraper("remote_scraper", PROJECT_ROOT / "collector" / "scrape_prices.py"),
)


def parse_product_name(scraper, title_markup):
    parser = scraper.ListingParser()
    parser.feed(
        '<div class="product-list-item">'
        '<a class="product-list-item__content" href="https://example.com/tyre" '
        'data-gtm--select-item-identifier-param="123">'
        f"{title_markup}"
        "<span>180/55R17</span>"
        '<div><span class="price__amount--value">100,00</span></div>'
        "</a></div>"
    )
    return parser.products[0]["name"]


class ProductNameTests(unittest.TestCase):
    def test_removes_favorites_label_prefix_variants(self):
        for scraper in SCRAPERS:
            for title in (
                "Toevoegen aan favorieten - Tyre Model",
                "Toevoegen aan favorieten – Tyre Model",
                "Toevoegen aan favorieten — Tyre Model",
                "<span>Toevoegen aan favorieten</span><span>Tyre Model</span>",
            ):
                with self.subTest(scraper=scraper.__name__, title=title):
                    self.assertEqual(
                        parse_product_name(scraper, title),
                        "Tyre Model",
                    )

    def test_leaves_regular_product_names_unchanged(self):
        for scraper in SCRAPERS:
            with self.subTest(scraper=scraper.__name__):
                self.assertEqual(
                    parse_product_name(scraper, "Tyre Model"),
                    "Tyre Model",
                )

    def test_local_scrape_cleans_existing_product_names(self):
        connection = sqlite3.connect(":memory:")
        connection.executescript(
            """
            CREATE TABLE products (
                product_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                size TEXT NOT NULL,
                url TEXT NOT NULL
            );
            CREATE TABLE price_observations (
                observed_at TEXT NOT NULL,
                product_id TEXT NOT NULL,
                price_eur NUMERIC NOT NULL,
                PRIMARY KEY (observed_at, product_id)
            );
            INSERT INTO products VALUES (
                'old', 'Toevoegen aan favorieten – Old Tyre',
                '180/55R17', 'https://example.com/old'
            );
            """
        )

        SCRAPERS[0].save_observations(connection, "2026-12-26", [])

        self.assertEqual(
            connection.execute(
                "SELECT name FROM products WHERE product_id = 'old'"
            ).fetchone()[0],
            "Old Tyre",
        )


if __name__ == "__main__":
    unittest.main()
