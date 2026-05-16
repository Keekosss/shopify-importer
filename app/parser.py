import csv
import io
import re
from dataclasses import dataclass, field


@dataclass
class VariantRow:
    option1: str = ""
    option2: str = ""
    option3: str = ""
    sku: str = ""
    barcode: str = ""
    price: str = ""
    compare_at_price: str = ""
    requires_shipping: str = "true"
    taxable: str = "true"
    inventory_qty: str = ""
    inventory_policy: str = "deny"
    fulfillment_service: str = "manual"
    weight: str = ""
    weight_unit: str = "kg"
    variant_image: str = ""
    variant_id: str = ""
    command: str = ""


@dataclass
class ImageRow:
    src: str = ""
    position: str = ""
    alt: str = ""


@dataclass
class ProductGroup:
    handle: str = ""
    product_id: str = ""
    command: str = "MERGE"
    title: str = ""
    body_html: str = ""
    vendor: str = ""
    product_type: str = ""
    tags: str = ""
    status: str = ""
    published: str = ""
    option1_name: str = ""
    option2_name: str = ""
    option3_name: str = ""
    seo_title: str = ""
    seo_description: str = ""
    variants: list[VariantRow] = field(default_factory=list)
    images: list[ImageRow] = field(default_factory=list)


def _v(row: dict, *keys: str) -> str:
    """Return first non-empty value from row for given keys."""
    for k in keys:
        v = row.get(k, "").strip()
        if v:
            return v
    return ""


def _slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return re.sub(r"^-+|-+$", "", text)[:255]


def parse_csv(content: bytes) -> list[ProductGroup]:
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)

    groups: dict[str, ProductGroup] = {}
    order: list[str] = []

    for row in rows:
        command = _v(row, "Command").upper() or "MERGE"
        if command == "IGNORE":
            continue

        handle = _v(row, "Handle")
        product_id = _v(row, "ID")
        title = _v(row, "Title")

        # Determine group key
        key = handle or product_id or title
        if not key:
            continue

        if key not in groups:
            # Auto-generate handle from title if missing
            if not handle and title:
                handle = _slugify(title)
            pg = ProductGroup(
                handle=handle,
                product_id=product_id,
                command=command,
                title=title,
                body_html=_v(row, "Body HTML"),
                vendor=_v(row, "Vendor"),
                product_type=_v(row, "Type"),
                tags=_v(row, "Tags"),
                status=_v(row, "Status"),
                published=_v(row, "Published"),
                option1_name=_v(row, "Option1 Name"),
                option2_name=_v(row, "Option2 Name"),
                option3_name=_v(row, "Option3 Name"),
                seo_title=_v(row, "SEO Title"),
                seo_description=_v(row, "SEO Description"),
            )
            groups[key] = pg
            order.append(key)
        else:
            pg = groups[key]
            # Fill in missing product-level fields from subsequent rows
            if not pg.title and title:
                pg.title = title
            if not pg.option1_name:
                pg.option1_name = _v(row, "Option1 Name")
            if not pg.option2_name:
                pg.option2_name = _v(row, "Option2 Name")
            if not pg.option3_name:
                pg.option3_name = _v(row, "Option3 Name")

        # Variant data (if any price or option value present)
        opt1 = _v(row, "Option1 Value")
        opt2 = _v(row, "Option2 Value")
        opt3 = _v(row, "Option3 Value")
        price = _v(row, "Variant Price")
        sku = _v(row, "Variant SKU")
        variant_id = _v(row, "Variant ID")

        if opt1 or opt2 or opt3 or price or sku or variant_id:
            pg.variants.append(VariantRow(
                option1=opt1,
                option2=opt2,
                option3=opt3,
                sku=sku,
                barcode=_v(row, "Variant Barcode"),
                price=price,
                compare_at_price=_v(row, "Variant Compare At Price"),
                requires_shipping=_v(row, "Variant Requires Shipping") or "true",
                taxable=_v(row, "Variant Taxable") or "true",
                inventory_qty=_v(row, "Variant Inventory Qty"),
                inventory_policy=_v(row, "Variant Inventory Policy") or "deny",
                fulfillment_service=_v(row, "Variant Fulfillment Service") or "manual",
                weight=_v(row, "Variant Weight"),
                weight_unit=_v(row, "Variant Weight Unit") or "kg",
                variant_image=_v(row, "Variant Image"),
                variant_id=variant_id,
                command=_v(row, "Variant Command").upper(),
            ))

        # Image data
        img_src = _v(row, "Image Src")
        if img_src:
            pg.images.append(ImageRow(
                src=img_src,
                position=_v(row, "Image Position"),
                alt=_v(row, "Image Alt Text"),
            ))

    return [groups[k] for k in order]
