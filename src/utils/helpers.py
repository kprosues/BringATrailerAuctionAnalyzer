"""Utility helper functions."""
import re
from datetime import datetime, timedelta
from typing import Optional


def parse_price(price_str: str) -> Optional[float]:
    """
    Parse a price string like '$12,345' or '$1,234,567' to float.
    
    Args:
        price_str: String containing price (e.g., '$12,345')
        
    Returns:
        Float value of price, or None if parsing fails
    """
    # Handle None or empty string
    if not price_str or not isinstance(price_str, str):
        return None
    
    # Remove $ and commas, then try to convert to float
    cleaned = price_str.replace('$', '').replace(',', '').strip()
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_relative_time(time_str: str, reference_time: Optional[datetime] = None) -> Optional[datetime]:
    """
    Parse relative time strings like '2 hours ago', '3 days ago', etc.
    Also supports absolute formats like 'Jan 5 at 10:55 AM'.
    
    Args:
        time_str: Relative time string or absolute date string
        reference_time: Reference datetime (defaults to now)
        
    Returns:
        Datetime object, or None if parsing fails
    """
    if reference_time is None:
        reference_time = datetime.now()
    
    # Handle None or empty string
    if not time_str or not isinstance(time_str, str):
        return None
    
    # Normalize the string
    time_str_orig = time_str
    time_str = time_str.lower().strip()
    
    # Pattern for absolute dates like "Jan 5 at 10:55 AM" or "January 5 at 10:55 AM"
    absolute_pattern = r'(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d+)\s+at\s+(\d+):(\d+)\s+(am|pm)'
    match = re.search(absolute_pattern, time_str, re.IGNORECASE)
    if match:
        month_names = {
            'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
            'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12
        }
        month_abbr = match.group(1).lower()[:3]
        month = month_names.get(month_abbr)
        if month:
            day = int(match.group(2))
            hour = int(match.group(3))
            minute = int(match.group(4))
            am_pm = match.group(5).lower()
            
            # Convert to 24-hour format
            if am_pm == 'pm' and hour != 12:
                hour += 12
            elif am_pm == 'am' and hour == 12:
                hour = 0
            
            # Use current year (or reference_time year)
            year = reference_time.year
            
            try:
                return datetime(year, month, day, hour, minute)
            except ValueError:
                # Invalid date (e.g., Feb 30), try with previous year
                try:
                    return datetime(year - 1, month, day, hour, minute)
                except ValueError:
                    pass
    
    # Pattern for relative times: "X unit(s) ago"
    pattern = r'(\d+)\s+(second|minute|hour|day|week|month|year)s?\s+ago'
    match = re.search(pattern, time_str)
    
    if not match:
        return None
    
    value = int(match.group(1))
    unit = match.group(2)
    
    # Map units to timedelta
    unit_map = {
        'second': timedelta(seconds=1),
        'minute': timedelta(minutes=1),
        'hour': timedelta(hours=1),
        'day': timedelta(days=1),
        'week': timedelta(weeks=1),
        'month': timedelta(days=30),  # Approximate
        'year': timedelta(days=365),  # Approximate
    }
    
    if unit in unit_map:
        delta = unit_map[unit] * value
        return reference_time - delta
    
    return None


def is_valid_url(url: str) -> bool:
    """
    Check if a string is a valid URL.
    
    Args:
        url: URL string to validate
        
    Returns:
        True if valid URL, False otherwise
    """
    if not url or not isinstance(url, str):
        return False
    
    url = url.strip()
    if not url:
        return False
    
    # Basic URL validation
    url_pattern = re.compile(
        r'^https?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
        r'localhost|'  # localhost...
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)
    
    return bool(url_pattern.match(url))


def has_year_in_url(url: str) -> bool:
    """
    Check if a URL contains a 4-digit year (19xx or 20xx) in its path.
    
    Args:
        url: URL string to check
        
    Returns:
        True if URL contains a year, False otherwise
    """
    if not url or not isinstance(url, str):
        return False
    
    # Look for 4-digit years (1900-2099) in the URL path
    # Pattern matches years like 1900-2099
    year_pattern = re.compile(r'\b(19|20)\d{2}\b')
    return bool(year_pattern.search(url))