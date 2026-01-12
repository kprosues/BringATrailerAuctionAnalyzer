"""Chart display panel using Plotly."""
from typing import List, Optional
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QHBoxLayout, QMessageBox, QFileDialog, QLabel
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtCore import Qt, QUrl
import plotly.graph_objects as go
import tempfile
import os

from src.data.models import Auction
from src.utils.csv_exporter import CSVExporter
from src.utils.auction_analyzer import AuctionAnalyzer


class ChartPanel(QWidget):
    """Panel for displaying Plotly charts."""
    
    def __init__(self, parent=None):
        """Initialize the chart panel."""
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(2)
        
        # Button layout for export functionality
        button_layout = QHBoxLayout()
        button_layout.setContentsMargins(5, 5, 5, 5)
        button_layout.setSpacing(5)
        
        # Export to CSV button
        self.export_button = QPushButton("Export to CSV")
        self.export_button.setStyleSheet(
            "background-color: #2196F3; color: white; font-weight: bold; padding: 6px 12px;"
        )
        self.export_button.clicked.connect(self.export_all_to_csv)
        button_layout.addWidget(self.export_button)
        button_layout.addStretch()
        
        self.layout.addLayout(button_layout)
        
        # Analysis display widget - compact layout
        analysis_label = QLabel("Final Day Analysis (Last 24 Hours)")
        analysis_label.setStyleSheet("font-size: 9px; font-weight: bold; margin: 0px; padding: 0px;")
        self.layout.addWidget(analysis_label)
        
        self.analysis_display = QLabel("No data available")
        self.analysis_display.setStyleSheet(
            "background-color: #f5f5f5; padding: 2px; border: 1px solid #ddd; border-radius: 4px; font-size: 10px; margin: 0px;"
        )
        self.analysis_display.setWordWrap(True)
        self.analysis_display.setMinimumHeight(60)
        self.layout.addWidget(self.analysis_display)
        
        # Web view for displaying Plotly chart - give it stretch factor to expand
        self.web_view = QWebEngineView()
        self.layout.addWidget(self.web_view, stretch=1)
        
        # Store auctions for chart updates
        self.auctions: List[Auction] = []
        
        # Track current HTML file for cleanup
        self.current_html_file: Optional[str] = None
        
        # Display empty chart initially
        self.update_chart()
    
    def add_auction(self, auction: Auction):
        """
        Add an auction to the chart.
        
        Args:
            auction: Auction object with bids
        """
        # Check if auction with same URL already exists
        normalized_url = self._normalize_url(auction.url)
        existing_urls = {self._normalize_url(a.url) for a in self.auctions}
        
        if normalized_url not in existing_urls:
            self.auctions.append(auction)
        self.update_chart()
        self.update_analysis_display()
    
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
    
    def clear_auctions(self):
        """Clear all auctions from the chart."""
        self.auctions.clear()
        self.update_chart()
        self.update_analysis_display()
    
    def update_chart(self):
        """Update the chart with current auction data."""
        fig = self._create_figure()
        
        # Clean up previous HTML file
        if self.current_html_file and os.path.exists(self.current_html_file):
            try:
                os.unlink(self.current_html_file)
            except OSError:
                pass  # Ignore cleanup errors
        
        # Save to temporary HTML file and display
        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False) as f:
            html_file = f.name
            fig.write_html(html_file, config={'displayModeBar': True})
            self.current_html_file = html_file
        
        # Load HTML file in web view
        file_url = QUrl.fromLocalFile(html_file)
        self.web_view.setUrl(file_url)
    
    def _create_figure(self) -> go.Figure:
        """
        Create Plotly figure from auction data.
        
        Returns:
            Plotly Figure object
        """
        fig = go.Figure()
        
        if not self.auctions:
            # Empty chart
            fig.add_annotation(
                text="No auction data to display.<br>Add URLs and click 'Scrape' to begin.",
                xref="paper", yref="paper",
                x=0.5, y=0.5,
                showarrow=False,
                font=dict(size=16, color="gray")
            )
            fig.update_layout(
                xaxis=dict(title="Time"),
                yaxis=dict(title="Bid Price ($)"),
                template="plotly_white"
            )
            return fig
        
        # Color palette for different auctions
        colors = [
            '#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd',
            '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf'
        ]
        
        # Add a line for each auction
        for idx, auction in enumerate(self.auctions):
            if not auction.has_bids:
                continue
            
            color = colors[idx % len(colors)]
            
            # Extract bid data
            times = [bid.timestamp for bid in auction.bids]
            prices = [bid.price for bid in auction.bids]
            
            # Create line trace
            fig.add_trace(go.Scatter(
                x=times,
                y=prices,
                mode='lines+markers',
                name=auction.title[:50] if auction.title else f"Auction {idx + 1}",
                line=dict(color=color, width=2),
                marker=dict(size=6, color=color),
                hovertemplate=(
                    '<b>%{fullData.name}</b><br>' +
                    'Time: %{x}<br>' +
                    'Bid: $%{y:,.0f}<br>' +
                    '<extra></extra>'
                ),
                showlegend=True
            ))
        
        # Update layout
        fig.update_layout(
            title=dict(
                text="Auction Bids Over Time",
                x=0.5,
                font=dict(size=20)
            ),
            xaxis=dict(
                title="Time",
                type="date",
                showgrid=True,
                gridcolor="lightgray"
            ),
            yaxis=dict(
                title="Bid Price ($)",
                tickformat="$,.0f",
                showgrid=True,
                gridcolor="lightgray",
                rangemode="tozero"
            ),
            hovermode='closest',
            template="plotly_white",
            legend=dict(
                orientation="v",
                yanchor="top",
                y=1,
                xanchor="left",
                x=1.02
            ),
            margin=dict(l=80, r=150, t=60, b=60)
        )
        
        return fig
    
    def export_all_to_csv(self):
        """Export all auctions to CSV files."""
        if not self.auctions:
            QMessageBox.information(
                self, "No Data",
                "No auction data to export. Please scrape some auctions first."
            )
            return
        
        # Filter out auctions with errors or no bids
        valid_auctions = [a for a in self.auctions if not a.error and a.has_bids]
        
        if not valid_auctions:
            QMessageBox.warning(
                self, "No Valid Data",
                "No auctions with bid data to export."
            )
            return
        
        # Open directory selection dialog
        output_dir = QFileDialog.getExistingDirectory(
            self,
            "Select Directory to Save CSV Files",
            "",
            QFileDialog.Option.ShowDirsOnly | QFileDialog.Option.DontResolveSymlinks
        )
        
        if not output_dir:
            # User cancelled
            return
        
        # Export each auction
        exported_count = 0
        failed_count = 0
        
        for auction in valid_auctions:
            filepath = CSVExporter.export_auction_to_csv(auction, output_dir)
            if filepath:
                exported_count += 1
            else:
                failed_count += 1
        
        # Show result message
        if exported_count > 0:
            message = f"Successfully exported {exported_count} auction(s) to CSV files."
            if failed_count > 0:
                message += f"\n{failed_count} auction(s) failed to export."
            QMessageBox.information(self, "Export Complete", message)
        else:
            QMessageBox.warning(
                self, "Export Failed",
                "Failed to export any auctions. Please check the output directory permissions."
            )
    
    def update_analysis_display(self):
        """Update the analysis display with final day price increase data."""
        if not self.auctions:
            self.analysis_display.setText("No data available")
            return
        
        # Calculate analysis
        analysis = AuctionAnalyzer.calculate_final_day_increase(self.auctions)
        
        if analysis['auction_count'] == 0:
            self.analysis_display.setText("No auctions with sufficient bid data in final 24 hours")
            return
        
        # Format the display
        total_increase_str = f"${analysis['total_increase']:,.2f}"
        average_increase_str = f"${analysis['average_increase']:,.2f}"
        average_percentage_str = f"{analysis['average_percentage']:.2f}%"
        average_bids_str = f"{analysis['average_final_day_bids']:.1f}"
        
        display_text = (
            f"<b>Total Price Increase:</b> {total_increase_str}<br>"
            f"<b>Average Increase per Auction:</b> {average_increase_str} ({average_percentage_str} of final price)<br>"
            f"<b>Average Bids in Final Day:</b> {average_bids_str}<br>"
            f"<b>Auctions Analyzed:</b> {analysis['auction_count']} auction(s)"
        )
        
        self.analysis_display.setText(display_text)