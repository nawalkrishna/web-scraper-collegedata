"""
AICTE Dashboard Scraper with Selenium
Automated scraper for AICTE facilities dashboard to fetch engineering college lists
"""

import time
import logging
from typing import List, Dict, Optional
import pandas as pd

# Make Selenium optional
try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait, Select
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import TimeoutException, NoSuchElementException
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("Selenium not available - automated scraping disabled")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AICTEDashboardScraper:
    """Scraper for AICTE facilities dashboard"""

    def __init__(self, headless: bool = True):
        """Initialize Selenium WebDriver"""
        self.headless = headless
        self.driver = None
        self.wait_timeout = 20

    def setup_driver(self):
        """Setup Chrome WebDriver with options"""
        if not SELENIUM_AVAILABLE:
            raise ImportError("Selenium is not installed. Install with: pip install selenium")

        options = webdriver.ChromeOptions()

        if self.headless:
            options.add_argument('--headless')

        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

        self.driver = webdriver.Chrome(options=options)
        self.driver.maximize_window()

    def close_driver(self):
        """Close the WebDriver"""
        if self.driver:
            self.driver.quit()

    def scrape_aicte_colleges(self, state: str, academic_year: str = "2025-2026") -> List[Dict]:
        """
        Scrape AICTE facilities dashboard for engineering colleges

        Args:
            state: State name (Karnataka/Punjab/Haryana)
            academic_year: Academic year (default: 2025-2026)

        Returns:
            List of college dictionaries
        """
        colleges = []

        try:
            if not self.driver:
                self.setup_driver()

            logger.info(f"Navigating to AICTE dashboard for {state}")

            # Navigate to AICTE dashboard
            url = "https://facilities.aicte-india.org/dashboard/pages/angulardashboard.php"
            self.driver.get(url)

            # Wait for page to load
            wait = WebDriverWait(self.driver, self.wait_timeout)

            # Wait for the main container to load
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            time.sleep(3)  # Additional wait for Angular app to initialize

            # Try to find and interact with filters
            # NOTE: This is a template - actual selectors need to be identified
            # by inspecting the AICTE dashboard in browser dev tools

            try:
                # Example: Select academic year dropdown
                # Replace with actual selector from inspection
                year_dropdown = wait.until(
                    EC.presence_of_element_located((By.ID, "academicYear"))
                )
                Select(year_dropdown).select_by_visible_text(academic_year)
                time.sleep(2)

            except (TimeoutException, NoSuchElementException):
                logger.warning("Could not find academic year dropdown")

            try:
                # Example: Select state dropdown
                # Replace with actual selector
                state_dropdown = wait.until(
                    EC.presence_of_element_located((By.ID, "state"))
                )
                Select(state_dropdown).select_by_visible_text(state)
                time.sleep(2)

            except (TimeoutException, NoSuchElementException):
                logger.warning("Could not find state dropdown")

            # Try to find and click search/submit button
            try:
                search_button = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Search') or contains(text(), 'Submit')]"))
                )
                search_button.click()
                time.sleep(5)  # Wait for results to load

            except (TimeoutException, NoSuchElementException):
                logger.warning("Could not find search button")

            # Extract results from table
            # This is a template - adjust based on actual table structure
            try:
                # Wait for results table
                table = wait.until(
                    EC.presence_of_element_located((By.TAG_NAME, "table"))
                )

                # Extract table data
                rows = table.find_elements(By.TAG_NAME, "tr")

                for row in rows[1:]:  # Skip header row
                    cells = row.find_elements(By.TAG_NAME, "td")

                    if len(cells) >= 3:  # Adjust based on table structure
                        college_data = {
                            'College_Name': cells[0].text.strip(),
                            'City': cells[1].text.strip(),
                            'Website': cells[2].text.strip() if len(cells) > 2 else 'N/A'
                        }
                        colleges.append(college_data)

            except (TimeoutException, NoSuchElementException) as e:
                logger.error(f"Could not extract table data: {e}")

        except Exception as e:
            logger.error(f"Error scraping AICTE dashboard: {e}")

        return colleges

    def save_raw_data(self, colleges: List[Dict], state: str, output_dir: str = '.'):
        """Save raw college data to CSV"""
        if not colleges:
            logger.warning(f"No data to save for {state}")
            return

        df = pd.DataFrame(colleges)
        filename = f"{output_dir}/{state}_AICTE_Raw_Data.csv"
        df.to_csv(filename, index=False, encoding='utf-8')
        logger.info(f"Saved {len(colleges)} colleges to {filename}")


class ManualAICTEDataCollector:
    """
    Manual data collection assistant for AICTE

    Use this when automated scraping is not feasible due to:
    - Complex JavaScript rendering
    - CAPTCHA protection
    - Dynamic page elements
    """

    @staticmethod
    def generate_instructions(state: str) -> str:
        """Generate manual data collection instructions"""
        instructions = f"""
        MANUAL DATA COLLECTION INSTRUCTIONS FOR {state.upper()}
        ============================================================

        1. Visit: https://facilities.aicte-india.org/dashboard/pages/angulardashboard.php

        2. Apply Filters:
           - Academic Year: 2025-2026
           - State/UT: {state}
           - Program: Engineering & Technology
           - Level: Under Graduate

        3. Click "Search" or "Submit"

        4. Export/Copy the results table containing:
           - Institute Name
           - City/District
           - Website URL

        5. Save as CSV with columns: College_Name,City,Website

        6. Place the CSV file in: {state}_AICTE_Manual_Data.csv

        7. Run: python scraper.py --manual --state {state}

        ============================================================
        """
        return instructions

    @staticmethod
    def load_manual_data(state: str, filepath: str) -> List[Dict]:
        """Load manually collected data from CSV"""
        try:
            df = pd.read_csv(filepath)

            # Validate required columns
            required_columns = {'College_Name', 'City', 'Website'}
            if not required_columns.issubset(df.columns):
                raise ValueError(f"CSV must contain columns: {required_columns}")

            colleges = df.to_dict('records')
            logger.info(f"Loaded {len(colleges)} colleges from {filepath}")
            return colleges

        except Exception as e:
            logger.error(f"Error loading manual data: {e}")
            return []


def main():
    """Test AICTE scraper"""

    # Option 1: Automated scraping with Selenium
    print("\n" + "=" * 70)
    print("OPTION 1: AUTOMATED SCRAPING (REQUIRES SELENIUM & CHROMEDRIVER)")
    print("=" * 70)

    scraper = AICTEDashboardScraper(headless=False)  # Set to True for headless mode

    try:
        states = ['Karnataka', 'Punjab', 'Haryana']

        for state in states:
            logger.info(f"\nAttempting automated scrape for {state}...")

            colleges = scraper.scrape_aicte_colleges(state)

            if colleges:
                scraper.save_raw_data(colleges, state)
                logger.info(f"Successfully scraped {len(colleges)} colleges")
            else:
                logger.warning(f"No data collected for {state}")
                logger.info("Consider using manual data collection method")

            time.sleep(5)  # Rate limiting between states

    finally:
        scraper.close_driver()

    # Option 2: Manual data collection
    print("\n" + "=" * 70)
    print("OPTION 2: MANUAL DATA COLLECTION")
    print("=" * 70)

    collector = ManualAICTEDataCollector()

    for state in ['Karnataka', 'Punjab', 'Haryana']:
        print(collector.generate_instructions(state))


if __name__ == "__main__":
    main()
