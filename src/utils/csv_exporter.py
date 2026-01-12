"""CSV export utility for auction data."""
import csv
import os
import re
from typing import Optional
from pathlib import Path

from src.data.models import Auction


class CSVExporter:
    """Exports auction data to CSV files."""
    
    @staticmethod
    def _sanitize_filename(filename: str, max_length: int = 100) -> str:
        """
        Sanitize a string to be used as a filename.
        
        Args:
            filename: Original filename string
            max_length: Maximum length for the filename
            
        Returns:
            Sanitized filename string
        """
        if not filename:
            return "untitled"
        
        # Remove or replace invalid filename characters
        # Windows invalid chars: < > : " / \ | ? *
        invalid_chars = r'[<>:"/\\|?*]'
        sanitized = re.sub(invalid_chars, '_', filename)
        
        # Remove leading/trailing spaces and dots
        sanitized = sanitized.strip(' .')
        
        # Replace multiple spaces/underscores with single underscore
        sanitized = re.sub(r'[\s_]+', '_', sanitized)
        
        # Limit length
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length]
        
        # Ensure it's not empty
        if not sanitized:
            sanitized = "untitled"
        
        return sanitized
    
    @staticmethod
    def _generate_filename(auction: Auction, output_dir: str, index: int = 0) -> str:
        """
        Generate a unique filename for an auction CSV file.
        
        Args:
            auction: Auction object
            output_dir: Output directory path
            index: Index for handling duplicates (0 for first attempt)
            
        Returns:
            Full file path for the CSV file
        """
        # Try to use title first
        if auction.title and auction.title.strip():
            base_name = CSVExporter._sanitize_filename(auction.title)
        else:
            # Fallback to URL-based name
            url_parts = auction.url.split('/')
            url_slug = url_parts[-1] if url_parts else "auction"
            base_name = CSVExporter._sanitize_filename(url_slug)
        
        # Add index suffix if needed for duplicates
        if index > 0:
            base_name = f"{base_name}_{index}"
        
        filename = f"{base_name}.csv"
        filepath = os.path.join(output_dir, filename)
        
        # Check if file exists, if so, try with incremented index
        if os.path.exists(filepath) and index == 0:
            return CSVExporter._generate_filename(auction, output_dir, index=1)
        elif os.path.exists(filepath):
            # Keep incrementing until we find a unique name
            return CSVExporter._generate_filename(auction, output_dir, index=index + 1)
        
        return filepath
    
    @staticmethod
    def export_auction_to_csv(auction: Auction, output_dir: str) -> Optional[str]:
        """
        Export a single auction to a CSV file.
        
        Args:
            auction: Auction object to export
            output_dir: Directory where the CSV file should be saved
            
        Returns:
            Path to the created CSV file, or None if export failed
        """
        try:
            # Ensure output directory exists
            os.makedirs(output_dir, exist_ok=True)
            
            # Generate filename
            filepath = CSVExporter._generate_filename(auction, output_dir)
            
            # Write CSV file
            with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                
                # Write header
                writer.writerow(['Bid Number', 'Price', 'Timestamp', 'Comment ID'])
                
                # Write bid data
                for bid_num, bid in enumerate(auction.bids, start=1):
                    # Format price as currency
                    price_str = f"${bid.price:,.2f}"
                    
                    # Format timestamp as ISO format
                    timestamp_str = bid.timestamp.isoformat()
                    
                    # Comment ID (empty if not available)
                    comment_id = bid.comment_id or ""
                    
                    writer.writerow([bid_num, price_str, timestamp_str, comment_id])
            
            return filepath
            
        except Exception as e:
            print(f"[ERROR] Failed to export auction to CSV: {e}")
            return None
