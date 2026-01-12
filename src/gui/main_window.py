"""Main application window."""
import sys
from typing import List
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QSplitter, QStatusBar,
    QMessageBox, QProgressBar, QLabel, QPushButton
)
from PyQt6.QtCore import QThread, pyqtSignal, Qt

from src.gui.url_input_panel import URLInputPanel
from src.gui.chart_panel import ChartPanel
from src.scraper.auction_scraper import AuctionScraper
from src.data.models import Auction


class ScrapingWorker(QThread):
    """Worker thread for scraping auctions."""
    
    # Signals
    auction_complete = pyqtSignal(object)  # Auction object
    progress_update = pyqtSignal(str)  # Status message
    finished = pyqtSignal()
    error = pyqtSignal(str)  # Error message
    
    def __init__(self, urls: List[str], max_workers: int = 1):
        """
        Initialize the scraping worker.
        
        Args:
            urls: List of URLs to scrape
            max_workers: Maximum number of concurrent workers (default: 1 for sequential processing)
        """
        super().__init__()
        self.urls = urls
        self.max_workers = max_workers
        self.scraper = AuctionScraper()
        self._should_stop = False
        self._executor = None
    
    def _normalize_url(self, url: str) -> str:
        """
        Normalize URL to ensure consistent comparison.
        
        Args:
            url: URL string to normalize
            
        Returns:
            Normalized URL string
        """
        if not url or not isinstance(url, str):
            return ""
        
        url = url.strip()
        # Remove trailing slash
        url = url.rstrip('/')
        # Remove fragments and query params for comparison
        url = url.split('#')[0].split('?')[0]
        return url.lower()
    
    def run(self):
        """Run the scraping process."""
        try:
            # Filter out None or invalid URLs and normalize them
            valid_urls = [
                url for url in self.urls 
                if url and isinstance(url, str) and url.strip()
            ]
            
            if not valid_urls:
                self.error.emit("No valid URLs to scrape")
                self.finished.emit()
                return
            
            # Deduplicate URLs by normalizing and using a set
            seen_urls = set()
            unique_urls = []
            for url in valid_urls:
                normalized = self._normalize_url(url)
                if normalized and normalized not in seen_urls:
                    seen_urls.add(normalized)
                    unique_urls.append(url)  # Keep original URL for scraping
            
            if not unique_urls:
                self.error.emit("No unique URLs to scrape")
                self.finished.emit()
                return
            
            # Process URLs sequentially (one at a time)
            completed = 0
            total = len(unique_urls)
            
            for url in unique_urls:
                # Check if we should stop
                if self._should_stop or self.isInterruptionRequested():
                    break
                
                completed += 1
                
                try:
                    # Scrape auction one at a time
                    auction = self.scraper.scrape_auction(url)
                    if not self._should_stop:
                        self.auction_complete.emit(auction)
                        self.progress_update.emit(
                            f"Completed {completed}/{total}: {auction.title or url}"
                        )
                except Exception as e:
                    if not self._should_stop:
                        error_msg = f"Error scraping {url}: {str(e)}"
                        self.error.emit(error_msg)
                        # Create error auction
                        error_auction = Auction(url=url, error=str(e))
                        self.auction_complete.emit(error_auction)
            
            self._executor = None
            self.finished.emit()
        except Exception as e:
            self._executor = None
            self.error.emit(f"Scraping failed: {str(e)}")
            self.finished.emit()
    
    def request_stop(self):
        """Request the worker to stop."""
        self._should_stop = True
        self.requestInterruption()


