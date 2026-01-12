"""Auction data analysis utilities."""
from datetime import datetime, timedelta
from typing import List, Dict, Optional

from src.data.models import Auction


class AuctionAnalyzer:
    """Analyzes auction data for statistical insights."""
    
    @staticmethod
    def calculate_final_day_increase(auctions: List[Auction]) -> Dict[str, any]:
        """
        Calculate the price increase from bids in the last 24 hours before the final bid.
        
        Args:
            auctions: List of Auction objects to analyze
            
        Returns:
            Dictionary containing:
            - total_increase: Total price increase across all auctions (float)
            - average_increase: Average increase per auction (float)
            - auction_count: Number of auctions with valid data (int)
            - auction_details: List of dicts with per-auction data
        """
        total_increase = 0.0
        total_percentage = 0.0
        total_final_day_bids = 0
        auction_details = []
        valid_auction_count = 0
        
        for auction in auctions:
            # Skip auctions with no bids or errors
            if not auction.bids or auction.error:
                continue
            
            # Get final bid (last bid chronologically)
            final_bid = auction.bids[-1]
            final_bid_time = final_bid.timestamp
            
            # Calculate cutoff time (24 hours before final bid)
            cutoff_time = final_bid_time - timedelta(hours=24)
            
            # Filter bids in the last 24 hours
            bids_in_last_24h = [
                bid for bid in auction.bids
                if bid.timestamp >= cutoff_time
            ]
            
            # Skip if no bids in last 24h or only one bid (no increase possible)
            if len(bids_in_last_24h) < 2:
                continue
            
            # Calculate price increase: final bid price - first bid price in last 24h
            first_bid_price = bids_in_last_24h[0].price
            final_bid_price = bids_in_last_24h[-1].price
            price_increase = final_bid_price - first_bid_price
            
            # Only count positive increases
            if price_increase > 0 and final_bid_price > 0:
                # Calculate percentage: (increase / final_price) * 100
                percentage = (price_increase / final_bid_price) * 100.0
                
                total_increase += price_increase
                total_percentage += percentage
                total_final_day_bids += len(bids_in_last_24h)
                valid_auction_count += 1
                
                auction_details.append({
                    'title': auction.title or auction.url,
                    'increase': price_increase,
                    'percentage': percentage,
                    'first_bid_price': first_bid_price,
                    'final_bid_price': final_bid_price,
                    'bids_count': len(bids_in_last_24h)
                })
        
        # Calculate averages
        average_increase = total_increase / valid_auction_count if valid_auction_count > 0 else 0.0
        average_percentage = total_percentage / valid_auction_count if valid_auction_count > 0 else 0.0
        average_final_day_bids = total_final_day_bids / valid_auction_count if valid_auction_count > 0 else 0.0
        
        return {
            'total_increase': total_increase,
            'average_increase': average_increase,
            'average_percentage': average_percentage,
            'average_final_day_bids': average_final_day_bids,
            'auction_count': valid_auction_count,
            'auction_details': auction_details
        }
