"""URL input and management panel."""
from typing import List
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton,
    QLabel, QListWidget, QListWidgetItem, QMessageBox, QSpinBox
)
from PyQt6.QtCore import Qt, pyqtSignal, QThread
from src.utils.helpers import is_valid_url, has_year_in_url
from src.scraper.auction_discoverer import AuctionDiscoverer
from src.scraper.api_discoverer import APIAuctionDiscoverer


class URLInputPanel(QWidget):
    """Panel for inputting and managing auction URLs."""
    
    # Signal emitted when scrape button is clicked
    scrape_requested = pyqtSignal(list)  # List of URLs
    
    def __init__(self, parent=None):
        """Initialize the URL input panel."""
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        
        # Title
        title = QLabel("Auction URLs")
        title.setStyleSheet("font-size: 14px; font-weight: bold;")
        self.layout.addWidget(title)
        
        # URL input area
        self.url_text_edit = QTextEdit()
        self.url_text_edit.setPlaceholderText(
            "Enter one URL per line:\n"
            "https://bringatrailer.com/listing/...\n"
            "https://bringatrailer.com/listing/..."
        )
        self.url_text_edit.textChanged.connect(self._validate_urls)
        # Set maximum height to 25% of typical default height (~80 pixels)
        self.url_text_edit.setMaximumHeight(80)
        self.url_text_edit.setMinimumHeight(60)
        self.layout.addWidget(self.url_text_edit)
        
        # Button layout
        button_layout = QHBoxLayout()
        
        # Add URL button
        self.add_button = QPushButton("Add URL")
        self.add_button.clicked.connect(self._add_url_from_text)
        button_layout.addWidget(self.add_button)
        
        # Remove button
        self.remove_button = QPushButton("Remove Selected")
        self.remove_button.clicked.connect(self._remove_selected)
        button_layout.addWidget(self.remove_button)
        
        # Clear button
        self.clear_button = QPushButton("Clear All")
        self.clear_button.clicked.connect(self._clear_all)
        button_layout.addWidget(self.clear_button)
        
        self.layout.addLayout(button_layout)
        
        # URL list widget
        list_label = QLabel("URL List:")
        self.layout.addWidget(list_label)
        
        self.url_list = QListWidget()
        self.url_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.layout.addWidget(self.url_list)
        
        # Discovery section
        discovery_label = QLabel("Discover Auctions")
        discovery_label.setStyleSheet("font-size: 12px; font-weight: bold; margin-top: 10px;")
        self.layout.addWidget(discovery_label)
        
        discovery_layout = QHBoxLayout()
        discovery_count_label = QLabel("Number of auctions:")
        discovery_layout.addWidget(discovery_count_label)
        
        self.discovery_count_spinbox = QSpinBox()
        self.discovery_count_spinbox.setMinimum(1)
        self.discovery_count_spinbox.setMaximum(500)
        self.discovery_count_spinbox.setValue(50)
        discovery_layout.addWidget(self.discovery_count_spinbox)
        
        self.discover_button = QPushButton("Discover Auctions")
        self.discover_button.setStyleSheet(
            "background-color: #2196F3; color: white; font-weight: bold; padding: 6px;"
        )
        self.discover_button.clicked.connect(self._on_discover_clicked)
        discovery_layout.addWidget(self.discover_button)
        
        discovery_layout.addStretch()
        self.layout.addLayout(discovery_layout)
        
        # Status label
        self.status_label = QLabel("Ready")
        self.status_label.setStyleSheet("color: gray;")
        self.layout.addWidget(self.status_label)
        
        # Scrape button
        self.scrape_button = QPushButton("Scrape Auctions")
        self.scrape_button.setStyleSheet(
            "background-color: #4CAF50; color: white; font-weight: bold; padding: 8px;"
        )
        self.scrape_button.clicked.connect(self._on_scrape_clicked)
        self.layout.addWidget(self.scrape_button)
        
        # Discovery worker
        self.discovery_worker: 'DiscoveryWorker' = None
    
    def _validate_urls(self):
        """Validate URLs in the text edit."""
        text = self.url_text_edit.toPlainText()
        if not text:
            self.status_label.setText("Ready")
            self.status_label.setStyleSheet("color: gray;")
            return
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        valid_count = sum(1 for line in lines if is_valid_url(line) and has_year_in_url(line))
        total_count = len(lines)
        
        if total_count > 0:
            self.status_label.setText(f"{valid_count}/{total_count} valid URLs")
            if valid_count == total_count:
                self.status_label.setStyleSheet("color: green;")
            else:
                self.status_label.setStyleSheet("color: orange;")
        else:
            self.status_label.setText("Ready")
            self.status_label.setStyleSheet("color: gray;")
    
    def _add_url_from_text(self):
        """Add URLs from text edit to the list."""
        text = self.url_text_edit.toPlainText()
        if not text:
            self.status_label.setText("No URLs to add")
            self.status_label.setStyleSheet("color: orange;")
            return
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        added_count = 0
        skipped_no_year = 0
        for line in lines:
            if is_valid_url(line):
                # Only add URLs that contain a year
                if not has_year_in_url(line):
                    skipped_no_year += 1
                    continue
                # Check if already in list
                existing_items = [
                    self.url_list.item(i).text()
                    for i in range(self.url_list.count())
                ]
                if line not in existing_items:
                    self.url_list.addItem(line)
                    added_count += 1
        
        if added_count > 0:
            status_msg = f"Added {added_count} URL(s)"
            if skipped_no_year > 0:
                status_msg += f" ({skipped_no_year} skipped - no year in URL)"
            self.status_label.setText(status_msg)
            self.status_label.setStyleSheet("color: green;")
        else:
            if skipped_no_year > 0:
                self.status_label.setText(f"No URLs added ({skipped_no_year} skipped - no year in URL)")
            else:
                self.status_label.setText("No valid URLs to add")
            self.status_label.setStyleSheet("color: orange;")
    
    def _remove_selected(self):
        """Remove selected URLs from the list."""
        selected_items = self.url_list.selectedItems()
        if not selected_items:
            QMessageBox.information(self, "No Selection", "Please select URLs to remove.")
            return
        
        for item in selected_items:
            row = self.url_list.row(item)
            self.url_list.takeItem(row)
        
        self.status_label.setText(f"Removed {len(selected_items)} URL(s)")
    
    def _clear_all(self):
        """Clear all URLs from the list."""
        if self.url_list.count() == 0:
            return
        
        reply = QMessageBox.question(
            self, "Clear All URLs",
            "Are you sure you want to remove all URLs?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self.url_list.clear()
            self.status_label.setText("All URLs cleared")
    
    def _on_scrape_clicked(self):
        """Handle scrape button click."""
        urls = []
        for i in range(self.url_list.count()):
            item = self.url_list.item(i)
            if item:
                url_text = item.text()
                if url_text and isinstance(url_text, str) and url_text.strip():
                    urls.append(url_text.strip())
        
        if not urls:
            QMessageBox.warning(
                self, "No URLs",
                "Please add at least one URL to scrape."
            )
            return
        
        self.scrape_requested.emit(urls)
    
    def get_urls(self) -> List[str]:
        """
        Get list of all URLs.
        
        Returns:
            List of URL strings
        """
        return [
            self.url_list.item(i).text()
            for i in range(self.url_list.count())
        ]
    
    def set_scraping_state(self, is_scraping: bool):
        """
        Update UI state during scraping.
        
        Args:
            is_scraping: True if scraping is in progress
        """
        self.scrape_button.setEnabled(not is_scraping)
        if is_scraping:
            self.scrape_button.setText("Scraping...")
        else:
            self.scrape_button.setText("Scrape Auctions")
    
    def update_status(self, message: str, color: str = "gray"):
        """
        Update status label.
        
        Args:
            message: Status message
            color: Color for the message
        """
        self.status_label.setText(message)
        self.status_label.setStyleSheet(f"color: {color};")
    
    def _on_discover_clicked(self):
        """Handle discover button click."""
        if self.discovery_worker and self.discovery_worker.isRunning():
            QMessageBox.warning(
                self, "Discovery in Progress",
                "Please wait for the current discovery operation to complete."
            )
            return
        
        max_count = self.discovery_count_spinbox.value()
        
        # Update UI
        self.discover_button.setEnabled(False)
        self.discover_button.setText("Discovering...")
        self.status_label.setText(f"Discovering up to {max_count} auctions...")
        self.status_label.setStyleSheet("color: blue;")
        
        # Create and start discovery worker
        self.discovery_worker = DiscoveryWorker(max_count)
        self.discovery_worker.discovery_complete.connect(self._on_discovery_complete)
        self.discovery_worker.discovery_error.connect(self._on_discovery_error)
        self.discovery_worker.start()
    
    def _on_discovery_complete(self, urls: List[str]):
        """Handle discovery completion."""
        self.discover_button.setEnabled(True)
        self.discover_button.setText("Discover Auctions")
        
        if not urls:
            self.status_label.setText("No auctions discovered")
            self.status_label.setStyleSheet("color: orange;")
            QMessageBox.information(
                self, "No Auctions Found",
                "No auction URLs were discovered. The page may have changed or there may be a connection issue."
            )
            return
        
        # Add discovered URLs to the list (avoiding duplicates)
        existing_urls = {
            self.url_list.item(i).text()
            for i in range(self.url_list.count())
        }
        
        added_count = 0
        skipped_no_year = 0
        for url in urls:
            if url not in existing_urls and is_valid_url(url):
                # Only add URLs that contain a year
                if not has_year_in_url(url):
                    skipped_no_year += 1
                    continue
                self.url_list.addItem(url)
                existing_urls.add(url)
                added_count += 1
        
        if added_count > 0:
            status_msg = f"Discovered and added {added_count} auction URL(s)"
            if skipped_no_year > 0:
                status_msg += f" ({skipped_no_year} skipped - no year in URL)"
            self.status_label.setText(status_msg)
            self.status_label.setStyleSheet("color: green;")
        else:
            if skipped_no_year > 0:
                self.status_label.setText(f"No URLs added ({skipped_no_year} skipped - no year in URL)")
            else:
                self.status_label.setText("All discovered URLs were already in the list")
            self.status_label.setStyleSheet("color: orange;")
    
    def _on_discovery_error(self, error_message: str):
        """Handle discovery error."""
        self.discover_button.setEnabled(True)
        self.discover_button.setText("Discover Auctions")
        self.status_label.setText(f"Discovery error: {error_message}")
        self.status_label.setStyleSheet("color: red;")
        QMessageBox.critical(self, "Discovery Error", error_message)


class DiscoveryWorker(QThread):
    """Worker thread for discovering auctions."""
    
    # Signals
    discovery_complete = pyqtSignal(list)  # List of URLs
    discovery_error = pyqtSignal(str)  # Error message
    
    def __init__(self, max_count: int, use_api: bool = True):
        """
        Initialize the discovery worker.
        
        Args:
            max_count: Maximum number of auctions to discover
            use_api: If True, use API discoverer; otherwise use Selenium-based discoverer
        """
        super().__init__()
        self.max_count = max_count
        self.use_api = use_api
        if use_api:
            self.discoverer = APIAuctionDiscoverer()
        else:
            self.discoverer = AuctionDiscoverer()
    
    def run(self):
        """Run the discovery process."""
        try:
            urls = self.discoverer.discover_auctions(max_count=self.max_count)
            self.discovery_complete.emit(urls)
        except Exception as e:
            error_msg = f"Failed to discover auctions: {str(e)}"
            self.discovery_error.emit(error_msg)
        finally:
            self.discoverer.close()