"""Read-only metadata discovery; unknown historical offers never become cart facts."""

from __future__ import annotations

from datetime import UTC, datetime

from psycopg import sql

from voicecart.catalogue import qualify
from voicecart.domain import Eligibility, HardConstraints, require_currency
from voicecart.embeddings import vector_literal
from voicecart.local_http import LocalServiceError
from voicecart.search import query_terms


class BrowseChanged(ValueError):
    """A later page cannot be read in the previous ordering."""


class CatalogueBrowser:
    def __init__(self, database, encoder=None):
        self.database = database
        self.encoder = encoder

    def search(
        self,
        query="",
        *,
        brand="",
        category="",
        department="",
        currency=None,
        under=None,
        inclusive=False,
        minimum=None,
        colour="",
        size="",
        in_stock=False,
        sort="relevance",
        offset=0,
        limit=24,
        page_revision=None,
        page_ranking=None,
    ):
        if (
            not isinstance(query, str)
            or len(query) > 1000
            or type(offset) is not int
            or not 0 <= offset <= 2**63 - 1
            or type(limit) is not int
            or not 1 <= limit <= 100
        ):
            raise ValueError("Invalid query/pagination")
        if any(
            bound is not None
            and (type(bound) is not int or not 0 <= bound <= 2**63 - 1 or not currency)
            for bound in (minimum, under)
        ):
            raise ValueError("Explicit currency and integer minor-unit bound required")
        if (
            type(inclusive) is not bool
            or type(in_stock) is not bool
            or sort not in ("relevance", "price-asc", "price-desc", "name", "featured")
            or any(
                not isinstance(value, str) or len(value) > 100
                for value in (brand, category, department, colour, size)
            )
        ):
            raise ValueError("Invalid filter")
        if (
            minimum is not None
            and under is not None
            and (minimum > under or (minimum == under and not inclusive))
        ):
            raise ValueError("The minimum price must fit within the maximum price")
        if currency is not None:
            require_currency(currency)
        elif sort in ("price-asc", "price-desc"):
            raise ValueError("Select one currency before sorting by price")
        if (page_revision is None) != (page_ranking is None) or any(
            not isinstance(value, str) or not 0 < len(value) <= 256
            for value in (page_revision, page_ranking)
            if value is not None
        ):
            raise ValueError("Invalid page identity")
        terms = " ".join(sorted(query_terms(query)))
        vector = None
        semantic_status = "lexical only"
        if terms and self.encoder is not None:
            try:
                vector = self.encoder.encode([query], query=True)[0]
            except (LocalServiceError, ValueError, TimeoutError):
                semantic_status = "semantic unavailable; lexical fallback"
        with self.database.connect() as connection:
            connection.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
            )
            state = connection.execute(
                "SELECT revision,coverage,generation,valid_until FROM catalogue_state WHERE singleton=true"
            ).fetchone()
            semantic_active = (
                vector is not None
                and self.encoder is not None
                and state["generation"] == self.encoder.spec.generation
            )
            if semantic_active:
                semantic_status = "exact semantic plus lexical; experimental ordering"
            elif vector is not None:
                semantic_status = "encoder generation mismatch; lexical fallback"
            ranking = "dense:" + state["generation"] if semantic_active else "lexical"
            if page_revision is not None and (
                page_revision != state["revision"] or page_ranking != ranking
            ):
                raise BrowseChanged(
                    "The catalogue or ranking changed. Restart at the first page."
                )
            expired = state["valid_until"] is None or state[
                "valid_until"
            ] <= datetime.now(UTC)
            # Limit materialization in Python to the selected page and minimum.
            # SQL still needs an exact count and a full dense comparison when enabled.
            order = {
                "price-asc": "price_minor ASC NULLS LAST, ",
                "price-desc": "price_minor DESC NULLS LAST, ",
                "name": 'lower(name) COLLATE "C", ',
                "featured": "display_order NULLS LAST, " if not terms else "",
            }.get(sort, "")
            order += 'score DESC,dense DESC,price_minor ASC NULLS LAST,lower(name) COLLATE "C",variant_id COLLATE "C"'
            page = connection.execute(
                sql.SQL("""WITH input AS (SELECT plainto_tsquery('simple',%(terms)s) AS q,
                         %(vector)s::vector AS embedding), scored AS (
                    SELECT p.product_id,p.name,p.category,v.variant_id,v.price_minor,v.currency,
                           v.price_freshness,v.available,v.stock_quantity,v.colour,v.size,
                           COALESCE(m.payload,'{{}}'::jsonb) AS metadata,
                           CASE WHEN jsonb_typeof(m.payload->'display_order')='number'
                                THEN (m.payload->>'display_order')::numeric END AS display_order,
                           ts_rank_cd(s.lexical_document,i.q) AS score,
                           CASE WHEN s.generation=%(generation)s AND i.embedding IS NOT NULL
                                THEN COALESCE(1-(s.embedding <=> i.embedding),0) ELSE 0 END AS dense
                    FROM products p JOIN variants v USING(product_id)
                    JOIN variant_search s USING(variant_id) LEFT JOIN product_metadata m USING(product_id)
                    CROSS JOIN input i
                    WHERE p.active AND v.active
                      AND (%(terms)s='' OR i.embedding IS NOT NULL OR s.lexical_document @@ i.q)
                      AND (%(brand)s='' OR lower(m.payload->>'brand')=lower(%(brand)s))
                      AND (%(category)s='' OR p.category=%(category)s)
                      AND (%(department)s='' OR m.payload->>'department'=%(department)s)
                      AND (%(currency)s::text IS NULL OR COALESCE(v.currency,m.payload->>'price_currency')=%(currency)s)
                      AND (%(colour)s='' OR lower(v.colour)=lower(%(colour)s))
                      AND (%(size)s='' OR lower(v.size)=lower(%(size)s))
                      AND (NOT %(in_stock)s OR (NOT %(expired)s AND v.available IS TRUE AND v.stock_quantity>0))
                      AND (%(minimum)s::bigint IS NULL OR v.price_minor >= %(minimum)s)
                      AND (%(under)s::bigint IS NULL OR v.price_minor < %(under)s
                           OR (%(inclusive)s AND v.price_minor = %(under)s))
                ), matched AS MATERIALIZED (
                    SELECT * FROM scored WHERE %(terms)s='' OR score>0 OR dense>0
                ) SELECT (SELECT count(*) FROM matched) AS total,
                    ARRAY(SELECT to_jsonb(p) FROM (SELECT * FROM matched ORDER BY {}
                        LIMIT %(limit)s OFFSET %(offset)s) AS p) AS items,
                    (SELECT to_jsonb(c) FROM (SELECT * FROM matched WHERE %(currency)s::text IS NOT NULL
                        AND price_minor IS NOT NULL AND (%(terms)s='' OR score>0)
                        ORDER BY price_minor,variant_id COLLATE "C" LIMIT 1) AS c) AS cheapest""").format(
                    sql.SQL(order)
                ),
                {
                    "terms": terms,
                    "vector": vector_literal(vector)
                    if semantic_active and vector
                    else None,
                    "generation": state["generation"],
                    "brand": brand,
                    "category": category,
                    "department": department,
                    "currency": currency,
                    "colour": colour,
                    "size": size,
                    "in_stock": in_stock,
                    "expired": expired,
                    "minimum": minimum,
                    "under": under,
                    "inclusive": inclusive,
                    "limit": limit,
                    "offset": offset,
                },
            ).fetchone()
            cheapest = page["cheapest"]
            identifiers = [row["variant_id"] for row in page["items"]]
            if cheapest is not None:
                identifiers.append(cheapest["variant_id"])
            snapshot = self.database.snapshot_in(connection, variant_ids=identifiers)
        items_by_id = {item.variant.variant_id: item for item in snapshot.items}

        def present(row):
            item = items_by_id[row["variant_id"]]
            qualification = qualify(
                item, HardConstraints(row["currency"] or currency or "INR")
            )
            return {
                **dict(row),
                "score": float(row["score"]),
                "available": item.variant.available,
                "price_freshness": item.variant.price_freshness.value,
                "can_add": qualification.state is Eligibility.QUALIFIED
                and item.variant.stock_quantity is not None,
                "historical": bool(row["metadata"].get("historical")),
                "revision": snapshot.state["revision"],
            }

        return {
            "items": [present(row) for row in page["items"]],
            "total": page["total"],
            "offset": offset,
            "limit": limit,
            "revision": snapshot.state["revision"],
            "coverage": snapshot.state["coverage"],
            "cheapest": present(cheapest) if cheapest else None,
            "cheapest_scope": "Historical/verified metadata prices among all matching imported records; never a live global minimum",
            "can_claim_global_minimum": False,
            "semantic_status": semantic_status,
            "page_ranking": ranking,
            "ranking_policy": "lexical rank, exact semantic score, historical price tie; uncalibrated",
        }
