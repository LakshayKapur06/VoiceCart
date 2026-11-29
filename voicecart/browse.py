"""Read-only metadata discovery; unknown historical offers never become cart facts."""

from __future__ import annotations

from voicecart.catalogue import qualify
from voicecart.domain import Eligibility, HardConstraints, require_currency
from voicecart.embeddings import vector_literal
from voicecart.local_http import LocalServiceError
from voicecart.search import query_terms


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
    ):
        if (
            not isinstance(query, str)
            or len(query) > 1000
            or type(offset) is not int
            or offset < 0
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
            snapshot = self.database.snapshot_in(connection)
            dense = {}
            semantic_active = (
                vector is not None
                and self.encoder is not None
                and snapshot.state["generation"] == self.encoder.spec.generation
            )
            if semantic_active and vector is not None and self.encoder is not None:
                dense = {
                    row["variant_id"]: float(row["similarity"])
                    for row in connection.execute(
                        "SELECT variant_id,1-(embedding <=> %s::vector) AS similarity FROM variant_search WHERE generation=%s",
                        (vector_literal(vector), self.encoder.spec.generation),
                    )
                }
                semantic_status = "exact semantic plus lexical; experimental ordering"
            elif vector is not None:
                semantic_status = "encoder generation mismatch; lexical fallback"
            rows = list(
                connection.execute(
                    """SELECT p.product_id,p.name,p.category,v.variant_id,v.price_minor,v.currency,
                       v.price_freshness,v.available,v.stock_quantity,v.colour,v.size,
                       COALESCE(m.payload,'{}'::jsonb) AS metadata,
                       ts_rank_cd(s.lexical_document,plainto_tsquery('simple',%s)) AS score
                       FROM products p JOIN variants v USING(product_id)
                       JOIN variant_search s USING(variant_id) LEFT JOIN product_metadata m USING(product_id)
                       WHERE p.active AND v.active
                         AND (%s='' OR s.lexical_document @@ plainto_tsquery('simple',%s) OR %s)
                         AND (%s='' OR lower(m.payload->>'brand')=lower(%s))
                         AND (%s='' OR p.category=%s)
                         AND (%s='' OR m.payload->>'department'=%s)
                         AND (%s::text IS NULL OR COALESCE(v.currency,m.payload->>'price_currency')=%s)
                         AND (%s='' OR lower(v.colour)=lower(%s))
                         AND (%s='' OR lower(v.size)=lower(%s))
                         AND (NOT %s OR (v.available IS TRUE AND v.stock_quantity>0))
                         AND (%s::bigint IS NULL OR v.price_minor >= %s)""",
                    (
                        terms,
                        terms,
                        terms,
                        semantic_active,
                        brand,
                        brand,
                        category,
                        category,
                        department,
                        department,
                        currency,
                        currency,
                        colour,
                        colour,
                        size,
                        size,
                        in_stock,
                        minimum,
                        minimum,
                    ),
                )
            )
        if terms and semantic_active:
            rows = [
                row
                for row in rows
                if float(row["score"]) > 0 or dense.get(row["variant_id"], 0) > 0
            ]
        if under is not None:
            rows = [
                row
                for row in rows
                if row["price_minor"] is not None
                and (
                    row["price_minor"] <= under
                    if inclusive
                    else row["price_minor"] < under
                )
            ]
        # Use the same tie-breakers for every page. Keep unknown prices last in both directions.
        rows.sort(
            key=lambda row: (
                -float(row["score"]),
                -dense.get(row["variant_id"], 0.0),
                row["price_minor"] if row["price_minor"] is not None else 2**63,
                row["name"].casefold(),
                row["variant_id"],
            )
        )
        if sort in ("price-asc", "price-desc"):
            direction = 1 if sort == "price-asc" else -1
            rows.sort(
                key=lambda row: (
                    row["price_minor"] is None,
                    (row["price_minor"] or 0) * direction,
                )
            )
        elif sort == "name":
            rows.sort(key=lambda row: row["name"].casefold())
        elif sort == "featured" and not terms:
            rows.sort(
                key=lambda row: row["metadata"]["display_order"]
                if type(row["metadata"].get("display_order")) is int
                else 2**63
            )
        cheapest = (
            min(
                (
                    row
                    for row in rows
                    if row["price_minor"] is not None
                    and (not terms or float(row["score"]) > 0)
                ),
                key=lambda row: (row["price_minor"], row["variant_id"]),
                default=None,
            )
            if currency
            else None
        )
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
            "items": [present(row) for row in rows[offset : offset + limit]],
            "total": len(rows),
            "offset": offset,
            "limit": limit,
            "revision": snapshot.state["revision"],
            "coverage": snapshot.state["coverage"],
            "cheapest": present(cheapest) if cheapest else None,
            "cheapest_scope": "Historical/verified metadata prices among all matching imported records; never a live global minimum",
            "can_claim_global_minimum": False,
            "semantic_status": semantic_status,
            "ranking_policy": "lexical rank, exact semantic score, historical price tie; uncalibrated",
        }
