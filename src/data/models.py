"""Data models for auctions and bids."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import List


@dataclass
class Bid:
    """Represents a single bid in an auction."""
    price: float
    timestamp: datetime
    comment_id: str = ""
    
    def __post_init__(self):
        """Validate bid data."""
        if self.price < 0:
            raise ValueError("Bid price cannot be negative")


@dataclass
class Auction:
    """Represents an auction with its bids."""
    url: str
    title: str = ""
    bids: List[Bid] = field(default_factory=list)
    scraped_at: datetime = field(default_factory=datetime.now)
    error: str = ""
    page_load_time: float = 0.0  # Page load time in seconds
    
    def __post_init__(self):
        """Sort bids by timestamp after initialization."""
        if self.bids:
            self.bids.sort(key=lambda b: b.timestamp)
    
    def add_bid(self, bid: Bid):
        """Add a bid and maintain sorted order."""
        self.bids.append(bid)
        self.bids.sort(key=lambda b: b.timestamp)
    
    @property
    def bid_count(self) -> int:
        """Get the number of bids."""
        return len(self.bids)
    
    @property
    def has_bids(self) -> bool:
        """Check if auction has any bids."""
        return len(self.bids) > 0
