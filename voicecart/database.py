"""One PostgreSQL authority: versioned migrations and atomic full publications."""

from __future__ import annotations

import hashlib
import ipaddress
import os
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib import resources
from typing import Any

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from voicecart.catalogue import InMemoryCatalogue
from voicecart.domain import (
    CatalogueItem,
    Coverage,
    Freshness,
    Money,
    Product,
    ProductId,
    Variant,
    VariantId,
)
from voicecart.embeddings import OllamaEncoder, vector_literal
from voicecart.ingestion import CatalogueImport, content_hash, search_document
from voicecart.network import trusted_hosts
from voicecart.telemetry import span, timed


class DatabaseUnavailable(RuntimeError):
    pass


class PublicationConflict(ValueError):
    pass


@dataclass(frozen=True)
class Snapshot:
    state: dict[str, Any]
    catalogue: InMemoryCatalogue
    items: tuple[CatalogueItem, ...]


def parse_local_dsn(dsn: str) -> dict[str, str]:
    try:
        config = {
            key: str(value)
            for key, value in conninfo_to_dict(dsn).items()
            if value is not None
        }
        host = config.get("host", "")
        if "," in host or os.environ.get("PGHOSTADDR") or os.environ.get("PGSERVICE"):
            raise ValueError("Ambiguous PostgreSQL host or service configuration")
        config["host"] = host or "127.0.0.1"
        local = (
            not host
            or host.startswith("/")
            or host == "localhost"
            or host in trusted_hosts("DATABASE")
        )
        if not local:
            local = ipaddress.ip_address(host).is_loopback
        if not local or "hostaddr" in config or config.get("service"):
            raise ValueError("Only a local PostgreSQL database is supported")
        if not config.get("dbname"):
            raise ValueError("An explicit database name is required")
        return config
    except (psycopg.Error, ValueError) as exc:
        raise ValueError("Configure an explicit local PostgreSQL DSN") from exc


