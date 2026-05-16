import time
import requests


class ShopifyClient:
    def __init__(self, store: str, access_token: str, api_version: str = "2024-01"):
        self.base = f"https://{store}/admin/api/{api_version}"
        self.session = requests.Session()
        self.session.headers.update({
            "X-Shopify-Access-Token": access_token,
            "Content-Type": "application/json",
        })
        self._last_call = 0.0

    def _throttle(self):
        # Stay under 2 req/s
        elapsed = time.time() - self._last_call
        if elapsed < 0.55:
            time.sleep(0.55 - elapsed)
        self._last_call = time.time()

    def _request(self, method: str, path: str, **kwargs):
        url = f"{self.base}{path}"
        for attempt in range(6):
            self._throttle()
            resp = self.session.request(method, url, **kwargs)
            if resp.status_code == 429:
                retry_after = float(resp.headers.get("Retry-After", 2 ** attempt))
                time.sleep(retry_after)
                continue
            resp.raise_for_status()
            return resp
        raise RuntimeError(f"Too many retries for {method} {path}")

    def get(self, path: str, **kwargs):
        return self._request("GET", path, **kwargs)

    def post(self, path: str, json: dict):
        return self._request("POST", path, json=json)

    def put(self, path: str, json: dict):
        return self._request("PUT", path, json=json)

    def delete(self, path: str):
        return self._request("DELETE", path)

    def find_product_by_handle(self, handle: str) -> dict | None:
        r = self.get("/products.json", params={"handle": handle, "fields": "id,handle,variants,options,images,status"})
        products = r.json().get("products", [])
        return products[0] if products else None

    def find_product_by_id(self, product_id: str) -> dict | None:
        try:
            r = self.get(f"/products/{product_id}.json")
            return r.json().get("product")
        except Exception:
            return None

    def create_product(self, payload: dict) -> dict:
        r = self.post("/products.json", json={"product": payload})
        return r.json()["product"]

    def update_product(self, product_id: str, payload: dict) -> dict:
        r = self.put(f"/products/{product_id}.json", json={"product": payload})
        return r.json()["product"]

    def delete_product(self, product_id: str):
        self.delete(f"/products/{product_id}.json")

    def add_image(self, product_id: str, src: str, position: int, alt: str) -> dict:
        r = self.post(f"/products/{product_id}/images.json", json={
            "image": {"src": src, "position": position, "alt": alt}
        })
        return r.json().get("image", {})

    def set_metafield(self, product_id: str, namespace: str, key: str, value: str):
        self.post(f"/products/{product_id}/metafields.json", json={
            "metafield": {"namespace": namespace, "key": key, "value": value, "type": "single_line_text_field"}
        })

    def all_products(self):
        """Yield all products using cursor-based pagination."""
        params = {"limit": 250}
        while True:
            r = self.get("/products.json", params=params)
            products = r.json().get("products", [])
            yield from products
            link = r.headers.get("Link", "")
            # Parse next page_info
            next_url = None
            for part in link.split(","):
                part = part.strip()
                if 'rel="next"' in part:
                    next_url = part.split(";")[0].strip().strip("<>")
                    break
            if not next_url:
                break
            # Extract page_info from next URL
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(next_url).query)
            page_info = qs.get("page_info", [None])[0]
            if not page_info:
                break
            params = {"limit": 250, "page_info": page_info}

    def get_locations(self) -> list:
        r = self.get("/locations.json")
        return r.json().get("locations", [])
