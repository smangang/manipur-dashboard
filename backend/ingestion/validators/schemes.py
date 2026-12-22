import pandera.pandas as pa

HTTPS = r"^https://\S+$"


def scheme_seed_schema(category_slugs: set[str], source_ids: set[str]) -> pa.DataFrameSchema:
    optional_text = pa.Column(str, nullable=True)
    return pa.DataFrameSchema(
        {
            "scheme_name": pa.Column(str, unique=True),
            "slug": pa.Column(str, pa.Check.str_matches(r"^[a-z0-9]+(-[a-z0-9]+)*$"), unique=True),
            "category_slug": pa.Column(str, pa.Check.isin(category_slugs)),
            "department": optional_text,
            "level": pa.Column(str, pa.Check.isin(["state", "central", "both"]), nullable=True),
            "eligibility": optional_text,
            "benefits": optional_text,
            "documents_required": optional_text,
            "apply_url": pa.Column(str, pa.Check.str_matches(HTTPS), nullable=True),
            "official_page_url": pa.Column(str, pa.Check.str_matches(HTTPS), nullable=True),
            "status": pa.Column(str, pa.Check.isin(["active", "closed", "unknown"])),
            "source_id": pa.Column(str, pa.Check.isin(source_ids)),
            "source_url": pa.Column(str, pa.Check.str_matches(HTTPS)),
            "retrieved_on": pa.Column("datetime64[ns, UTC]", coerce=True),
            "review_note": optional_text,
            # The date a person compared the row with its source.
            "verified_on": pa.Column("datetime64[ns]", nullable=True, coerce=True),
        },
        strict=True,
    )