class Database:
    def __init__(self, dsn: str):
        self._config = parse_local_dsn(dsn)
        self._vocabulary_cache: (
            tuple[tuple[Any, Any], dict[str, dict[str, str]]] | None
        ) = None
        self._vocabulary_lock = threading.Lock()

    @contextmanager
    def connect(self):
        try:
            parameters: dict[str, Any] = dict(self._config)
            parameters.update(
                connect_timeout=5,
                options="-c search_path=public -c statement_timeout=10000 -c lock_timeout=3000",
            )
            with (
                span("database.transaction"),
                psycopg.connect(**parameters, row_factory=dict_row) as connection,
            ):
                yield connection
        except (
            psycopg.errors.SerializationFailure,
            psycopg.errors.DeadlockDetected,
            psycopg.errors.LockNotAvailable,
        ):
            raise
        except psycopg.OperationalError as exc:
            raise DatabaseUnavailable(
                "Local database unavailable; operation outcome may require reconciliation"
            ) from exc

    def migrate(self) -> list[str]:
        applied = []
        with self.connect() as connection:
            connection.execute("SELECT pg_advisory_xact_lock(1448231761)")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations (version text PRIMARY KEY, sha256 text NOT NULL)"
            )
            migrations = resources.files("voicecart").joinpath("migrations")
            for path in sorted(migrations.iterdir(), key=lambda value: value.name):
                if not path.name.endswith(".sql"):
                    continue
                source = path.read_text(encoding="utf-8")
                digest = hashlib.sha256(source.encode()).hexdigest()
                existing = connection.execute(
                    "SELECT sha256 FROM schema_migrations WHERE version=%s",
                    (path.name,),
                ).fetchone()
                if existing:
                    if existing["sha256"] != digest:
                        raise PublicationConflict("Applied migration checksum differs")
                    continue
                connection.execute(source)
                connection.execute(
                    "INSERT INTO schema_migrations VALUES (%s,%s)", (path.name, digest)
                )
                applied.append(path.name)
        return applied

    def check_ready(self) -> None:
        with self.connect() as connection:
            applied = {
                row["version"]: row["sha256"]
                for row in connection.execute(
                    "SELECT version,sha256 FROM schema_migrations"
                )
            }
            for migration in (
                resources.files("voicecart").joinpath("migrations").iterdir()
            ):
                if (
                    migration.name.endswith(".sql")
                    and applied.get(migration.name)
                    != hashlib.sha256(
                        migration.read_text(encoding="utf-8").encode()
                    ).hexdigest()
                ):
                    raise DatabaseUnavailable(
                        "Schema requires explicit checksummed migrations; run init-db"
                    )
            connection.execute(
                "SELECT revision FROM catalogue_state WHERE singleton=true"
            ).fetchone()
            extension = connection.execute(
                "SELECT extversion FROM pg_extension WHERE extname='vector'"
            ).fetchone()
            if not extension:
                raise DatabaseUnavailable(
                    "pgvector extension is unavailable; run explicit migrations"
                )

    def check_merchant_runtime(self) -> None:
        host = self._config["host"]
        try:
            local = ipaddress.ip_address(host).is_loopback
        except ValueError:
            local = host == "localhost" or host.startswith("/")
        if not local and self._config.get("sslmode") != "verify-full":
            raise DatabaseUnavailable("Remote merchant PostgreSQL needs verified TLS")
        with self.connect() as connection:
            eligible = connection.execute(
                """SELECT NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls OR rolreplication)
                       AND NOT has_schema_privilege(current_user,'public','CREATE')
                       AND NOT EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                                       WHERE n.nspname='public' AND c.relname='catalogue_state'
                                       AND pg_has_role(current_user,c.relowner,'MEMBER')) AS allowed
                   FROM pg_roles WHERE rolname=current_user"""
            ).fetchone()
            if not eligible or not eligible["allowed"]:
                raise DatabaseUnavailable(
                    "Merchant runtime needs a dedicated non-owner database role"
                )

    @timed("database.inspect")
    def inspect(self) -> dict:
        with self.connect() as connection:
            connection.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
            )
            state = dict(
                connection.execute(
                    "SELECT * FROM catalogue_state WHERE singleton=true"
                ).fetchone()
            )
            state["product_count"] = connection.execute(
                "SELECT count(*) AS n FROM products"
            ).fetchone()["n"]
            state["variant_count"] = connection.execute(
                "SELECT count(*) AS n FROM variants"
            ).fetchone()["n"]
            state["search_count"] = connection.execute(
                "SELECT count(*) AS n FROM variant_search"
            ).fetchone()["n"]
            return state

    def snapshot_in(
        self, connection, *, variant_ids=None, product_id=None, category=None
    ) -> Snapshot:
        """Read one consistent catalogue view, optionally limited to exact IDs.

        Full search/minimum proofs use the complete view. Cart lines and direct
        product lookups need only their own rows, so they avoid loading N items.
        """
        state = dict(
            connection.execute(
                "SELECT * FROM catalogue_state WHERE singleton=true"
            ).fetchone()
        )
        expired = state["valid_until"] is None or state["valid_until"] <= datetime.now(
            UTC
        )
        products = {
            product.product_id: product
            for product in (
                Product(**row)
                for row in connection.execute(
                    "SELECT * FROM products WHERE (%s::text IS NULL OR product_id=%s) AND (%s::text IS NULL OR category IS NULL OR category=%s) AND (%s::text[] IS NULL OR product_id IN (SELECT product_id FROM variants WHERE variant_id=ANY(%s::text[])))",
                    (
                        product_id,
                        product_id,
                        category,
                        category,
                        variant_ids,
                        variant_ids,
                    ),
                )
            )
        }
        variants = []
        for row in connection.execute(
            "SELECT to_jsonb(p) AS product,to_jsonb(v) AS variant FROM variants v JOIN products p USING(product_id) WHERE (%s::text IS NULL OR p.product_id=%s) AND (%s::text IS NULL OR p.category IS NULL OR p.category=%s) AND (%s::text[] IS NULL OR v.variant_id=ANY(%s::text[])) ORDER BY v.variant_id",
            (product_id, product_id, category, category, variant_ids, variant_ids),
        ):
            product = Product(**row["product"])
            products[product.product_id] = product
            fields = row["variant"]
            price = (
                Money(fields.pop("price_minor"), fields.pop("currency"))
                if fields["price_minor"] is not None
                else None
            )
            fields.pop("price_minor", None)
            fields.pop("currency", None)
            fields["variant_id"] = VariantId(fields["variant_id"])
            fields["product_id"] = ProductId(fields["product_id"])
            fields["price_freshness"] = (
                Freshness.STALE if expired else Freshness(fields["price_freshness"])
            )
            if expired:
                fields["available"] = None
            variants.append(Variant(price=price, **fields))
        catalogue = InMemoryCatalogue(
            products.values(),
            variants,
            revision=state["revision"],
            coverage=Coverage(state["coverage"]),
        )
        items = tuple(CatalogueItem(products[v.product_id], v) for v in variants)
        return Snapshot(state, catalogue, items)

    @timed("database.snapshot")
    def snapshot(self, *, variant_ids=None, product_id=None, category=None) -> Snapshot:
        with self.connect() as connection:
            connection.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
            )
            return self.snapshot_in(
                connection,
                variant_ids=variant_ids,
                product_id=product_id,
                category=category,
            )

    @timed("database.vocabulary")
    def vocabulary(self) -> dict[str, dict[str, str]]:
        with self.connect() as connection:
            connection.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
            )
            state = connection.execute(
                "SELECT revision,published_at,aliases FROM catalogue_state WHERE singleton=true"
            ).fetchone()
            key = (state["revision"], state["published_at"])
            with self._vocabulary_lock:
                if self._vocabulary_cache and self._vocabulary_cache[0] == key:
                    return {
                        name: dict(values)
                        for name, values in self._vocabulary_cache[1].items()
                    }
            result: dict[str, dict[str, str]] = {
                "category": {},
                "colour": {},
                "size": {},
            }
            for row in connection.execute(
                "SELECT DISTINCT 'category' AS field,category AS value FROM products WHERE category IS NOT NULL UNION SELECT DISTINCT 'colour',colour FROM variants WHERE colour IS NOT NULL UNION SELECT DISTINCT 'size',size FROM variants WHERE size IS NOT NULL"
            ):
                result[row["field"]][row["value"].casefold()] = row["value"]
            for name, aliases in state["aliases"].items():
                result[name].update(aliases)
        with self._vocabulary_lock:
            self._vocabulary_cache = key, result
        return {name: dict(values) for name, values in result.items()}

    @timed("database.publish")
    def publish(
        self, bundle: CatalogueImport, *, encoder: OllamaEncoder | None = None
    ) -> str:
        if not isinstance(bundle, CatalogueImport):
            raise TypeError("A validated catalogue import is required")
        InMemoryCatalogue(
            bundle.products,
            bundle.variants,
            revision=bundle.revision,
            coverage=bundle.coverage,
        )
        parents = {product.product_id: product for product in bundle.products}
        documents = [
            search_document(parents[variant.product_id], variant)
            for variant in bundle.variants
        ]
        hashes = [content_hash(document) for document in documents]
        vectors: list[str | None] = [None] * len(documents)
        generation = encoder.spec.generation if encoder else None
        dimensions = encoder.spec.dimensions if encoder else None
        with self.connect() as connection:
            connection.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
            )
            revision = connection.execute(
                "SELECT revision FROM catalogue_state WHERE singleton=true"
            ).fetchone()["revision"]
            if revision != bundle.previous_revision:
                raise PublicationConflict(
                    "Publication revision changed; validate a new full snapshot"
                )
            # Reuse an unchanged variant's validated vector in the same encoder
            # generation. The final revision check still protects publication.
            reusable = (
                {
                    row["variant_id"]: (row["content_hash"], row["embedding"])
                    for row in connection.execute(
                        "SELECT variant_id,content_hash,embedding::text AS embedding FROM variant_search WHERE generation=%s AND embedding IS NOT NULL",
                        (generation,),
                    )
                }
                if encoder is not None
                else {}
            )
        if encoder is not None:
            missing = []
            for index, variant in enumerate(bundle.variants):
                existing = reusable.get(variant.variant_id)
                if existing is not None and existing[0] == hashes[index]:
                    vectors[index] = existing[1]
                else:
                    missing.append(index)
            for offset in range(0, len(missing), 32):
                batch = missing[offset : offset + 32]
                for index, vector in zip(
                    batch, encoder.encode([documents[i] for i in batch]), strict=True
                ):
                    vectors[index] = vector_literal(vector)
        # Model work is complete before any write locks or transaction starts.
        with self.connect() as connection:
            # The staging tables belong to this connection. Load them before
            # taking the publication lock so normal cart reads can continue.
            connection.execute(
                "CREATE TEMP TABLE staged_products (LIKE products) ON COMMIT DROP"
            )
            connection.execute(
                "CREATE TEMP TABLE staged_variants (LIKE variants) ON COMMIT DROP"
            )
            connection.execute(
                "CREATE TEMP TABLE staged_search (LIKE variant_search) ON COMMIT DROP"
            )
            connection.execute(
                "CREATE TEMP TABLE staged_metadata (LIKE product_metadata) ON COMMIT DROP"
            )
            with connection.cursor() as cursor:
                cursor.executemany(
                    "INSERT INTO staged_products(product_id,name,category,model_number,description,active) VALUES (%s,%s,%s,%s,%s,%s)",
                    [
                        (
                            p.product_id,
                            p.name,
                            p.category,
                            p.model_number,
                            p.description,
                            p.active,
                        )
                        for p in bundle.products
                    ],
                )
                cursor.executemany(
                    "INSERT INTO staged_variants(variant_id,product_id,sku,colour,size,price_minor,currency,available,stock_quantity,price_freshness,active) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    [
                        (
                            v.variant_id,
                            v.product_id,
                            v.sku,
                            v.colour,
                            v.size,
                            v.price.minor_units if v.price else None,
                            v.price.currency if v.price else None,
                            v.available,
                            v.stock_quantity,
                            v.price_freshness.value,
                            v.active,
                        )
                        for v in bundle.variants
                    ],
                )
                cursor.executemany(
                    "INSERT INTO staged_search(variant_id,generation,content_hash,document,embedding) VALUES (%s,%s,%s,%s,%s::vector)",
                    [
                        (
                            v.variant_id,
                            generation,
                            digest,
                            document,
                            vector,
                        )
                        for v, digest, document, vector in zip(
                            bundle.variants, hashes, documents, vectors, strict=True
                        )
                    ],
                )
                cursor.executemany(
                    "INSERT INTO staged_metadata(product_id,payload) VALUES (%s,%s)",
                    [(key, Jsonb(value)) for key, value in bundle.metadata.items()],
                )
            state = connection.execute(
                "SELECT revision FROM catalogue_state WHERE singleton=true FOR UPDATE"
            ).fetchone()
            if state["revision"] != bundle.previous_revision:
                raise PublicationConflict(
                    "Publication revision changed; validate a new full snapshot"
                )
            if bundle.valid_until <= datetime.now(UTC):
                raise PublicationConflict("Catalogue source expired during preparation")

            connection.execute("""INSERT INTO products SELECT * FROM staged_products
                ON CONFLICT(product_id) DO UPDATE SET (name,category,model_number,description,active)=
                    (excluded.name,excluded.category,excluded.model_number,excluded.description,excluded.active)
                WHERE products IS DISTINCT FROM excluded""")
            connection.execute(
                "DELETE FROM variants v WHERE NOT EXISTS (SELECT 1 FROM staged_variants s WHERE s.variant_id=v.variant_id)"
            )
            # Release changed unique SKUs before assigning new ones, including swaps.
            connection.execute(
                "UPDATE variants v SET sku=NULL FROM staged_variants s WHERE v.variant_id=s.variant_id AND v.sku IS NOT NULL AND v.sku IS DISTINCT FROM s.sku"
            )
            connection.execute("""INSERT INTO variants SELECT * FROM staged_variants
                ON CONFLICT(variant_id) DO UPDATE SET (product_id,sku,colour,size,price_minor,currency,available,stock_quantity,price_freshness,active)=
                    (excluded.product_id,excluded.sku,excluded.colour,excluded.size,excluded.price_minor,excluded.currency,excluded.available,excluded.stock_quantity,excluded.price_freshness,excluded.active)
                WHERE variants IS DISTINCT FROM excluded""")
            connection.execute(
                "DELETE FROM products p WHERE NOT EXISTS (SELECT 1 FROM staged_products s WHERE s.product_id=p.product_id)"
            )
            connection.execute("""INSERT INTO variant_search(variant_id,generation,content_hash,document,embedding)
                SELECT variant_id,generation,content_hash,document,embedding FROM staged_search
                ON CONFLICT(variant_id) DO UPDATE SET (generation,content_hash,document,embedding)=
                    (excluded.generation,excluded.content_hash,excluded.document,excluded.embedding)
                WHERE variant_search IS DISTINCT FROM excluded""")
            connection.execute(
                "DELETE FROM product_metadata m WHERE NOT EXISTS (SELECT 1 FROM staged_metadata s WHERE s.product_id=m.product_id)"
            )
            connection.execute("""INSERT INTO product_metadata SELECT * FROM staged_metadata
                ON CONFLICT(product_id) DO UPDATE SET payload=excluded.payload
                WHERE product_metadata.payload IS DISTINCT FROM excluded.payload""")
            connection.execute(
                "INSERT INTO import_history(revision,source,product_count,variant_count) VALUES (%s,%s,%s,%s)",
                (
                    bundle.revision,
                    bundle.source,
                    len(bundle.products),
                    len(bundle.variants),
                ),
            )
            connection.execute(
                "UPDATE catalogue_state SET revision=%s,coverage=%s,populated=true,source=%s,valid_until=%s,generation=%s,dimensions=%s,aliases=%s,published_at=now() WHERE singleton=true",
                (
                    bundle.revision,
                    bundle.coverage.value,
                    bundle.source,
                    bundle.valid_until,
                    generation,
                    dimensions,
                    Jsonb(bundle.aliases),
                ),
            )
        return bundle.revision
