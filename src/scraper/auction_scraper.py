"""Web scraper for BringATrailer auction pages."""
import time
from typing import Optional
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

from src.data.models import Auction
from src.scraper.bid_parser import BidParser


class AuctionScraper:
    """Scrapes auction data from BringATrailer."""
    
    def __init__(self, delay: float = 1.5, timeout: int = 30, headless: bool = True):
        """
        Initialize the scraper.
        
        Args:
            delay: Delay between requests in seconds (rate limiting)
            timeout: Request timeout in seconds
            headless: Whether to run browser in headless mode
        """
        self.delay = delay
        self.timeout = timeout
        self.headless = headless
        self.parser = BidParser()
        self.last_request_time = 0
        self._driver = None
    
    def _get_driver(self):
        """Get or create a Selenium WebDriver instance using system ChromeDriver."""
        if self._driver is None:
            chrome_options = Options()
            if self.headless:
                chrome_options.add_argument('--headless')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--window-size=1920,1080')
            chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
            
            try:
                self._driver = webdriver.Chrome(options=chrome_options)
                print("[DEBUG] Using system ChromeDriver")
            except WebDriverException as e:
                raise RuntimeError(
                    f"Failed to initialize Chrome driver: {str(e)}\n"
                    "Please ensure ChromeDriver is installed and in your PATH."
                )
        
        return self._driver
    
    def _scroll_to_load_comments(self, driver, max_scrolls: int = 10, scroll_pause: float = 2.0):
        """Scroll down the page to load dynamically loaded comments."""
        print("[DEBUG] Scrolling to load comments...")
        last_height = driver.execute_script("return document.body.scrollHeight")
        scrolls = 0
        last_bid_count = 0
        
        while scrolls < max_scrolls:
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(scroll_pause)
            new_height = driver.execute_script("return document.body.scrollHeight")
            bat_bids = driver.find_elements(By.CSS_SELECTOR, ".bat-bid, [class*='bat-bid']")
            current_bid_count = len(bat_bids)
            
            if new_height == last_height and current_bid_count == last_bid_count:
                driver.execute_script("window.scrollBy(0, -500);")
                time.sleep(0.5)
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(scroll_pause)
                new_height = driver.execute_script("return document.body.scrollHeight")
                bat_bids = driver.find_elements(By.CSS_SELECTOR, ".bat-bid, [class*='bat-bid']")
                current_bid_count = len(bat_bids)
                if new_height == last_height and current_bid_count == last_bid_count:
                    print(f"[DEBUG]   No more content loading after {scrolls + 1} scrolls")
                    break
            
            last_height = new_height
            last_bid_count = current_bid_count
            scrolls += 1
        
        driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(1)
    
    def scrape_auction(self, url: str) -> Auction:
        """
        Scrape an auction page and extract bid data.
        
        Args:
            url: URL of the auction page
            
        Returns:
            Auction object with bids
        """
        # Validate URL input
        if not url or not isinstance(url, str):
            auction = Auction(url=str(url) if url else "")
            auction.error = f"Invalid URL: {url}"
            print(f"[ERROR] {auction.error}")
            return auction
        
        auction = Auction(url=url)
        
        try:
            self._wait_for_rate_limit()
            print(f"[DEBUG] Loading page: {url}")
            
            # Validate URL before using it
            if not url or not isinstance(url, str):
                raise ValueError(f"Invalid URL: {url}")
            
            driver = self._get_driver()
            
            # Measure page load time
            load_start_time = time.time()
            try:
                driver.get(url)
                
                print("[DEBUG] Waiting for page to load...")
                try:
                    WebDriverWait(driver, self.timeout).until(
                        EC.presence_of_element_located((By.TAG_NAME, "body"))
                    )
                except TimeoutException:
                    load_end_time = time.time()
                    page_load_time = load_end_time - load_start_time
                    auction.page_load_time = page_load_time
                    raise RuntimeError("Page failed to load within timeout period")
                
                load_end_time = time.time()
                page_load_time = load_end_time - load_start_time
                auction.page_load_time = page_load_time
            except Exception as load_error:
                # Record load time even if there was an error
                load_end_time = time.time()
                page_load_time = load_end_time - load_start_time
                auction.page_load_time = page_load_time
                raise
            
            time.sleep(2)
            self._scroll_to_load_comments(driver)
            
            print("[DEBUG] Getting page source...")
            html = driver.page_source
            if not html or not isinstance(html, str):
                raise ValueError(f"Invalid HTML from page source: {type(html)}")
            
            print("[DEBUG] Parsing HTML with BeautifulSoup...")
            soup = BeautifulSoup(html, 'lxml')
            
            print("[DEBUG] Extracting title...")
            title_elem = soup.find(['h1', 'title'])
            if title_elem:
                try:
                    title_text = title_elem.get_text()
                    if title_text and isinstance(title_text, str):
                        auction.title = title_text.strip()
                except (AttributeError, TypeError) as e:
                    print(f"[DEBUG] Error extracting title from element: {e}")
                    pass
            
            # Fallback to URL-based title if no title found
            if not auction.title:
                try:
                    if url and isinstance(url, str) and url.strip():
                        url_parts = url.split('/')
                        auction.title = url_parts[-1] if url_parts and url_parts[-1] else "Untitled Auction"
                    else:
                        auction.title = "Untitled Auction"
                except (AttributeError, TypeError) as e:
                    print(f"[DEBUG] Error extracting title from URL: {e}, url type: {type(url)}, url value: {url}")
                    auction.title = "Untitled Auction"
            
            print(f"[DEBUG] Auction title: {auction.title}")
            print("[DEBUG] Parsing bids...")
            bids = self.parser.parse_bids(html)
            auction.bids = bids
            print(f"[DEBUG] Found {len(bids)} bids")
            
        except WebDriverException as e:
            try:
                error_msg = str(e) if e else "Unknown browser error"
                auction.error = f"Browser error: {error_msg}"
            except Exception:
                auction.error = "Browser error: Unknown error occurred"
            print(f"[ERROR] {auction.error}")
        except Exception as e:
            try:
                error_msg = str(e) if e else "Unknown error"
                auction.error = f"Error scraping auction: {error_msg}"
                # Print full traceback for debugging
                import traceback
                print(f"[ERROR] Full traceback:\n{traceback.format_exc()}")
            except Exception as format_error:
                auction.error = f"Error scraping auction: {type(e).__name__}"
                print(f"[ERROR] {auction.error}")
                print(f"[ERROR] Additional error formatting exception: {format_error}")
        
        return auction
    
    def _wait_for_rate_limit(self):
        """Wait if necessary to respect rate limiting."""
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.delay:
            sleep_time = self.delay - time_since_last
            time.sleep(sleep_time)
        
        self.last_request_time = time.time()
    
    def close(self):
        """Close the browser driver."""
        if self._driver:
            self._driver.quit()
            self._driver = None
    
    def __del__(self):
        """Cleanup on deletion."""
        self.close()
