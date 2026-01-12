# BringATrailer Auction Analyzer

A desktop GUI application that scrapes BringATrailer auction pages, extracts bid data from comment sections, and visualizes bid progression over time with interactive charts.

## Features

- **Multi-URL Support**: Input multiple auction URLs and process them in parallel
- **Bid Extraction**: Automatically extracts bid prices and timestamps from auction comment sections
- **Interactive Charts**: Visualize bid progression over time using Plotly's interactive charts
- **Real-time Progress**: Track scraping progress with status updates and progress bars
- **Error Handling**: Graceful handling of network errors, invalid URLs, and parsing failures

## Requirements

- Python 3.8 or higher
- PyQt6
- Plotly
- BeautifulSoup4
- Requests

## Installation

1. Clone or download this repository

2. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

1. Run the application:
```bash
python src/main.py
```

2. In the URL input panel (left side):
   - Enter BringATrailer auction URLs (one per line)
   - Click "Add URL" to add them to the list
   - Or paste URLs directly and click "Add URL"

3. Click "Scrape Auctions" to start scraping

4. View the results in the chart panel (right side):
   - Each auction appears as a separate line
   - Hover over data points to see details
   - Use the legend to toggle individual auctions
   - Zoom and pan to explore the data

## Project Structure

```
BringATrailerAuctionAnalyzer/
├── src/
│   ├── main.py                 # Application entry point
│   ├── gui/                     # GUI components
│   │   ├── main_window.py      # Main window
│   │   ├── url_input_panel.py  # URL input UI
│   │   └── chart_panel.py      # Chart display
│   ├── scraper/                 # Web scraping
│   │   ├── auction_scraper.py  # Main scraper
│   │   └── bid_parser.py       # Bid extraction
│   ├── data/                    # Data models
│   │   └── models.py           # Auction and Bid classes
│   └── utils/                   # Utilities
│       └── helpers.py          # Helper functions
├── requirements.txt
└── README.md
```

## How It Works

1. **URL Input**: Users provide one or more BringATrailer auction URLs
2. **Parallel Scraping**: The application scrapes multiple auctions simultaneously (up to 5 concurrent requests)
3. **Bid Extraction**: For each auction, the scraper:
   - Fetches the HTML page
   - Locates the comment section
   - Extracts bid prices (e.g., "$12,345")
   - Extracts timestamps (relative like "2 hours ago" or absolute)
   - Converts relative times to absolute datetimes
4. **Chart Generation**: Plotly creates interactive line charts showing bid progression over time
5. **Display**: Each auction appears as a unique colored line on the chart

## Notes

- The scraper includes rate limiting (1.5 second delay between requests) to be respectful to the server
- Bid parsing uses pattern matching to find prices and timestamps in comments
- If timestamps cannot be parsed, the current time is used as a fallback
- The application handles errors gracefully and displays them in the status bar

## License

MIT License - see LICENSE file for details
