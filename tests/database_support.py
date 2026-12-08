"""Destructive fixtures require the test runner's owned, temporary database."""

import json
import os
import re
import unittest
from contextlib import contextmanager
from pathlib import Path

from voicecart.database import Database, parse_local_dsn


def isolated_database() -> Database:
    dsn = os.environ.get("VOICECART_TEST_DSN")
    root = os.environ.get("VOICECART_TEST_ROOT")
    if not dsn or not root:
        raise unittest.SkipTest(
            "Use scripts/verify.py --postgres for isolated real-service tests"
        )
    config = parse_local_dsn(dsn)
    owned = Path(root).resolve()
    host = Path(config["host"]).resolve()
    owned_socket = host.is_relative_to(owned)
    owned_tcp = False
    marker_file = owned / ".voicecart-test-service.json"
    if config["host"] == "127.0.0.1" and marker_file.is_file():
        marker = json.loads(marker_file.read_text())
        if re.fullmatch(
            r"vc-test-[a-f0-9]{32}", marker.get("cluster", "")
        ) and config.get("port") == marker.get("port"):
            with Database(dsn).connect() as connection:
                owned_tcp = (
                    connection.execute(
                        "SELECT current_setting('cluster_name') AS name"
                    ).fetchone()["name"]
                    == marker["cluster"]
                )
    if (
        not owned.name.startswith("vcpg-")
        or not (owned_socket or owned_tcp)
        or not re.fullmatch(r"vc_test_[a-f0-9]{16}", config["dbname"])
        or (owned / ".voicecart-test-owner").read_text() != config["dbname"]
    ):
        raise RuntimeError(
            "Refusing fixtures outside the runner-owned temporary database"
        )
    return Database(dsn)


def fabricated_document(revision="fixture-1", previous="unpopulated"):
    return {
        "schema_version": 1,
        "revision": revision,
        "previous_revision": previous,
        "coverage": "complete",
        "source": "FABRICATED AUTOMATED TEST DATA ONLY",
        "valid_until": "2099-01-01T00:00:00+00:00",
        "products": [
            {
                "product_id": "p-best",
                "name": "College backpack",
                "category": "backpack",
                "description": "Laptop space",
            },
            {
                "product_id": "p-cheap",
                "name": "Backpack",
                "category": "backpack",
                "description": "College backpack",
            },
            {
                "product_id": "p-accessory",
                "name": "Backpack charm",
                "category": "accessory",
            },
        ],
        "variants": [
            {
                "variant_id": "v-best",
                "product_id": "p-best",
                "sku": "SKU-BEST",
                "colour": "black",
                "size": "medium",
                "price": {"minor_units": 150000, "currency": "INR"},
                "available": True,
                "stock_quantity": 8,
                "price_freshness": "current",
            },
            {
                "variant_id": "v-cheap",
                "product_id": "p-cheap",
                "sku": "SKU-CHEAP",
                "colour": "black",
                "size": "medium",
                "price": {"minor_units": 50000, "currency": "INR"},
                "available": True,
                "stock_quantity": 3,
                "price_freshness": "current",
            },
            {
                "variant_id": "v-accessory",
                "product_id": "p-accessory",
                "price": {"minor_units": 100, "currency": "INR"},
                "available": True,
                "stock_quantity": 50,
                "price_freshness": "current",
            },
        ],
        "aliases": {"category": {"backpacks": "backpack"}},
    }


def add_eyewear_fixture(document):
    """Opt in to labelled synthetic offers for clarification and boundary tests."""
    for label, category, price in (
        ("Summer sunglasses", "sunglasses", 199900),
        ("Deluxe summer sunglasses", "sunglasses", 250000),
        ("Summer swim goggles", "swimming goggles", 80000),
    ):
        identifier = label.lower().replace(" ", "-")
        document["products"].append(
            {"product_id": identifier, "name": label, "category": category}
        )
        document["variants"].append(
            {
                "variant_id": identifier,
                "product_id": identifier,
                "price": {"minor_units": price, "currency": "INR"},
                "available": True,
                "stock_quantity": 5,
                "price_freshness": "current",
            }
        )


@contextmanager
def isolated_peer_database():
    """Only create a peer on the already validated runner-owned test server."""
    import uuid

    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    base = isolated_database()
    name = "vc_peer_" + uuid.uuid4().hex[:16]
    with base.connect() as connection:
        connection.autocommit = True
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    peer = Database(make_conninfo(os.environ["VOICECART_TEST_DSN"], dbname=name))
    try:
        peer.migrate()
        yield peer
    finally:
        with base.connect() as connection:
            connection.autocommit = True
            connection.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name))
            )
