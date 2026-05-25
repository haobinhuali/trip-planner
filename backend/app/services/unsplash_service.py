"""Unsplash 图片服务"""

from typing import List, Optional
import requests
from loguru import logger

from ..config import get_settings


class UnsplashService:
    def __init__(self):
        settings = get_settings()
        self.access_key = settings.unsplash_access_key
        self.base_url = "https://api.unsplash.com"

    def search_photos(self, query: str, per_page: int = 5) -> List[dict]:
        if not self.access_key:
            return []
        try:
            response = requests.get(
                f"{self.base_url}/search/photos",
                params={"query": query, "per_page": per_page, "client_id": self.access_key},
                timeout=10,
            )
            response.raise_for_status()
            results = response.json().get("results", [])
            return [
                {
                    "id": p.get("id"),
                    "url": p.get("urls", {}).get("regular"),
                    "thumb": p.get("urls", {}).get("thumb"),
                    "description": p.get("description") or p.get("alt_description"),
                    "photographer": p.get("user", {}).get("name"),
                }
                for p in results
            ]
        except Exception as e:
            logger.warning(f"Unsplash 搜索失败: {e}")
            return []

    def get_photo_url(self, query: str) -> Optional[str]:
        photos = self.search_photos(query, per_page=1)
        return photos[0].get("url") if photos else None


_unsplash_service: Optional[UnsplashService] = None


def get_unsplash_service() -> UnsplashService:
    global _unsplash_service
    if _unsplash_service is None:
        _unsplash_service = UnsplashService()
    return _unsplash_service
