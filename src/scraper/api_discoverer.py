"""API-based auction URL discoverer for BringATrailer."""
import time
from typing import List, Set
import urllib.request
import urllib.parse
import json

from src.utils.helpers import has_year_in_url


class APIAuctionDiscoverer:
    """Discovers auction URLs using BringATrailer's API."""
    
    API_BASE_URL = "https://bringatrailer.com/wp-json/bringatrailer/1.0/data/listings-filter"
    
    def __init__(self, timeout: int = 30):
        """
        Initialize the API discoverer.
        
        Args:
            timeout: Request timeout in seconds
        """
        self.timeout = timeout
    
    def _make_api_request(self, page: int = 1, per_page: int = 36) -> dict:
        """
        Make an API request to get auction listings.
        
        Args:
            page: Page number to fetch
            per_page: Number of items per page
            
        Returns:
            JSON response as dictionary
        """
        # Build query parameters
        params = {
            'page': page,
            'per_page': per_page,
            'get_items': 1,
            'get_stats': 0,
            'sort': 'td',  # Sort by time descending (most recent first)
            'origin[]': 9  # US origin filter
        }
        
        # Build URL with query parameters
        query_string = urllib.parse.urlencode(params, doseq=True)
        url = f"{self.API_BASE_URL}?{query_string}"
        
        print(f"[DEBUG] Making API request: {url}")
        
        try:
            # Create request with headers to mimic browser
            req = urllib.request.Request(
                url,
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept': 'application/json',
                    'Referer': 'https://bringatrailer.com/auctions/results/'
                }
            )
            
            # Make request with timeout
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                data = json.loads(response.read().decode('utf-8'))
                return data
                
        except urllib.error.HTTPError as e:
            error_msg = f"HTTP error {e.code}: {e.reason}"
            print(f"[ERROR] {error_msg}")
            raise RuntimeError(error_msg)
        except urllib.error.URLError as e:
            error_msg = f"URL error: {str(e)}"
            print(f"[ERROR] {error_msg}")
            raise RuntimeError(error_msg)
        except json.JSONDecodeError as e:
            error_msg = f"JSON decode error: {str(e)}"
            print(f"[ERROR] {error_msg}")
            raise RuntimeError(error_msg)
        except Exception as e:
            error_msg = f"Unexpected error making API request: {str(e)}"
            print(f"[ERROR] {error_msg}")
            raise RuntimeError(error_msg)
    
    def discover_auctions(self, max_count: int = 50) -> List[str]:
        """
        Discover auction URLs from the BaT API.
        
        Args:
            max_count: Maximum number of auction URLs to return
            
        Returns:
            List of auction URLs (up to max_count)
        """
        print(f"[DEBUG] Discovering up to {max_count} auctions via API")
        
        discovered_urls: Set[str] = set()
        page = 1
        per_page = 36  # API default
        
        try:
            while len(discovered_urls) < max_count:
                # Make API request
                response_data = self._make_api_request(page=page, per_page=per_page)
                
                # Check if we have items
                if 'items' not in response_data or not response_data['items']:
                    print(f"[DEBUG] No more items found at page {page}")
                    break
                
                # Extract URLs from items
                items = response_data['items']
                for item in items:
                    if len(discovered_urls) >= max_count:
                        break
                    
                    # Get URL from item
                    url = item.get('url', '')
                    if url and '/listing/' in url:
                        # Clean up the URL
                        url = url.split('#')[0].split('?')[0]
                        # Only include URLs that contain a year
                        if has_year_in_url(url):
                            discovered_urls.add(url)
                
                # Check if there are more pages
                pages_total = response_data.get('pages_total', 0)
                if page >= pages_total:
                    print(f"[DEBUG] Reached last page ({pages_total})")
                    break
                
                # Move to next page
                page += 1
                
                # Small delay to be respectful to the API
                time.sleep(0.5)
            
            # Return up to max_count URLs
            result = list(discovered_urls)[:max_count]
            print(f"[DEBUG] Discovered {len(result)} unique auction URL(s) via API")
            
            return result
            
        except Exception as e:
            error_msg = f"Error discovering auctions via API: {str(e)}"
            print(f"[ERROR] {error_msg}")
            raise RuntimeError(error_msg)
    
    def close(self):
        """Close method for compatibility with Selenium-based discoverer (no-op for API)."""
        pass
