"""
Enhanced Email and Phone Scraper with Multiple Strategies
Implements advanced techniques to extract from difficult-to-scrape websites
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
import time
from urllib.parse import urljoin, urlparse, quote
from typing import List, Dict, Optional, Set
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


class EnhancedScraper:
    """Enhanced scraper with multiple extraction strategies"""

    def __init__(self, verify_ssl: bool = True, max_workers: int = 8):
        self.verify_ssl = verify_ssl
        self.max_workers = max_workers
        self.timeout = 20  # Increased timeout
        self.retry_count = 3  # More retries

        # Multiple user agents for rotation
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        ]
        self.current_ua_index = 0

        # Email patterns - more comprehensive
        self.email_pattern = re.compile(
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            re.IGNORECASE
        )

        # Email patterns in different formats
        self.email_patterns_alt = [
            re.compile(r'mailto:([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,})', re.IGNORECASE),
            re.compile(r'email[:\s]+([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,})', re.IGNORECASE),
            re.compile(r'e-mail[:\s]+([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,})', re.IGNORECASE),
        ]

        self.invalid_domains = {
            'gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com',
            'rediffmail.com', 'ymail.com', 'live.com', 'msn.com',
            'example.com', 'test.com', 'sentry.io', 'w3.org'
        }

        # Phone patterns - enhanced
        self.phone_patterns = [
            re.compile(r'\+91[\s-]?\d{10}'),
            re.compile(r'\+91[\s-]?\d{5}[\s-]?\d{5}'),
            re.compile(r'0\d{2,4}[\s-]?\d{6,8}'),
            re.compile(r'\b[6-9]\d{9}\b'),
            re.compile(r'\d{5}[\s-]\d{5}'),
            re.compile(r'\d{3}[\s-]\d{7}'),
        ]

        # More comprehensive contact page variations
        self.contact_paths = [
            '/contact', '/contact-us', '/contactus', '/contact_us',
            '/contact.php', '/contact.html', '/contact.aspx',
            '/about', '/about-us', '/aboutus', '/about_us',
            '/about.php', '/about.html', '/about.aspx',
            '/admission', '/admissions', '/admission.php',
            '/reach-us', '/reach_us', '/reachUs',
            '/get-in-touch', '/get_in_touch',
            '/connect', '/connect-us',
            '/enquiry', '/enquire',
            '/pages/contact', '/pages/about',
        ]

        # Thread-safe counter
        self.lock = Lock()
        self.processed_count = 0

    def get_session(self) -> requests.Session:
        """Create session with rotating user agent"""
        session = requests.Session()
        ua = self.user_agents[self.current_ua_index % len(self.user_agents)]
        self.current_ua_index += 1

        session.headers.update({
            'User-Agent': ua,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
        return session

    def fetch_url(self, session: requests.Session, url: str, allow_redirects: bool = True) -> Optional[requests.Response]:
        """Fetch URL with enhanced retry logic"""
        for attempt in range(self.retry_count):
            try:
                response = session.get(
                    url,
                    timeout=self.timeout,
                    verify=self.verify_ssl,
                    allow_redirects=allow_redirects
                )

                if response.status_code == 200:
                    return response
                elif response.status_code in [301, 302, 303, 307, 308]:
                    # Handle redirects manually
                    redirect_url = response.headers.get('Location')
                    if redirect_url:
                        return self.fetch_url(session, redirect_url, allow_redirects)

            except requests.exceptions.SSLError:
                if self.verify_ssl and attempt == 0:
                    try:
                        response = session.get(url, timeout=self.timeout, verify=False, allow_redirects=allow_redirects)
                        if response.status_code == 200:
                            return response
                    except:
                        pass
            except requests.exceptions.Timeout:
                if attempt < self.retry_count - 1:
                    time.sleep(1)
                    continue
            except:
                pass

        return None

    def extract_emails_comprehensive(self, text: str, html: str, website_domain: str = "") -> Set[str]:
        """Extract emails using multiple strategies"""
        emails = set()

        # Strategy 1: Plain text extraction
        emails.update(self.email_pattern.findall(text.lower()))

        # Strategy 2: HTML source extraction
        emails.update(self.email_pattern.findall(html.lower()))

        # Strategy 3: Alternative patterns (mailto, etc.)
        for pattern in self.email_patterns_alt:
            emails.update(pattern.findall(text.lower()))
            emails.update(pattern.findall(html.lower()))

        # Strategy 4: Look for obfuscated emails (@ replaced with [at], etc.)
        obfuscated_pattern = re.compile(
            r'\b[A-Za-z0-9._%+-]+\s*(?:\[at\]|at|AT|\(at\))\s*[A-Za-z0-9.-]+\s*(?:\[dot\]|dot|DOT|\(dot\)|\.)\s*[A-Z|a-z]{2,}\b',
            re.IGNORECASE
        )
        obfuscated = obfuscated_pattern.findall(text)
        for email in obfuscated:
            # Convert to proper email format
            email = re.sub(r'\s*(?:\[at\]|at|AT|\(at\))\s*', '@', email, flags=re.IGNORECASE)
            email = re.sub(r'\s*(?:\[dot\]|dot|DOT|\(dot\))\s*', '.', email, flags=re.IGNORECASE)
            email = email.replace(' ', '').lower()
            if '@' in email and '.' in email.split('@')[1]:
                emails.add(email)

        # Filter out invalid emails
        valid_emails = set()
        for email in emails:
            email = email.strip().lower()
            if '@' not in email:
                continue
            domain = email.split('@')[1]

            # Skip invalid domains
            if domain in self.invalid_domains:
                continue

            # Skip image/asset references
            if any(ext in email for ext in ['.png', '.jpg', '.jpeg', '.gif', '.svg', '.css', '.js']):
                continue

            # Prioritize emails matching website domain
            if website_domain and domain in website_domain:
                valid_emails.add(email)
            elif domain not in self.invalid_domains:
                valid_emails.add(email)

        return valid_emails

    def extract_phone_numbers_comprehensive(self, text: str) -> Set[str]:
        """Extract phone numbers using multiple patterns"""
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

    def find_contact_pages(self, session: requests.Session, base_url: str, soup: BeautifulSoup) -> List[str]:
        """Find contact page URLs from homepage"""
        contact_urls = []

        # Strategy 1: Try predefined paths
        for path in self.contact_paths:
            contact_urls.append(urljoin(base_url, path))

        # Strategy 2: Find links with contact-related text or href
        for link in soup.find_all('a', href=True):
            href = link.get('href', '').lower()
            text = link.get_text().lower().strip()

            contact_keywords = ['contact', 'about', 'admission', 'reach', 'connect', 'enquiry', 'enquire']

            if any(keyword in href for keyword in contact_keywords) or \
               any(keyword in text for keyword in contact_keywords):
                full_url = urljoin(base_url, link['href'])
                if full_url not in contact_urls:
                    contact_urls.append(full_url)

        return contact_urls[:15]  # Limit to 15 URLs

    def scrape_single_college(self, college: Dict) -> Optional[Dict]:
        """Scrape a single college with enhanced strategies"""
        website = college.get('Website', '').strip()
        college_name = college.get('College_Name', 'Unknown')

        if not website or website.lower() == 'n/a':
            return None

        try:
            session = self.get_session()
            parsed_url = urlparse(website)
            website_domain = parsed_url.netloc.lower().replace('www.', '')

            all_text = []
            all_html = []

            # Fetch homepage
            response = self.fetch_url(session, website)
            if response:
                soup = BeautifulSoup(response.content, 'html.parser')
                all_text.append(soup.get_text())
                all_html.append(response.text)

                # Find and fetch contact pages
                contact_urls = self.find_contact_pages(session, website, soup)

                for contact_url in contact_urls:
                    time.sleep(0.1)  # Small delay
                    response = self.fetch_url(session, contact_url)
                    if response:
                        soup = BeautifulSoup(response.content, 'html.parser')
                        all_text.append(soup.get_text())
                        all_html.append(response.text)

            # Extract contact info
            combined_text = ' '.join(all_text)
            combined_html = ' '.join(all_html)

            emails = self.extract_emails_comprehensive(combined_text, combined_html, website_domain)
            phones = self.extract_phone_numbers_comprehensive(combined_text)

            # Select best email
            best_email = None
            if emails:
                # Prioritize by domain match and common prefixes
                prioritized = sorted(emails, key=lambda e: (
                    website_domain not in e.split('@')[1],
                    'info' not in e,
                    'admission' not in e,
                    'contact' not in e,
                    'admin' not in e,
                    'principal' not in e,
                    'office' not in e
                ))
                best_email = prioritized[0]

            # Select best phone
            best_phone = None
            if phones:
                for phone in phones:
                    normalized = self.normalize_phone_number(phone)
                    if normalized and len(normalized) >= 10:
                        best_phone = normalized
                        break

            # Update counter
            with self.lock:
                self.processed_count += 1
                status = "✓" if best_email else "✗"
                logger.info(f"[{self.processed_count}] {status} {college_name}: Email={best_email}, Phone={best_phone}")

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

    def process_colleges(self, colleges: List[Dict], state: str = "Karnataka") -> pd.DataFrame:
        """Process colleges using multithreading"""
        logger.info(f"\n{'='*70}")
        logger.info(f"ENHANCED SCRAPING: {len(colleges)} colleges for {state}")
        logger.info(f"Workers: {self.max_workers}, Timeout: {self.timeout}s")
        logger.info(f"{'='*70}\n")

        self.processed_count = 0
        results = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_college = {
                executor.submit(self.scrape_single_college, college): college
                for college in colleges
            }

            for future in as_completed(future_to_college):
                try:
                    result = future.result()
                    if result:
                        results.append(result)
                except Exception as e:
                    logger.error(f"Thread error: {e}")

        logger.info(f"\n{'='*70}")
        logger.info(f"✓ Completed: {len(results)}/{len(colleges)} colleges with valid contact data")
        logger.info(f"{'='*70}\n")

        return pd.DataFrame(results)


def main():
    """Extract remaining Karnataka colleges"""
    logger.info("="*70)
    logger.info("ENHANCED SCRAPER - REMAINING COLLEGES")
    logger.info("="*70)

    # Load data
    extracted = pd.read_csv('Karnataka_Engineering_Colleges.csv')
    all_data = pd.read_csv('Karnataka_AICTE_Raw_Data.csv')

    # Find remaining colleges
    remaining = all_data[~all_data['College_Name'].isin(extracted['College_Name'])]
    remaining_list = remaining.to_dict('records')

    logger.info(f"Previously extracted: {len(extracted)} colleges")
    logger.info(f"Remaining to process: {len(remaining_list)} colleges\n")

    # Process with enhanced scraper
    scraper = EnhancedScraper(verify_ssl=True, max_workers=8)
    new_results = scraper.process_colleges(remaining_list, state="Karnataka")

    if not new_results.empty:
        # Add state column
        new_results['State'] = 'Karnataka'

        # Clean and deduplicate
        new_results = new_results.drop_duplicates(subset=['Email'], keep='first')
        new_results = new_results.dropna(subset=['College_Name', 'Email'])
        new_results = new_results.sort_values('College_Name').reset_index(drop=True)

        # Reorder columns
        new_results = new_results[['College_Name', 'State', 'City', 'Email', 'Phone', 'Website_Source']]

        # Save new results
        new_results.to_csv('Karnataka_Engineering_Colleges_Enhanced.csv', index=False, encoding='utf-8')
        logger.info(f"✓ Saved {len(new_results)} newly extracted colleges to Karnataka_Engineering_Colleges_Enhanced.csv")

        # Merge with existing
        combined = pd.concat([extracted, new_results], ignore_index=True)
        combined = combined.drop_duplicates(subset=['Email'], keep='first')
        combined = combined.sort_values('College_Name').reset_index(drop=True)
        combined.to_csv('Karnataka_Engineering_Colleges_Combined.csv', index=False, encoding='utf-8')

        logger.info(f"✓ Combined total: {len(combined)} colleges saved to Karnataka_Engineering_Colleges_Combined.csv")
        logger.info(f"\nFinal Statistics:")
        logger.info(f"  Total unique colleges: {len(combined)}")
        logger.info(f"  Colleges with email: {combined['Email'].notna().sum()}")
        logger.info(f"  Colleges with phone: {combined['Phone'].notna().sum()}")
    else:
        logger.warning("No new colleges extracted")


if __name__ == "__main__":
    main()