class MainWindow(QMainWindow):
    """Main application window."""
    
    def __init__(self):
        """Initialize the main window."""
        super().__init__()
        self.setWindowTitle("BringATrailer Auction Analyzer")
        self.setGeometry(100, 100, 1400, 800)
        
        # Central widget with splitter
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        layout = QHBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Create splitter
        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter)
        
        # URL input panel (left)
        self.url_panel = URLInputPanel()
        self.url_panel.scrape_requested.connect(self._on_scrape_requested)
        splitter.addWidget(self.url_panel)
        
        # Chart panel (right)
        self.chart_panel = ChartPanel()
        splitter.addWidget(self.chart_panel)
        
        # Set splitter proportions (30% left, 70% right)
        splitter.setSizes([400, 1000])
        
        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")
        
        # Progress bar (hidden initially)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.status_bar.addPermanentWidget(self.progress_bar)
        
        # Page load time metrics labels
        self.avg_load_time_label = QLabel("Avg: --")
        self.avg_load_time_label.setStyleSheet("color: gray; padding: 0 5px;")
        self.status_bar.addPermanentWidget(self.avg_load_time_label)
        
        self.max_load_time_label = QLabel("Max: --")
        self.max_load_time_label.setStyleSheet("color: gray; padding: 0 5px;")
        self.status_bar.addPermanentWidget(self.max_load_time_label)
        
        # Stop button (hidden initially)
        self.stop_button = QPushButton("Stop")
        self.stop_button.setStyleSheet(
            "background-color: #f44336; color: white; font-weight: bold; padding: 4px 12px;"
        )
        self.stop_button.setVisible(False)
        self.stop_button.clicked.connect(self._on_stop_clicked)
        self.status_bar.addPermanentWidget(self.stop_button)
        
        # Reset button
        self.reset_button = QPushButton("Reset")
        self.reset_button.setStyleSheet(
            "background-color: #ff9800; color: white; font-weight: bold; padding: 4px 12px;"
        )
        self.reset_button.clicked.connect(self._on_reset_clicked)
        self.status_bar.addPermanentWidget(self.reset_button)
        
        # Track page load times
        self.page_load_times: List[float] = []
        
        # Scraping worker
        self.scraping_worker: ScrapingWorker = None
        self._is_stopping = False
    
    def _on_scrape_requested(self, urls: List[str]):
        """Handle scrape request from URL panel."""
        if self.scraping_worker and self.scraping_worker.isRunning():
            QMessageBox.warning(
                self, "Already Scraping",
                "Please wait for the current scraping operation to complete."
            )
            return
        
        # Clear previous chart
        self.chart_panel.clear_auctions()
        
        # Reset page load time metrics
        self.page_load_times.clear()
        self._update_load_time_metrics()
        
        # Deduplicate URLs before displaying count
        normalized_urls = set()
        unique_count = 0
        for url in urls:
            normalized = url.strip().rstrip('/').split('#')[0].split('?')[0].lower()
            if normalized and normalized not in normalized_urls:
                normalized_urls.add(normalized)
                unique_count += 1
        
        # Update UI
        self.url_panel.set_scraping_state(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(unique_count)
        self.progress_bar.setValue(0)
        self.stop_button.setVisible(True)
        self._is_stopping = False
        
        if unique_count < len(urls):
            self.status_bar.showMessage(
                f"Scraping {unique_count} unique auction(s) (removed {len(urls) - unique_count} duplicate(s))..."
            )
        else:
            self.status_bar.showMessage(f"Scraping {unique_count} auction(s)...")
        
        # Create and start worker (sequential processing, one at a time)
        self.scraping_worker = ScrapingWorker(urls, max_workers=1)
        self.scraping_worker.auction_complete.connect(self._on_auction_complete)
        self.scraping_worker.progress_update.connect(self._on_progress_update)
        self.scraping_worker.finished.connect(self._on_scraping_finished)
        self.scraping_worker.error.connect(self._on_scraping_error)
        self.scraping_worker.start()
    
    def _on_auction_complete(self, auction: Auction):
        """Handle completed auction."""
        # Don't process if we're stopping
        if self._is_stopping:
            return
            
        if auction.error:
            self.status_bar.showMessage(
                f"Error: {auction.title or auction.url} - {auction.error}",
                5000
            )
        else:
            self.chart_panel.add_auction(auction)
            bid_count = auction.bid_count
            
            # Track page load time if available
            if auction.page_load_time > 0:
                self.page_load_times.append(auction.page_load_time)
                self._update_load_time_metrics()
            
            self.status_bar.showMessage(
                f"Scraped: {auction.title or auction.url} ({bid_count} bids)",
                3000
            )
        
        # Update progress
        self.progress_bar.setValue(self.progress_bar.value() + 1)
    
    def _on_progress_update(self, message: str):
        """Handle progress update."""
        self.status_bar.showMessage(message)
    
    def _on_scraping_finished(self):
        """Handle scraping completion."""
        self.url_panel.set_scraping_state(False)
        self.progress_bar.setVisible(False)
        self.stop_button.setVisible(False)
        
        if self._is_stopping:
            self.status_bar.showMessage("Scraping stopped by user", 5000)
            self._is_stopping = False
        else:
            total_auctions = len(self.chart_panel.auctions)
            total_bids = sum(a.bid_count for a in self.chart_panel.auctions)
            
            self.status_bar.showMessage(
                f"Scraping complete: {total_auctions} auction(s), {total_bids} total bids",
                5000
            )
            
            if total_auctions == 0:
                QMessageBox.warning(
                    self, "No Data",
                    "No auction data was successfully scraped. Please check the URLs and try again."
                )
    
    def _on_scraping_error(self, error_message: str):
        """Handle scraping error."""
        self.status_bar.showMessage(f"Error: {error_message}", 5000)
        QMessageBox.critical(self, "Scraping Error", error_message)
    
    def _update_load_time_metrics(self):
        """Update the page load time metrics display."""
        if not self.page_load_times:
            self.avg_load_time_label.setText("Avg: --")
            self.max_load_time_label.setText("Max: --")
            return
        
        avg_time = sum(self.page_load_times) / len(self.page_load_times)
        max_time = max(self.page_load_times)
        
        self.avg_load_time_label.setText(f"Avg: {avg_time:.2f}s")
        self.max_load_time_label.setText(f"Max: {max_time:.2f}s")
    
    def _on_stop_clicked(self):
        """Handle stop button click."""
        if self.scraping_worker and self.scraping_worker.isRunning():
            reply = QMessageBox.question(
                self, "Stop Scraping",
                "Are you sure you want to stop the current scraping operation?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                self._is_stopping = True
                self.stop_button.setEnabled(False)
                self.stop_button.setText("Stopping...")
                self.status_bar.showMessage("Stopping scraping operation...")
                
                # Request worker to stop gracefully
                if self.scraping_worker:
                    self.scraping_worker.request_stop()
                    self.scraping_worker.wait(3000)  # Wait up to 3 seconds
                    
                    # Force terminate if still running
                    if self.scraping_worker.isRunning():
                        self.scraping_worker.terminate()
                        self.scraping_worker.wait()
                    
                    # Clean up scraper
                    if self.scraping_worker.scraper:
                        try:
                            self.scraping_worker.scraper.close()
                        except Exception:
                            pass
                
                # Update UI
                self.url_panel.set_scraping_state(False)
                self.progress_bar.setVisible(False)
                self.stop_button.setVisible(False)
                self.stop_button.setEnabled(True)
                self.stop_button.setText("Stop")
                self.status_bar.showMessage("Scraping stopped", 3000)
                self._is_stopping = False
    
    def _on_reset_clicked(self):
        """Handle reset button click."""
        # Check if scraping is in progress
        if self.scraping_worker and self.scraping_worker.isRunning():
            reply = QMessageBox.question(
                self, "Reset During Scraping",
                "Scraping is in progress. Do you want to stop and reset?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                # Stop scraping first
                self._is_stopping = True
                if self.scraping_worker:
                    self.scraping_worker.request_stop()
                    self.scraping_worker.wait(3000)
                    
                    if self.scraping_worker.isRunning():
                        self.scraping_worker.terminate()
                        self.scraping_worker.wait()
                    
                    if self.scraping_worker.scraper:
                        try:
                            self.scraping_worker.scraper.close()
                        except Exception:
                            pass
            else:
                return
        
        # Reset everything
        self.chart_panel.clear_auctions()
        self.page_load_times.clear()
        self._update_load_time_metrics()
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        self.stop_button.setVisible(False)
        self.url_panel.set_scraping_state(False)
        self.status_bar.showMessage("Reset complete", 2000)
    
    def closeEvent(self, event):
        """Handle window close event."""
        if self.scraping_worker and self.scraping_worker.isRunning():
            reply = QMessageBox.question(
                self, "Scraping in Progress",
                "Scraping is still in progress. Do you want to quit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                self.scraping_worker.terminate()
                self.scraping_worker.wait()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()
