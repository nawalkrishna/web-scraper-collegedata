"""
Automated Web Scraper for Engineering College Contact Data
Collects data from AICTE-approved engineering colleges in Karnataka, Punjab, and Haryana
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
import time
from urllib.parse import urljoin, urlparse
from typing import List, Dict, Optional, Set
import logging
import urllib3

# Disable SSL warnings when verification is bypassed
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AICTECollegeScraper:
    """Scraper for AICTE-approved engineering colleges"""

    def __init__(self, verify_ssl: bool = True):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        self.timeout = 15
        self.retry_count = 3
        self.delay = 2  # seconds between requests
        self.verify_ssl = verify_ssl  # SSL certificate verification

        # Email validation patterns
        self.email_pattern = re.compile(
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        )
        self.invalid_domains = {
            'gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com',
            'rediffmail.com', 'ymail.com', 'live.com', 'msn.com'
        }

        # Phone number patterns for Indian numbers
        self.phone_patterns = [
            re.compile(r'\+91[\s-]?\d{10}'),  # +91 followed by 10 digits
            re.compile(r'\+91[\s-]?\d{5}[\s-]?\d{5}'),  # +91 with space/dash
            re.compile(r'0\d{2,4}[\s-]?\d{6,8}'),  # Landline: 0 + STD + number
            re.compile(r'\b[6-9]\d{9}\b'),  # 10-digit mobile starting with 6-9
        ]

        # College list cache
        self.colleges_cache: Dict[str, List[Dict]] = {}

    def fetch_with_retry(self, url: str) -> Optional[requests.Response]:
        """Fetch URL with retry logic and SSL error handling"""
        for attempt in range(self.retry_count):
            try:
                # First attempt with SSL verification as configured
                response = self.session.get(url, timeout=self.timeout, verify=self.verify_ssl)
                response.raise_for_status()
                return response
            except requests.exceptions.SSLError as e:
                logger.warning(f"SSL error on attempt {attempt + 1} for {url}")
                if self.verify_ssl and attempt == 0:
                    # Try once without SSL verification on first SSL error
                    try:
                        logger.info(f"Retrying {url} without SSL verification")
                        response = self.session.get(url, timeout=self.timeout, verify=False)
                        response.raise_for_status()
                        return response
                    except requests.RequestException as retry_e:
                        logger.warning(f"Retry without SSL failed: {retry_e}")
                if attempt < self.retry_count - 1:
                    time.sleep(self.delay * (attempt + 1))
            except requests.RequestException as e:
                logger.warning(f"Attempt {attempt + 1} failed for {url}: {e}")
                if attempt < self.retry_count - 1:
                    time.sleep(self.delay * (attempt + 1))
        return None

    def get_aicte_colleges(self, state: str) -> List[Dict]:
        """
        Fetch AICTE-approved engineering colleges for a state

        Note: Since AICTE doesn't provide a direct API, this method provides
        a manual data entry template. In production, you would:
        1. Scrape the AICTE facilities dashboard
        2. Use Selenium for JS-heavy pages
        3. Or manually download and parse the official PDF/Excel lists
        """
        logger.info(f"Fetching AICTE colleges for {state}")

        # This is a placeholder structure - in production, implement actual scraping
        # For now, we'll demonstrate with the structure needed

        # IMPLEMENTATION OPTIONS:
        # Option 1: Scrape AICTE facilities dashboard with Selenium
        # Option 2: Parse official AICTE Excel/PDF downloads
        # Option 3: Use manual data entry from official sources

        colleges = []

        # Example structure - replace with actual scraping logic
        logger.warning(f"Manual data collection required for {state}")
        logger.info("Visit: https://facilities.aicte-india.org/dashboard/pages/angulardashboard.php")
        logger.info(f"Filter by: State={state}, Program=Engineering & Technology, Level=UG")

        return colleges

    def extract_emails_from_text(self, text: str, website_domain: str = "") -> Set[str]:
        """Extract valid official emails from text"""
        if not text:
            return set()

        emails = set(self.email_pattern.findall(text.lower()))
        valid_emails = set()

        for email in emails:
            domain = email.split('@')[1]

            # Reject personal email domains
            if domain in self.invalid_domains:
                continue

            # Prefer emails matching website domain
            if website_domain and domain in website_domain:
                valid_emails.add(email)
            elif not website_domain:
                valid_emails.add(email)

        # If no domain-matched emails, accept other institutional emails
        if not valid_emails:
            for email in emails:
                domain = email.split('@')[1]
                if domain not in self.invalid_domains:
                    # Prefer general/admission emails
                    local_part = email.split('@')[0]
                    if any(keyword in local_part for keyword in ['info', 'admission', 'contact', 'admin']):
                        valid_emails.add(email)
                        break

        return valid_emails

    def extract_phone_numbers_from_text(self, text: str) -> Set[str]:
        """Extract valid Indian phone numbers from text"""
        if not text:
            return set()

        phones = set()

        for pattern in self.phone_patterns:
            matches = pattern.findall(text)
            phones.update(matches)

        return phones

    def normalize_phone_number(self, phone: str) -> str:
        """Normalize phone number to consistent format"""
        # Remove all spaces, dashes, parentheses
        phone = re.sub(r'[\s\-\(\)]', '', phone)

        # Ensure +91 prefix
        if phone.startswith('+91'):
            phone = phone[3:]  # Remove +91, we'll add it back
        elif phone.startswith('91') and len(phone) == 12:
            phone = phone[2:]  # Remove 91 prefix
        elif phone.startswith('0'):
            # Landline with STD code
            pass

        # Add +91 prefix if it's a 10-digit mobile
        if len(phone) == 10 and phone[0] in '6789':
            phone = f'+91-{phone}'
        elif phone.startswith('0'):
            # Keep landline as-is with proper formatting
            phone = f'+91-{phone}'

        return phone

    def scrape_college_website(self, url: str) -> tuple[Optional[str], Optional[str]]:
        """
        Scrape college website to extract official email and phone number
        Returns: Tuple of (email, phone) - both optional
        """
        if not url or url == 'N/A':
            return None, None

        logger.info(f"Scraping: {url}")

        try:
            # Extract domain for email validation
            parsed_url = urlparse(url)
            website_domain = parsed_url.netloc.lower()

            # Try home page
            response = self.fetch_with_retry(url)
            if not response:
                return None, None

            soup = BeautifulSoup(response.content, 'html.parser')

            # Collect all text from relevant sections
            text_sources = []

            # Always include the full homepage text first
            text_sources.append(soup.get_text())

            # Check common contact sections
            contact_keywords = ['contact', 'about', 'footer', 'reach-us', 'contactus']
            for keyword in contact_keywords:
                elements = soup.find_all(['div', 'section', 'footer'],
                                        class_=lambda x: x and keyword in x.lower() if x else False)
                for elem in elements:
                    text_sources.append(elem.get_text())

            # Also check common contact page URLs
            contact_urls = [
                urljoin(url, '/contact'),
                urljoin(url, '/contact-us'),
                urljoin(url, '/contactus'),
                urljoin(url, '/about'),
                urljoin(url, '/about-us'),
                urljoin(url, '/contact.html'),
                urljoin(url, '/contact.php'),
                urljoin(url, '/pages/contact'),
                urljoin(url, '/contact-details'),
            ]

            for contact_url in contact_urls:
                time.sleep(self.delay)
                contact_response = self.fetch_with_retry(contact_url)
                if contact_response:
                    contact_soup = BeautifulSoup(contact_response.content, 'html.parser')
                    text_sources.append(contact_soup.get_text())

            # Extract emails and phone numbers from all collected text
            all_text = ' '.join(text_sources)
            emails = self.extract_emails_from_text(all_text, website_domain)
            phones = self.extract_phone_numbers_from_text(all_text)

            # Select best email
            best_email = None
            if emails:
                # Return the first email (prefer domain-matched or admission/info emails)
                prioritized = sorted(emails, key=lambda e: (
                    website_domain not in e.split('@')[1],
                    'info' not in e,
                    'admission' not in e,
                    'contact' not in e
                ))
                best_email = prioritized[0]

            # Select best phone number
            best_phone = None
            if phones:
                # Normalize and select first valid phone
                for phone in phones:
                    normalized = self.normalize_phone_number(phone)
                    if normalized:
                        best_phone = normalized
                        break

            return best_email, best_phone

        except Exception as e:
            logger.error(f"Error scraping {url}: {e}")

        return None, None

    def process_state(self, state: str, colleges: List[Dict]) -> pd.DataFrame:
        """
        Process colleges for a state and extract emails and phone numbers

        Args:
            state: State name
            colleges: List of college dictionaries with keys:
                     'College_Name', 'City', 'Website'

        Returns:
            DataFrame with columns: College_Name, State, City, Email, Phone, Website_Source
        """
        logger.info(f"Processing {len(colleges)} colleges for {state}")

        results = []

        for idx, college in enumerate(colleges, 1):
            logger.info(f"[{idx}/{len(colleges)}] Processing: {college.get('College_Name', 'Unknown')}")

            website = college.get('Website', '').strip()
            if not website or website.lower() == 'n/a':
                logger.warning(f"No website for {college.get('College_Name')}, skipping")
                continue

            # Extract email and phone from website
            email, phone = self.scrape_college_website(website)

            if email:
                results.append({
                    'College_Name': college.get('College_Name', '').strip(),
                    'State': state,
                    'City': college.get('City', '').strip(),
                    'Email': email,
                    'Phone': phone if phone else '',
                    'Website_Source': website
                })
                logger.info(f"Found email: {email}" + (f", phone: {phone}" if phone else ""))
            else:
                logger.warning(f"No valid email found for {college.get('College_Name')}")

            # Rate limiting
            time.sleep(self.delay)

        return pd.DataFrame(results)

    def clean_and_deduplicate(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean and deduplicate data"""
        if df.empty:
            return df

        # Remove duplicates by email (keep first occurrence)
        df = df.drop_duplicates(subset=['Email'], keep='first')

        # Remove rows with missing critical data
        df = df.dropna(subset=['College_Name', 'Email'])

        # Normalize state names
        df['State'] = df['State'].str.strip().str.title()

        # Sort by college name
        df = df.sort_values('College_Name').reset_index(drop=True)

        return df

    def save_to_csv(self, df: pd.DataFrame, state: str, output_dir: str = '.'):
        """Save DataFrame to CSV with strict formatting"""
        if df.empty:
            logger.warning(f"No data to save for {state}")
            return

        filename = f"{output_dir}/{state}_Engineering_Colleges.csv"
        df.to_csv(filename, index=False, encoding='utf-8')
        logger.info(f"Saved {len(df)} colleges to {filename}")


