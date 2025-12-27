"""
Multithreaded Email and Phone Scraper
Significantly faster processing using concurrent requests
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
import time
from urllib.parse import urljoin, urlparse
from typing import List, Dict, Optional, Set, Tuple
import logging
import urllib3
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MultithreadedScraper:
    """Multithreaded scraper for fast email and phone extraction"""

    def __init__(self, verify_ssl: bool = True, max_workers: int = 10):
        self.verify_ssl = verify_ssl
        self.max_workers = max_workers
        self.timeout = 15
        self.retry_count = 2  # Reduced for speed

        # Shared session per thread
        self.user_agent = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'

        # Email validation
        self.email_pattern = re.compile(
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        )
        self.invalid_domains = {
            'gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com',
            'rediffmail.com', 'ymail.com', 'live.com', 'msn.com'
        }

        # Phone patterns
        self.phone_patterns = [
            re.compile(r'\+91[\s-]?\d{10}'),
            re.compile(r'\+91[\s-]?\d{5}[\s-]?\d{5}'),
            re.compile(r'0\d{2,4}[\s-]?\d{6,8}'),
            re.compile(r'\b[6-9]\d{9}\b'),
        ]

        # Thread-safe counter
        self.lock = Lock()
        self.processed_count = 0

    def get_session(self) -> requests.Session:
        """Create a new session for thread"""
        session = requests.Session()
        session.headers.update({'User-Agent': self.user_agent})
        return session

    def fetch_url(self, session: requests.Session, url: str) -> Optional[requests.Response]:
        """Fetch URL with retry"""
        for attempt in range(self.retry_count):
            try:
                response = session.get(url, timeout=self.timeout, verify=self.verify_ssl)
                response.raise_for_status()
                return response
            except requests.exceptions.SSLError:
                if self.verify_ssl and attempt == 0:
                    try:
                        response = session.get(url, timeout=self.timeout, verify=False)
                        response.raise_for_status()
                        return response
                    except:
                        pass
            except:
                pass
        return None

    def extract_emails_from_text(self, text: str, website_domain: str = "") -> Set[str]:
        """Extract valid official emails"""
        if not text:
            return set()

        emails = set(self.email_pattern.findall(text.lower()))
        valid_emails = set()

        for email in emails:
            domain = email.split('@')[1]
            if domain in self.invalid_domains:
                continue
            if website_domain and domain in website_domain:
                valid_emails.add(email)
            elif domain not in self.invalid_domains:
                valid_emails.add(email)

        if not valid_emails:
            for email in emails:
                domain = email.split('@')[1]
                if domain not in self.invalid_domains:
                    local_part = email.split('@')[0]
                    if any(kw in local_part for kw in ['info', 'admission', 'contact', 'admin']):
                        valid_emails.add(email)
                        break

        return valid_emails

    def extract_phone_numbers_from_text(self, text: str) -> Set[str]:
        """Extract phone numbers"""
        if not text:
            return set()

        phones = set()
        for pattern in self.phone_patterns:
            phones.update(pattern.findall(text))
        return phones

    def normalize_phone_number(self, phone: str) -> str:
        """Normalize phone to +91 format"""
        phone = re.sub(r'[\s\-\(\)]', '', phone)

        if phone.startswith('+91'):
            phone = phone[3:]
        elif phone.startswith('91') and len(phone) == 12:
            phone = phone[2:]

        if len(phone) == 10 and phone[0] in '6789':
            phone = f'+91-{phone}'
        elif phone.startswith('0'):
            phone = f'+91-{phone}'

        return phone

    def scrape_single_college(self, college: Dict) -> Optional[Dict]:
        """Scrape a single college website (thread worker)"""
        website = college.get('Website', '').strip()
        college_name = college.get('College_Name', 'Unknown')

        if not website or website.lower() == 'n/a':
            return None

        try:
            session = self.get_session()
            parsed_url = urlparse(website)
            website_domain = parsed_url.netloc.lower()

            text_sources = []

            # Fetch homepage
            response = self.fetch_url(session, website)
            if response:
                soup = BeautifulSoup(response.content, 'html.parser')
                text_sources.append(soup.get_text())

            # Fetch contact pages (only first 3 to save time)
            contact_urls = [
                urljoin(website, '/contact'),
                urljoin(website, '/contact-us'),
                urljoin(website, '/about'),
            ]

            for contact_url in contact_urls:
                response = self.fetch_url(session, contact_url)
                if response:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    text_sources.append(soup.get_text())

            # Extract contact info
            all_text = ' '.join(text_sources)
            emails = self.extract_emails_from_text(all_text, website_domain)
            phones = self.extract_phone_numbers_from_text(all_text)

            # Select best contact info
            best_email = None
            if emails:
                prioritized = sorted(emails, key=lambda e: (
                    website_domain not in e.split('@')[1],
                    'info' not in e,
                    'admission' not in e,
                    'contact' not in e
                ))
                best_email = prioritized[0]

            best_phone = None
            if phones:
                for phone in phones:
                    normalized = self.normalize_phone_number(phone)
                    if normalized:
                        best_phone = normalized
                        break

            # Update counter
            with self.lock:
                self.processed_count += 1
                logger.info(f"[{self.processed_count}] {college_name}: Email={best_email}, Phone={best_phone}")

            if best_email:
                return {
                    'College_Name': college_name,
                    'City': college.get('City', '').strip(),
                    'Email': best_email,
                    'Phone': best_phone if best_phone else '',
                    'Website_Source': website
                }

        except Exception as e:
            logger.debug(f"Error scraping {college_name}: {e}")

        return None

    def process_state(self, state: str, colleges: List[Dict]) -> pd.DataFrame:
        """Process colleges using multithreading"""
        logger.info(f"\nProcessing {len(colleges)} colleges for {state} with {self.max_workers} threads...")

        self.processed_count = 0
        results = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all jobs
            future_to_college = {
                executor.submit(self.scrape_single_college, college): college
                for college in colleges
            }

            # Collect results as they complete
            for future in as_completed(future_to_college):
                try:
                    result = future.result()
                    if result:
                        results.append(result)
                except Exception as e:
                    logger.error(f"Thread error: {e}")

        logger.info(f"\n✓ Completed {state}: {len(results)}/{len(colleges)} colleges with valid contact data")

        return pd.DataFrame(results)

    def clean_and_deduplicate(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean and deduplicate data"""
        if df.empty:
            return df

        df = df.drop_duplicates(subset=['Email'], keep='first')
        df = df.dropna(subset=['College_Name', 'Email'])
        df['State'] = df.get('State', '').str.strip().str.title() if 'State' in df.columns else ''
        df = df.sort_values('College_Name').reset_index(drop=True)

        return df

    def save_to_csv(self, df: pd.DataFrame, state: str, output_dir: str = '.'):
        """Save to CSV"""
        if df.empty:
            logger.warning(f"No data to save for {state}")
            return

        filename = f"{output_dir}/{state}_Engineering_Colleges.csv"
        df.to_csv(filename, index=False, encoding='utf-8')
        logger.info(f"Saved {len(df)} colleges to {filename}")


def main():
    """Test multithreaded scraper"""
    from aicte_scraper import ManualAICTEDataCollector

    scraper = MultithreadedScraper(verify_ssl=True, max_workers=10)
    states = ['Karnataka', 'Punjab', 'Haryana']
    collector = ManualAICTEDataCollector()

    for state in states:
        logger.info(f"\n{'='*70}")
        logger.info(f"Processing: {state}")
        logger.info(f"{'='*70}")

        # Load data
        raw_file = f"{state}_AICTE_Raw_Data.csv"
        colleges = collector.load_manual_data(state, raw_file)

        if not colleges:
            logger.error(f"No data for {state}")
            continue

        # Process with multithreading
        df = scraper.process_state(state, colleges)

        # Add state column
        df['State'] = state

        # Clean and save
        df = scraper.clean_and_deduplicate(df)

        # Reorder columns
        df = df[['College_Name', 'State', 'City', 'Email', 'Phone', 'Website_Source']]

        scraper.save_to_csv(df, state)

    logger.info("\n" + "="*70)
    logger.info("MULTITHREADED EXTRACTION COMPLETED!")
    logger.info("="*70)


if __name__ == "__main__":
    main()
