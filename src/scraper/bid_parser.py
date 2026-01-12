"""Parser for extracting bid information from HTML."""
import re
from datetime import datetime
from typing import List, Optional
from bs4 import BeautifulSoup

from src.data.models import Bid
from src.utils.helpers import parse_price, parse_relative_time


class BidParser:
    """Parses bid information from BringATrailer HTML."""
    
    def __init__(self):
        """Initialize the bid parser."""
        # Pattern to match bid prices: $XX,XXX or $XXX,XXX
        self.price_pattern = re.compile(r'\$[\d,]+(?:\.\d{2})?')
        # Common patterns for timestamps
        self.time_patterns = [
            re.compile(r'(\d+\s+(?:second|minute|hour|day|week|month|year)s?\s+ago)', re.IGNORECASE),
            re.compile(r'(\d{1,2}/\d{1,2}/\d{2,4})', re.IGNORECASE),
            re.compile(r'(\d{4}-\d{2}-\d{2})', re.IGNORECASE),
            # Pattern for "Jan 5 at 10:55 AM" format
            re.compile(r'((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d+\s+at\s+\d+:\d+\s+(?:am|pm))', re.IGNORECASE),
        ]
    
    def parse_bids(self, html: str, reference_time: Optional[datetime] = None) -> List[Bid]:
        """
        Parse bids from HTML content.
        
        Args:
            html: HTML content of the auction page
            reference_time: Reference time for relative timestamps
            
        Returns:
            List of Bid objects sorted by timestamp
        """
        print("[DEBUG] Starting bid parsing...")
        if reference_time is None:
            reference_time = datetime.now()
        
        # Validate HTML input
        if not html or not isinstance(html, str):
            print(f"[DEBUG] Invalid HTML input: {type(html)}")
            return []
        
        try:
            soup = BeautifulSoup(html, 'lxml')
        except Exception as e:
            print(f"[DEBUG] Error parsing HTML with BeautifulSoup: {e}")
            return []
        bids = []
        
        # Try to find comment section - BringATrailer typically uses specific classes
        # Common patterns: comments, comment-list, auction-comments, etc.
        comment_sections = soup.find_all(['div', 'section'], class_=re.compile(
            r'comment|bid|auction.*comment', re.IGNORECASE
        ))
        
        print(f"[DEBUG] Found {len(comment_sections)} comment section(s)")
        
        # Also search for bat-bid elements directly in the entire page
        # This ensures we find bids even if comment sections aren't detected
        all_bat_bids = soup.find_all(['div', 'li', 'article'], class_=lambda x: x and any('bat-bid' in str(cls).lower() for cls in x))
        
        # If no specific comment section found, search entire page
        if not comment_sections:
            comment_sections = [soup]
            print("[DEBUG] No comment sections found, searching entire page")
        
        # Extract bids from each comment section
        for section_idx, section in enumerate(comment_sections):
            section_classes = section.get('class', [])
            
            # Check if the section itself is a bat-bid element
            is_bat_bid_section = section_classes and any('bat-bid' in str(cls).lower() for cls in section_classes)
            
            if is_bat_bid_section:
                # The section itself is a bid comment - process it directly
                print(f"[DEBUG] Processing bat-bid section {section_idx + 1} (classes: {section_classes})")
                comment_bids = self._extract_bids_from_comment(section, reference_time)
                if comment_bids:
                    print(f"[DEBUG]   Extracted {len(comment_bids)} bid(s) from bat-bid section")
                    bids.extend(comment_bids)
                else:
                    # Debug why no bid was extracted
                    text_preview = section.get_text()[:100].replace('\n', ' ')
                    print(f"[DEBUG]   NO BID EXTRACTED from bat-bid section - text preview: {text_preview}...")
            else:
                # Look for bat-bid elements within this section
                print(f"[DEBUG] Processing section {section_idx + 1} (classes: {section_classes})")
                bid_comments = section.find_all(['div', 'li', 'article'], 
                                               class_=lambda x: x and any('bat-bid' in str(cls).lower() for cls in x))
                
                # Process each bid comment - each should yield exactly one bid
                for comment_idx, comment in enumerate(bid_comments):
                    comment_classes = comment.get('class', [])
                    comment_bids = self._extract_bids_from_comment(comment, reference_time)
                    if comment_bids:
                        print(f"[DEBUG]   Bid comment {comment_idx + 1} (classes: {comment_classes}): extracted {len(comment_bids)} bid(s)")
                        bids.extend(comment_bids)
                    else:
                        # Debug why no bid was extracted
                        text_preview = comment.get_text()[:100].replace('\n', ' ')
                        print(f"[DEBUG]   Bid comment {comment_idx + 1} (classes: {comment_classes}): NO BID EXTRACTED - text preview: {text_preview}...")
        
        print(f"[DEBUG] Total bids extracted before deduplication: {len(bids)}")
        
        # Remove duplicates and sort by timestamp
        unique_bids = self._deduplicate_bids(bids)
        print(f"[DEBUG] Bids after deduplication: {len(unique_bids)}")
        unique_bids.sort(key=lambda b: b.timestamp)
        
        # Print final bids
        if unique_bids:
            print(f"[DEBUG] Final bids:")
            for i, bid in enumerate(unique_bids):
                print(f"[DEBUG]   Bid {i + 1}: ${bid.price:,.2f} at {bid.timestamp}")
        else:
            print("[DEBUG] No bids found!")
        
        return unique_bids
    
    def _extract_bids_from_comment(self, comment_element, reference_time: datetime) -> List[Bid]:
        """
        Extract bid information from a bat-bid comment element.
        Each bat-bid element should contain exactly ONE bid.
        
        Args:
            comment_element: BeautifulSoup element containing bid comment
            reference_time: Reference time for relative timestamps
            
        Returns:
            List containing at most one Bid object
        """
        # Try to find the bid price in specific child elements first
        # Look for common patterns: comment-text, or elements with USD/$ patterns
        bid_price = None
        
        # First, try to find price in comment-text element
        comment_text_elem = comment_element.find(['div', 'span', 'p'], class_=lambda x: x and 'comment-text' in str(x).lower())
        if comment_text_elem:
            text = comment_text_elem.get_text()
            price_matches = self.price_pattern.findall(text)
            if price_matches:
                prices = [parse_price(p) for p in price_matches]
                prices = [p for p in prices if p is not None and p > 0]
                if prices:
                    # Take the largest price from comment-text
                    bid_price = max(prices)
                    print(f"[DEBUG]     Found price ${bid_price:,.2f} in comment-text element")
        
        # If not found in comment-text, search the entire element
        if bid_price is None:
            text = comment_element.get_text()
            if not text or not isinstance(text, str):
                print(f"[DEBUG]     No text found in element")
                return []
            
            # Find all prices in the comment
            price_matches = self.price_pattern.findall(text)
            if not price_matches:
                print(f"[DEBUG]     No price patterns found in text (preview: {text[:150]}...)")
                return []
            
            print(f"[DEBUG]     Found {len(price_matches)} price pattern(s): {price_matches[:3]}{'...' if len(price_matches) > 3 else ''}")
            
            # Parse all prices and filter out invalid ones
            prices = [parse_price(p) for p in price_matches]
            prices = [p for p in prices if p is not None and p > 0]
            
            if not prices:
                print(f"[DEBUG]     No valid prices after parsing")
                return []
            
            print(f"[DEBUG]     Parsed {len(prices)} valid price(s): {[f'${p:,.2f}' for p in sorted(set(prices), reverse=True)[:5]]}")
            
            # Filter out prices that are likely not the actual bid
            text_lower = text.lower()
            is_service_fee_context = any(phrase in text_lower for phrase in [
                'service fee', 'bat service fee', 'vat on service fee'
            ])
            
            if is_service_fee_context:
                print(f"[DEBUG]     Service fee context detected")
            
            # For bat-bid elements, we want the LARGEST price that's not a service fee
            valid_prices = []
            filtered_count = 0
            for price in prices:
                # Skip very small amounts
                if price < 10:
                    filtered_count += 1
                    continue
                # Skip service fees in service fee context
                if is_service_fee_context and 250 <= price <= 7500:
                    filtered_count += 1
                    print(f"[DEBUG]       Filtered out ${price:,.2f} (service fee)")
                    continue
                valid_prices.append(price)
            
            if filtered_count > 0:
                print(f"[DEBUG]     Filtered out {filtered_count} price(s)")
            
            if not valid_prices:
                print(f"[DEBUG]     No valid prices after filtering")
                return []
            
            # Take the largest valid price as the bid amount
            bid_price = max(valid_prices)
        
        # Extract timestamp
        text = comment_element.get_text()
        timestamp = self._extract_timestamp(comment_element, text, reference_time)
        if timestamp is None:
            timestamp = reference_time
            print(f"[DEBUG]     No timestamp found, using reference time")
        else:
            print(f"[DEBUG]     Extracted timestamp: {timestamp}")
        
        comment_id_base = comment_element.get('id', '') or comment_element.get('data-id', '') or ''
        
        # Create comment ID
        if comment_id_base:
            comment_id = f"{comment_id_base}_{bid_price}"
        else:
            comment_id = f"{bid_price}_{timestamp.isoformat()}"
        
        print(f"[DEBUG]     Extracted bid: ${bid_price:,.2f} at {timestamp}")
        
        return [Bid(price=bid_price, timestamp=timestamp, comment_id=comment_id)]
    
    def _extract_timestamp(self, element, text: str, reference_time: datetime) -> Optional[datetime]:
        """
        Extract timestamp from comment element or text.
        
        Args:
            element: BeautifulSoup element
            text: Text content of the element
            reference_time: Reference time for relative timestamps
            
        Returns:
            Datetime object or None
        """
        # First, try to find time elements (common in HTML)
        time_elements = element.find_all(['time', 'span', 'div'], class_=re.compile(
            r'time|date|timestamp|ago', re.IGNORECASE
        ))
        
        for time_elem in time_elements:
            # Check datetime attribute
            datetime_attr = time_elem.get('datetime', '')
            if datetime_attr and isinstance(datetime_attr, str):
                try:
                    # Try ISO format
                    return datetime.fromisoformat(datetime_attr.replace('Z', '+00:00'))
                except (ValueError, AttributeError, TypeError):
                    pass
            
            # Check text content for relative time
            time_text = time_elem.get_text()
            if time_text:
                parsed = parse_relative_time(time_text, reference_time)
                if parsed:
                    return parsed
        
        # Search text for relative time patterns
        parsed = parse_relative_time(text, reference_time)
        if parsed:
            return parsed
        
        # Try to find date patterns in text
        for pattern in self.time_patterns:
            matches = pattern.findall(text)
            if matches:
                # Try to parse the first match
                match_str = matches[0]
                parsed = parse_relative_time(match_str, reference_time)
                if parsed:
                    return parsed
        
        return None
    
    def _deduplicate_bids(self, bids: List[Bid]) -> List[Bid]:
        """
        Remove duplicate bids based on price and timestamp.
        Uses price and comment_id for more accurate deduplication.
        
        Args:
            bids: List of bids
            
        Returns:
            List of unique bids
        """
        seen = set()
        unique = []
        duplicates = 0
        
        for bid in bids:
            # Use price and comment_id for deduplication
            # If comment_id is available, use it; otherwise use timestamp rounded to nearest minute
            if bid.comment_id:
                key = (round(bid.price, 2), bid.comment_id)
            else:
                key = (round(bid.price, 2), bid.timestamp.replace(second=0, microsecond=0))
            
            if key not in seen:
                seen.add(key)
                unique.append(bid)
            else:
                duplicates += 1
                print(f"[DEBUG]   Removed duplicate bid: ${bid.price:,.2f} at {bid.timestamp} (ID: {bid.comment_id})")
        
        if duplicates > 0:
            print(f"[DEBUG] Removed {duplicates} duplicate bid(s)")
        
        return unique
