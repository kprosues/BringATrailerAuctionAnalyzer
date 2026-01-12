"""Auction URL discoverer for BringATrailer auctions page."""
import time
import random
from typing import List, Set
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

from src.utils.helpers import has_year_in_url


class AuctionDiscoverer:
    """Discovers auction URLs from the BringATrailer auctions listing page."""
    
    AUCTIONS_URL = "https://bringatrailer.com/auctions/results/?location=US&bidTo=100000"
    
    def __init__(self, timeout: int = 30, headless: bool = True):
        """
        Initialize the discoverer.
        
        Args:
            timeout: Request timeout in seconds
            headless: Whether to run browser in headless mode
        """
        self.timeout = timeout
        self.headless = headless
        self._driver = None
    
    def _random_delay(self, min_ms: int = 50, max_ms: int = 700) -> float:
        """
        Get a random delay duration in seconds.
        
        Args:
            min_ms: Minimum delay in milliseconds
            max_ms: Maximum delay in milliseconds
            
        Returns:
            Random delay in seconds
        """
        delay_ms = random.randint(min_ms, max_ms)
        return delay_ms / 1000.0
    
    def _get_driver(self):
        """Get or create a Selenium WebDriver instance."""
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
                print("[DEBUG] Using system ChromeDriver for discovery")
            except WebDriverException as e:
                raise RuntimeError(
                    f"Failed to initialize Chrome driver: {str(e)}\n"
                    "Please ensure ChromeDriver is installed and in your PATH."
                )
        
        return self._driver
    
    def _extract_auction_urls_from_page(self, driver) -> Set[str]:
        """
        Extract unique auction URLs from the auctions-completed-container.
        
        Args:
            driver: Selenium WebDriver instance
            
        Returns:
            Set of unique auction URLs
        """
        discovered_urls: Set[str] = set()
        
        try:
            # Find the container with id "auctions-completed-container"
            container = driver.find_element(By.ID, "auctions-completed-container")
            
            # Extract URLs from within the container only
            auction_elements = container.find_elements(
                By.CSS_SELECTOR, 
                "a[href*='/listing/']"
            )
            
            for element in auction_elements:
                try:
                    href = element.get_attribute('href')
                    if href and '/listing/' in href and 'bringatrailer.com' in href:
                        # Clean up the URL (remove fragments, query params if needed)
                        url = href.split('#')[0].split('?')[0]
                        # Only include URLs that contain a year (4-digit year like 2020, 2021, etc.)
                        if has_year_in_url(url):
                            discovered_urls.add(url)
                except Exception as e:
                    print(f"[DEBUG] Error extracting URL from element: {e}")
                    continue
        except Exception as e:
            print(f"[DEBUG] Error finding auctions-completed-container: {e}")
            # Fallback to searching entire page if container not found
            auction_elements = driver.find_elements(
                By.CSS_SELECTOR, 
                "a[href*='/listing/']"
            )
            for element in auction_elements:
                try:
                    href = element.get_attribute('href')
                    if href and '/listing/' in href and 'bringatrailer.com' in href:
                        url = href.split('#')[0].split('?')[0]
                        # Only include URLs that contain a year (4-digit year like 2020, 2021, etc.)
                        if has_year_in_url(url):
                            discovered_urls.add(url)
                except Exception:
                    continue
        
        return discovered_urls
    
    def _find_load_more_button(self, driver):
        """
        Find the "Show More" button with data-bind="click: loadNextPage" and class "auctions-footer-content".
        Also checks parent/child elements for the data-bind attribute.
        
        Args:
            driver: Selenium WebDriver instance
            
        Returns:
            WebElement if found, None otherwise
        """
        # Try multiple strategies to find the button with detailed debugging
        strategies = [
            # Strategy 1: Exact match with data-bind and class
            (By.CSS_SELECTOR, '.auctions-footer-content[data-bind*="loadNextPage"]'),
            # Strategy 2: Any element with class and data-bind
            (By.CSS_SELECTOR, '[data-bind*="loadNextPage"].auctions-footer-content'),
            # Strategy 3: Just class, then check attributes and parent/child
            (By.CSS_SELECTOR, '.auctions-footer-content'),
            # Strategy 4: XPath with text
            (By.XPATH, "//*[contains(@class, 'auctions-footer-content')]"),
            # Strategy 5: XPath with text content
            (By.XPATH, "//*[contains(text(), 'Show More')]"),
            # Strategy 6: Any element with data-bind containing loadNextPage
            (By.CSS_SELECTOR, '[data-bind*="loadNextPage"]'),
        ]
        
        for strategy_type, selector in strategies:
            try:
                elements = driver.find_elements(strategy_type, selector)
                print(f"[DEBUG] Strategy '{selector}': Found {len(elements)} element(s)")
                
                for element in elements:
                    try:
                        # Get attributes and text
                        data_bind = element.get_attribute('data-bind') or ''
                        class_attr = element.get_attribute('class') or ''
                        text = element.text.strip()
                        tag_name = element.tag_name.lower()
                        
                        # Check parent element for data-bind
                        parent_data_bind = ''
                        try:
                            parent = driver.execute_script("return arguments[0].parentElement;", element)
                            if parent:
                                parent_data_bind = parent.get_attribute('data-bind') or ''
                        except Exception:
                            pass
                        
                        # Check child elements for data-bind or clickable elements
                        clickable_child = None
                        try:
                            children = element.find_elements(By.CSS_SELECTOR, '*')
                            for child in children:
                                child_data_bind = child.get_attribute('data-bind') or ''
                                if 'loadNextPage' in child_data_bind:
                                    clickable_child = child
                                    break
                        except Exception:
                            pass
                        
                        print(f"[DEBUG]   Element: tag={tag_name}, class={class_attr[:50]}, data-bind={data_bind[:50]}, parent-data-bind={parent_data_bind[:50]}, text={text[:50]}")
                        
                        # Check if it matches our criteria
                        has_class = 'auctions-footer-content' in class_attr
                        has_data_bind = 'loadNextPage' in data_bind or 'loadNextPage' in parent_data_bind
                        has_text = 'Show More' in text or 'show more' in text.lower()
                        
                        # If we found a clickable child, use that instead
                        if clickable_child:
                            print(f"[DEBUG]   MATCH FOUND: Using clickable child element")
                            return clickable_child
                        
                        # Match if it has the class and either data-bind or text
                        if has_class and (has_data_bind or has_text):
                            print(f"[DEBUG]   MATCH FOUND: {tag_name} with class and (data-bind or text)")
                            return element
                        # Also match if it has data-bind and text
                        elif has_data_bind and has_text:
                            print(f"[DEBUG]   MATCH FOUND: {tag_name} with data-bind and text")
                            return element
                    except Exception as e:
                        print(f"[DEBUG]   Error checking element: {e}")
                        continue
            except Exception as e:
                print(f"[DEBUG] Strategy '{selector}' failed: {e}")
                continue
        
        print("[DEBUG] No matching button found with any strategy")
        return None
    
    def _click_load_more_button(self, driver):
        """
        Click the load more button to load additional auctions.
        Scrolls to bottom of page first, then waits for the button to be visible before clicking.
        
        Args:
            driver: Selenium WebDriver instance
            
        Returns:
            True if button was found and clicked, False otherwise
        """
        try:
            # Scroll to bottom of page first to ensure button is in view
            print("[DEBUG] Scrolling to bottom of page...")
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(self._random_delay() * 2)  # Wait longer after scrolling
            
            # Wait for the button to be present and visible
            wait = WebDriverWait(driver, 15)  # Increased wait time to 15 seconds
            
            print("[DEBUG] Searching for Show More button...")
            # First try to find the button using our improved find method
            button = self._find_load_more_button(driver)
            
            # If found, wait for it to be clickable
            if button:
                try:
                    print("[DEBUG] Button found, waiting for it to be clickable...")
                    button = wait.until(EC.element_to_be_clickable(button))
                except Exception as e:
                    print(f"[DEBUG] Button found but not clickable yet: {e}")
                    # Try waiting for visibility instead
                    try:
                        button = wait.until(EC.visibility_of(button))
                    except Exception:
                        print("[DEBUG] Button not visible, trying to find again...")
                        button = None
            
            # If still not found, try waiting for it with WebDriverWait
            if not button:
                print("[DEBUG] Trying WebDriverWait strategies...")
                try:
                    # Wait for button with data-bind and class
                    button = wait.until(
                        EC.element_to_be_clickable((
                            By.CSS_SELECTOR,
                            '.auctions-footer-content[data-bind*="loadNextPage"]'
                        ))
                    )
                    # Verify it has "Show More" text
                    if button and 'Show More' not in button.text and 'show more' not in button.text.lower():
                        print("[DEBUG] Button found but doesn't have 'Show More' text")
                        button = None
                except Exception as e:
                    print(f"[DEBUG] WebDriverWait strategy 1 failed: {e}")
                    pass
                
                # If not found, try XPath with text
                if not button:
                    try:
                        button = wait.until(
                            EC.element_to_be_clickable((
                                By.XPATH,
                                "//*[contains(@class, 'auctions-footer-content') and contains(text(), 'Show More')]"
                            ))
                        )
                    except Exception as e:
                        print(f"[DEBUG] WebDriverWait strategy 2 failed: {e}")
                        pass
            
            if button:
                # Get current auction count before clicking
                try:
                    container = driver.find_element(By.ID, "auctions-completed-container")
                    initial_auction_count = len(container.find_elements(By.CSS_SELECTOR, "a[href*='/listing/']"))
                    print(f"[DEBUG] Initial auction count in container: {initial_auction_count}")
                except Exception:
                    initial_auction_count = 0
                
                # Scroll to button to ensure it's in view
                print("[DEBUG] Scrolling button into view...")
                driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", button)
                time.sleep(self._random_delay())
                
                # Wait a bit more to ensure it's fully visible and clickable
                wait.until(EC.element_to_be_clickable(button))
                time.sleep(self._random_delay())
                
                # Try clicking - use multiple methods to ensure Knockout.js binding fires
                print("[DEBUG] Clicking Show More button...")
                click_success = False
                
                # Method 1: Try to find and call loadNextPage function from parent scope
                try:
                    result = driver.execute_script("""
                        var element = arguments[0];
                        // Try to find loadNextPage in various ways
                        if (typeof ko !== 'undefined') {
                            // Try contextFor first (for elements with bindings)
                            var context = ko.contextFor(element);
                            if (context && context.$data && typeof context.$data.loadNextPage === 'function') {
                                context.$data.loadNextPage();
                                return 'context.$data';
                            }
                            // Try dataFor
                            var data = ko.dataFor(element);
                            if (data && typeof data.loadNextPage === 'function') {
                                data.loadNextPage();
                                return 'dataFor';
                            }
                            // Try parent element
                            var parent = element.parentElement;
                            if (parent) {
                                context = ko.contextFor(parent);
                                if (context && context.$data && typeof context.$data.loadNextPage === 'function') {
                                    context.$data.loadNextPage();
                                    return 'parent.context.$data';
                                }
                            }
                        }
                        // Try to find in window scope
                        if (typeof window.loadNextPage === 'function') {
                            window.loadNextPage();
                            return 'window';
                        }
                        return false;
                    """, button)
                    if result:
                        print(f"[DEBUG] Triggered loadNextPage via: {result}")
                        click_success = True
                    else:
                        print("[DEBUG] loadNextPage function not found in Knockout context")
                except Exception as e:
                    print(f"[DEBUG] Direct Knockout binding failed: {e}")
                
                # Method 2: Try JavaScript click (should trigger Knockout if binding is set up)
                if not click_success:
                    try:
                        driver.execute_script("arguments[0].click();", button)
                        print("[DEBUG] JavaScript click executed")
                        click_success = True
                    except Exception as e:
                        print(f"[DEBUG] JavaScript click failed: {e}")
                
                # Method 3: Try regular click as fallback
                if not click_success:
                    try:
                        button.click()
                        print("[DEBUG] Regular click executed")
                        click_success = True
                    except Exception as e:
                        print(f"[DEBUG] Regular click failed: {e}")
                
                # Method 4: Try dispatching click event with all properties
                if not click_success:
                    try:
                        driver.execute_script("""
                            var element = arguments[0];
                            // Create a proper click event
                            var event = new MouseEvent('click', {
                                bubbles: true,
                                cancelable: true,
                                view: window,
                                detail: 1,
                                button: 0,
                                buttons: 1
                            });
                            element.dispatchEvent(event);
                        """, button)
                        print("[DEBUG] Dispatched click event")
                        click_success = True
                    except Exception as e:
                        print(f"[DEBUG] Event dispatch failed: {e}")
                
                if not click_success:
                    print("[DEBUG] WARNING: All click methods failed!")
                
                # Wait for content to load - check if container updates
                print("[DEBUG] Waiting for new content to load...")
                max_wait_time = 5  # seconds
                wait_start = time.time()
                new_content_loaded = False
                
                while time.time() - wait_start < max_wait_time:
                    try:
                        container = driver.find_element(By.ID, "auctions-completed-container")
                        current_auction_count = len(container.find_elements(By.CSS_SELECTOR, "a[href*='/listing/']"))
                        if current_auction_count > initial_auction_count:
                            print(f"[DEBUG] New content loaded! Count increased from {initial_auction_count} to {current_auction_count}")
                            new_content_loaded = True
                            break
                    except Exception:
                        pass
                    time.sleep(0.5)
                
                if not new_content_loaded:
                    print("[DEBUG] No new content detected, but continuing anyway...")
                
                # Scroll to bottom of page after clicking to ensure new content is visible
                print("[DEBUG] Scrolling to bottom after click to load new content...")
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(self._random_delay() * 3)  # Wait longer for new content to fully load
                
                return True
            else:
                print("[DEBUG] Show More button not found or not visible")
                return False
        except TimeoutException:
            print("[DEBUG] Timeout waiting for Show More button to be visible")
            return False
        except Exception as e:
            print(f"[DEBUG] Error clicking load more button: {e}")
            return False
    
    def _load_auctions_until_enough(self, driver, max_count: int, max_clicks: int = 50) -> Set[str]:
        """
        Click the load more button to load additional auctions until we have enough.
        
        Args:
            driver: Selenium WebDriver instance
            max_count: Maximum number of unique auction URLs to collect
            max_clicks: Maximum number of button clicks
            
        Returns:
            Set of unique auction URLs discovered
        """
        print(f"[DEBUG] Loading auctions by clicking load more button (target: {max_count})...")
        discovered_urls: Set[str] = set()
        clicks = 0
        last_unique_count = 0
        no_change_count = 0
        
        while clicks < max_clicks:
            # Extract URLs from current page state BEFORE clicking
            current_urls = self._extract_auction_urls_from_page(driver)
            discovered_urls.update(current_urls)
            current_unique_count = len(discovered_urls)
            
            print(f"[DEBUG]   Before click {clicks + 1}: Found {current_unique_count} unique auction URL(s)")
            
            # Stop if we have enough unique URLs
            if current_unique_count >= max_count:
                print(f"[DEBUG]   Reached target of {max_count} auctions after {clicks} click(s)")
                break
            
            # Try to click the load more button
            button_clicked = self._click_load_more_button(driver)
            if not button_clicked:
                print(f"[DEBUG]   Load more button not found or not clickable after {clicks + 1} click(s)")
                break
            
            clicks += 1
            
            # Wait for new content to load and then extract URLs again
            print(f"[DEBUG]   Waiting for new content after click {clicks}...")
            time.sleep(self._random_delay() * 3)  # Wait longer for AJAX/content to load
            
            # Extract URLs again after clicking to see if new ones were added
            new_urls = self._extract_auction_urls_from_page(driver)
            discovered_urls.update(new_urls)
            new_unique_count = len(discovered_urls)
            
            print(f"[DEBUG]   After click {clicks}: Found {new_unique_count} unique auction URL(s)")
            
            # Check if we got new URLs
            if new_unique_count == current_unique_count:
                no_change_count += 1
                print(f"[DEBUG]   No new URLs added (count unchanged: {current_unique_count})")
                if no_change_count >= 2:
                    print(f"[DEBUG]   No new auctions loaded after {clicks} click(s)")
                    break
            else:
                print(f"[DEBUG]   New URLs added! Count increased from {current_unique_count} to {new_unique_count}")
                no_change_count = 0
            
            last_unique_count = new_unique_count
        
        print(f"[DEBUG] Finished loading. Total unique auction URLs found: {len(discovered_urls)}")
        
        return discovered_urls
    
    def discover_auctions(self, max_count: int = 50) -> List[str]:
        """
        Discover auction URLs from the BaT auctions page.
        
        Args:
            max_count: Maximum number of auction URLs to return
            
        Returns:
            List of auction URLs (up to max_count)
        """
        print(f"[DEBUG] Discovering up to {max_count} auctions from {self.AUCTIONS_URL}")
        
        try:
            driver = self._get_driver()
            driver.get(self.AUCTIONS_URL)
            
            print("[DEBUG] Waiting for page to load...")
            try:
                # Wait for the auctions-completed-container to be present
                WebDriverWait(driver, self.timeout).until(
                    EC.presence_of_element_located((By.ID, "auctions-completed-container"))
                )
            except TimeoutException:
                raise RuntimeError("Page failed to load - auctions-completed-container not found within timeout period")
            
            time.sleep(self._random_delay())
            
            # Click load more button and extract URLs until we have enough
            discovered_urls = self._load_auctions_until_enough(driver, max_count)
            
            # Return up to max_count URLs
            result = list(discovered_urls)[:max_count]
            print(f"[DEBUG] Discovered {len(result)} unique auction URL(s)")
            
            return result
            
        except WebDriverException as e:
            error_msg = f"Browser error during discovery: {str(e)}"
            print(f"[ERROR] {error_msg}")
            raise RuntimeError(error_msg)
        except Exception as e:
            error_msg = f"Error discovering auctions: {str(e)}"
            print(f"[ERROR] {error_msg}")
            import traceback
            print(f"[ERROR] Full traceback:\n{traceback.format_exc()}")
            raise RuntimeError(error_msg)
    
    def close(self):
        """Close the browser driver."""
        if self._driver:
            self._driver.quit()
            self._driver = None
    
    def __del__(self):
        """Cleanup on deletion."""
        self.close()
