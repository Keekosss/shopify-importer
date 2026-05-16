import json
import os
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import StreamingResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .shopify_client import ShopifyClient
from .parser import parse_csv
from .importer import import_products
from .exporter import export_csv

app = FastAPI(title="Shopify Importer/Exporter")

app.mount("/static", StaticFiles(directory="/app/app/static"), name="static")


def get_client() -> ShopifyClient:
    store = os.environ.get("SHOPIFY_STORE", "")
    token = os.environ.get("SHOPIFY_ACCESS_TOKEN", "")
    if not store or not token:
        raise HTTPException(status_code=500, detail="SHOPIFY_STORE and SHOPIFY_ACCESS_TOKEN must be set in environment")
    return ShopifyClient(store, token)


@app.get("/", response_class=HTMLResponse)
async def index():
    with open("/app/app/static/index.html") as f:
        return f.read()


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/import")
async def import_csv(file: UploadFile = File(...)):
    content = await file.read()
    groups = parse_csv(content)
    client = get_client()

    def stream():
        total = len(groups)
        created = updated = deleted = failed = skipped = 0
        for i, result in enumerate(import_products(client, groups), 1):
            action = result.get("action", "")
            if action == "created":
                created += 1
            elif action == "updated":
                updated += 1
            elif action == "deleted":
                deleted += 1
            elif action == "error":
                failed += 1
            else:
                skipped += 1
            result["progress"] = {"current": i, "total": total}
            yield json.dumps(result) + "\n"

        yield json.dumps({
            "done": True,
            "summary": {
                "total": total,
                "created": created,
                "updated": updated,
                "deleted": deleted,
                "failed": failed,
                "skipped": skipped,
            }
        }) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")


@app.get("/export")
async def export():
    client = get_client()
    try:
        csv_data = export_csv(client)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return StreamingResponse(
        iter([csv_data]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=shopify-export.csv"},
    )
