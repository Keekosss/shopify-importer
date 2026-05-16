import csv
import io
from .shopify_client import ShopifyClient

COLUMNS = [
    "ID", "Handle", "Command", "Title", "Body HTML", "Vendor", "Type", "Tags",
    "Status", "Published",
    "Option1 Name", "Option1 Value",
    "Option2 Name", "Option2 Value",
    "Option3 Name", "Option3 Value",
    "Variant ID", "Variant SKU", "Variant Barcode",
    "Variant Price", "Variant Compare At Price",
    "Variant Requires Shipping", "Variant Taxable",
    "Variant Inventory Qty", "Variant Inventory Policy",
    "Variant Fulfillment Service",
    "Variant Weight", "Variant Weight Unit",
    "Variant Image",
    "Image Src", "Image Position", "Image Alt Text",
    "SEO Title", "SEO Description",
]


def _empty() -> dict:
    return {c: "" for c in COLUMNS}


def _bool_str(val) -> str:
    if val is True or val == "true":
        return "true"
    if val is False or val == "false":
        return "false"
    return str(val) if val is not None else ""


def export_csv(client: ShopifyClient) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()

    for product in client.all_products():
        handle = product.get("handle", "")
        product_id = str(product.get("id", ""))
        title = product.get("title", "")
        body_html = product.get("body_html", "") or ""
        vendor = product.get("vendor", "")
        product_type = product.get("product_type", "")
        tags = product.get("tags", "")
        status = product.get("status", "")
        published = _bool_str(product.get("published_at") is not None)

        options = product.get("options", [])
        opt_names = {i + 1: o.get("name", "") for i, o in enumerate(options)}

        variants = product.get("variants", [])
        images = product.get("images", [])

        first = True
        for i, v in enumerate(variants):
            row = _empty()
            if first:
                row["ID"] = product_id
                row["Handle"] = handle
                row["Title"] = title
                row["Body HTML"] = body_html
                row["Vendor"] = vendor
                row["Type"] = product_type
                row["Tags"] = tags
                row["Status"] = status
                row["Published"] = published
                row["Option1 Name"] = opt_names.get(1, "")
                row["Option2 Name"] = opt_names.get(2, "")
                row["Option3 Name"] = opt_names.get(3, "")
                if images:
                    img = images[0]
                    row["Image Src"] = img.get("src", "")
                    row["Image Position"] = str(img.get("position", 1))
                    row["Image Alt Text"] = img.get("alt", "") or ""
            else:
                row["Handle"] = handle

            row["Variant ID"] = str(v.get("id", ""))
            row["Variant SKU"] = v.get("sku", "") or ""
            row["Variant Barcode"] = v.get("barcode", "") or ""
            row["Variant Price"] = v.get("price", "") or ""
            row["Variant Compare At Price"] = v.get("compare_at_price", "") or ""
            row["Variant Requires Shipping"] = _bool_str(v.get("requires_shipping"))
            row["Variant Taxable"] = _bool_str(v.get("taxable"))
            row["Variant Inventory Qty"] = str(v.get("inventory_quantity", ""))
            row["Variant Inventory Policy"] = v.get("inventory_policy", "") or ""
            row["Variant Fulfillment Service"] = v.get("fulfillment_service", "") or ""
            row["Variant Weight"] = str(v.get("weight", "")) if v.get("weight") else ""
            row["Variant Weight Unit"] = v.get("weight_unit", "") or ""
            row["Option1 Value"] = v.get("option1", "") or ""
            row["Option2 Value"] = v.get("option2", "") or ""
            row["Option3 Value"] = v.get("option3", "") or ""
            if v.get("image_id"):
                for img in images:
                    if img.get("id") == v["image_id"]:
                        row["Variant Image"] = img.get("src", "")
                        break
            writer.writerow(row)
            first = False

        # Additional image rows
        for img in images[1:]:
            row = _empty()
            row["Handle"] = handle
            row["Image Src"] = img.get("src", "")
            row["Image Position"] = str(img.get("position", ""))
            row["Image Alt Text"] = img.get("alt", "") or ""
            writer.writerow(row)

    return buf.getvalue()