def load_college_data_from_manual_source(state: str) -> List[Dict]:
    """
    Load college data from manual AICTE source

    IMPLEMENTATION INSTRUCTIONS:
    1. Visit: https://facilities.aicte-india.org/dashboard/pages/angulardashboard.php
    2. Filter:
       - State: {state}
       - Program: Engineering & Technology
       - Level: Under Graduate
    3. Export or copy the data
    4. Return as list of dictionaries

    Returns:
        List of dictionaries with keys: College_Name, City, Website
    """

    # PLACEHOLDER: Replace with actual data from AICTE
    # This would typically be loaded from a manually downloaded CSV/Excel
    # or scraped using Selenium for JS-rendered content

    logger.warning(f"Manual data collection required for {state}")
    logger.info("Please populate this function with AICTE data")

    # Example structure:
    return [
        # {
        #     'College_Name': 'Example Engineering College',
        #     'City': 'Bangalore',
        #     'Website': 'https://example.edu.in'
        # },
    ]


def main():
    """Main execution function"""

    states = ['Karnataka', 'Punjab', 'Haryana']
    scraper = AICTECollegeScraper()

    logger.info("Starting AICTE Engineering College Scraper")
    logger.info("=" * 60)

    for state in states:
        logger.info(f"\n{'=' * 60}")
        logger.info(f"Processing: {state}")
        logger.info(f"{'=' * 60}\n")

        # Step 1: Get college list from AICTE
        # NOTE: You need to implement data collection from AICTE
        colleges = load_college_data_from_manual_source(state)

        if not colleges:
            logger.error(f"No college data available for {state}")
            logger.info("Please collect data manually from AICTE and update load_college_data_from_manual_source()")
            continue

        # Step 2: Process colleges and extract emails
        df = scraper.process_state(state, colleges)

        # Step 3: Clean and deduplicate
        df = scraper.clean_and_deduplicate(df)

        # Step 4: Save to CSV
        scraper.save_to_csv(df, state)

        logger.info(f"\nCompleted {state}: {len(df)} colleges with valid emails")

    logger.info("\n" + "=" * 60)
    logger.info("Scraping completed!")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
