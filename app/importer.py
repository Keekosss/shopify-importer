from typing import Generator
from .parser import ProductGroup, VariantRow
from .shopify_client import ShopifyClient


def _bool(val: str) -> bool:
    return val.strip().lower() in ("true", "1", "yes")


def _build_variant_payload(v: VariantRow, position: int) -> dict:
    payload: dict = {"position": position}
    if v.option1:
        payload["option1"] = v.option1
    if v.option2:
        payload["option2"] = v.option2
    if v.option3:
        payload["option3"] = v.option3
    if v.sku:
        payload["sku"] = v.sku
    if v.barcode:
        payload["barcode"] = v.barcode
    if v.price:
        payload["price"] = v.price
    if v.compare_at_price:
        payload["compare_at_price"] = v.compare_at_price
    payload["requires_shipping"] = _bool(v.requires_shipping)
    payload["taxable"] = _bool(v.taxable)
    payload["inventory_management"] = "shopify" if v.inventory_qty else None
    payload["inventory_policy"] = v.inventory_policy or "deny"
    payload["fulfillment_service"] = v.fulfillment_service or "manual"
    if v.weight:
        payload["weight"] = float(v.weight)
        payload["weight_unit"] = v.weight_unit or "kg"
    if v.variant_image:
        payload["image_id"] = None  # set after image upload
    if v.variant_id:
        payload["id"] = int(v.variant_id)
    return payload


def _build_options(pg: ProductGroup) -> list:
    options = []
    values_map: dict[int, set] = {1: set(), 2: set(), 3: set()}
    for v in pg.variants:
        if v.option1:
            values_map[1].add(v.option1)
        if v.option2:
            values_map[2].add(v.option2)
        if v.option3:
            values_map[3].add(v.option3)

    for i, name in enumerate([pg.option1_name, pg.option2_name, pg.option3_name], 1):
        if name and values_map[i]:
            # Preserve insertion order via seen set
            seen = []
            for v in pg.variants:
                val = [v.option1, v.option2, v.option3][i - 1]
                if val and val not in seen:
                    seen.append(val)
            options.append({"name": name, "position": i, "values": seen})
    return options


def _build_product_payload(pg: ProductGroup, existing: dict | None = None) -> dict:
    payload: dict = {}

    if pg.title:
        payload["title"] = pg.title
    if pg.body_html:
        payload["body_html"] = pg.body_html
    if pg.vendor:
        payload["vendor"] = pg.vendor
    if pg.product_type:
        payload["product_type"] = pg.product_type
    if pg.tags:
        payload["tags"] = pg.tags
    if pg.handle:
        payload["handle"] = pg.handle
    if pg.status:
        payload["status"] = pg.status.lower()
    if pg.published:
        payload["published"] = _bool(pg.published)

    options = _build_options(pg)
    if options:
        payload["options"] = options

    variants = []
    for i, v in enumerate(pg.variants, 1):
        vp = _build_variant_payload(v, i)
        # If updating, match existing variant by ID or position
        if existing and not v.variant_id:
            existing_variants = existing.get("variants", [])
            if i <= len(existing_variants):
                vp["id"] = existing_variants[i - 1]["id"]
        variants.append(vp)

    if variants:
        payload["variants"] = variants
    elif not existing:
        # New product with no variants — create a default one
        payload["variants"] = [{"price": "0.00"}]

    return payload


def import_products(
    client: ShopifyClient,
    groups: list[ProductGroup],
) -> Generator[dict, None, None]:
    """Yield progress dicts for each product processed."""
    for pg in groups:
        result = {"handle": pg.handle or pg.title, "action": "", "error": ""}
        try:
            command = pg.command.upper() if pg.command else "MERGE"

            # Find existing product
            existing = None
            if pg.product_id:
                existing = client.find_product_by_id(pg.product_id)
            elif pg.handle:
                existing = client.find_product_by_handle(pg.handle)

            if command == "DELETE":
                if existing:
                    client.delete_product(str(existing["id"]))
                    result["action"] = "deleted"
                else:
                    result["action"] = "skipped (not found)"
                yield result
                continue

            if command == "UPDATE" and not existing:
                result["action"] = "skipped (UPDATE but not found)"
                yield result
                continue

            if command == "NEW":
                existing = None  # Force create even if found

            payload = _build_product_payload(pg, existing)

            if existing:
                product = client.update_product(str(existing["id"]), payload)
                result["action"] = "updated"
            else:
                product = client.create_product(payload)
                result["action"] = "created"

            product_id = str(product["id"])

            # Upload images
            for img in pg.images:
                if not img.src:
                    continue
                try:
                    pos = int(img.position) if img.position else 1
                    client.add_image(product_id, img.src, pos, img.alt)
                except Exception as e:
                    result["error"] += f" img_err:{e}"

            # SEO metafields
            if pg.seo_title:
                try:
                    client.set_metafield(product_id, "global", "title_tag", pg.seo_title)
                except Exception:
                    pass
            if pg.seo_description:
                try:
                    client.set_metafield(product_id, "global", "description_tag", pg.seo_description)
                except Exception:
                    pass

            result["id"] = product_id

        except Exception as e:
            result["action"] = "error"
            result["error"] = str(e)

        yield result
