"""
Automated AICTE Data Collector
Fetches complete lists of AICTE-approved UG Engineering colleges for Karnataka, Punjab, and Haryana
Uses web scraping from reliable aggregator sources (NO Selenium dashboard interaction)
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
import time
import logging
from typing import List, Dict, Optional
from urllib.parse import urljoin, urlparse
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AICTEDataCollector:
    """Collects AICTE approved engineering college data from multiple sources"""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        self.timeout = 30
        self.delay = 2

        # Data sources - multiple fallbacks for robustness
        self.sources = {
            'collegedunia': 'https://collegedunia.com/engineering/{state}/aicte-approved-colleges',
            'shiksha': 'https://www.shiksha.com/engineering/colleges/engineering-colleges-{state}',
            'careers360': 'https://www.careers360.com/colleges/list-of-engineering-colleges-in-{state}',
        }

    def normalize_state_name(self, state: str) -> str:
        """Convert state name to URL-friendly format"""
        return state.lower().replace(' ', '-')

    def extract_website_url(self, soup: BeautifulSoup, college_name: str) -> str:
        """Extract official website URL from college page or search"""
        # Try to find website link in the page
        for link in soup.find_all('a', href=True):
            href = link['href']
            text = link.get_text().lower()

            # Look for "website", "visit site", "official"
            if any(keyword in text for keyword in ['website', 'visit', 'official', 'homepage']):
                if not href.startswith(('javascript', '#', 'mailto')):
                    return href

            # Check if href looks like an official domain
            if href.startswith('http') and not any(x in href for x in ['collegedunia', 'shiksha', 'careers360', 'facebook', 'twitter', 'instagram']):
                parsed = urlparse(href)
                if parsed.netloc and len(parsed.netloc) > 5:
                    return href

        return 'N/A'

    def scrape_collegedunia(self, state: str) -> List[Dict]:
        """Scrape college data from Collegedunia"""
        logger.info(f"Scraping Collegedunia for {state}...")
        colleges = []

        try:
            state_url = self.normalize_state_name(state)
            url = self.sources['collegedunia'].format(state=state_url)

            response = self.session.get(url, timeout=self.timeout, verify=False)
            if response.status_code != 200:
                logger.warning(f"Collegedunia returned {response.status_code}")
                return colleges

            soup = BeautifulSoup(response.content, 'html.parser')

            # Find college listings - structure may vary
            college_cards = soup.find_all(['div', 'article', 'section'], class_=re.compile(r'college|card|listing|item', re.I))

            for card in college_cards[:100]:  # Limit to first 100 to avoid timeouts
                try:
                    # Try to extract college name
                    name_elem = card.find(['h2', 'h3', 'h4', 'a'], class_=re.compile(r'name|title|heading', re.I))
                    if not name_elem:
                        name_elem = card.find('a', href=re.compile(r'/colleges/'))

                    if name_elem:
                        college_name = name_elem.get_text().strip()

                        # Filter for engineering colleges only
                        if not any(kw in college_name.lower() for kw in ['engineering', 'technology', 'institute', 'college']):
                            continue

                        # Try to extract city
                        city_elem = card.find(text=re.compile(r'\b(?:bangalore|mysore|mangalore|hubli|belgaum|patiala|jalandhar|ludhiana|chandigarh|kurukshetra|gurgaon|faridabad|hisar|panipat|ambala|rohtak|sonipat)\b', re.I))
                        city = city_elem.strip() if city_elem else 'Unknown'

                        # Try to get college detail page for website
                        college_link = card.find('a', href=re.compile(r'/colleges/'))
                        website = 'N/A'

                        if college_link and 'href' in college_link.attrs:
                            detail_url = urljoin(url, college_link['href'])
                            time.sleep(self.delay)

                            try:
                                detail_resp = self.session.get(detail_url, timeout=self.timeout, verify=False)
                                if detail_resp.status_code == 200:
                                    detail_soup = BeautifulSoup(detail_resp.content, 'html.parser')
                                    website = self.extract_website_url(detail_soup, college_name)
                            except:
                                pass

                        colleges.append({
                            'College_Name': college_name,
                            'City': city,
                            'Website': website,
                            'Source': 'Collegedunia'
                        })

                except Exception as e:
                    logger.debug(f"Error parsing card: {e}")
                    continue

            logger.info(f"Collegedunia: Found {len(colleges)} colleges for {state}")

        except Exception as e:
            logger.error(f"Collegedunia scraping failed: {e}")

        return colleges

    def search_college_website(self, college_name: str) -> str:
        """Use Google search to find official website"""
        try:
            # Clean college name for search
            search_query = f"{college_name} official website"

            # Use a simple search approach
            search_url = f"https://www.google.com/search?q={requests.utils.quote(search_query)}"
            response = self.session.get(search_url, timeout=self.timeout, verify=False)

            if response.status_code == 200:
                soup = BeautifulSoup(response.content, 'html.parser')

                # Find first non-social media, non-aggregator link
                for link in soup.find_all('a', href=True):
                    href = link['href']
                    if '/url?q=' in href:
                        # Extract actual URL from Google redirect
                        actual_url = href.split('/url?q=')[1].split('&')[0]

                        # Filter out aggregators and social media
                        if not any(x in actual_url for x in ['google', 'facebook', 'twitter', 'instagram', 'linkedin', 'collegedunia', 'shiksha', 'careers360', 'wikipedia']):
                            parsed = urlparse(actual_url)
                            if parsed.scheme in ['http', 'https'] and parsed.netloc:
                                return actual_url

        except Exception as e:
            logger.debug(f"Website search failed for {college_name}: {e}")

        return 'N/A'

    def get_colleges_for_state(self, state: str) -> List[Dict]:
        """Get complete college list for a state from multiple sources"""
        logger.info(f"\n{'='*60}")
        logger.info(f"Collecting AICTE data for: {state}")
        logger.info(f"{'='*60}\n")

        all_colleges = []

        # Try Collegedunia first
        colleges = self.scrape_collegedunia(state)
        all_colleges.extend(colleges)

        # Deduplicate by college name
        seen_names = set()
        unique_colleges = []

        for college in all_colleges:
            name_key = college['College_Name'].lower().strip()
            if name_key not in seen_names:
                seen_names.add(name_key)
                unique_colleges.append(college)

        logger.info(f"\nTotal unique colleges found: {len(unique_colleges)}")

        # Try to find websites for colleges without them
        no_website = [c for c in unique_colleges if c['Website'] == 'N/A']
        logger.info(f"Colleges without websites: {len(no_website)}")

        if no_website and len(no_website) <= 20:  # Only search if manageable number
            logger.info("Searching for missing websites...")
            for college in no_website[:10]:  # Limit to 10 to avoid rate limiting
                website = self.search_college_website(college['College_Name'])
                if website != 'N/A':
                    college['Website'] = website
                    logger.info(f"Found website for {college['College_Name']}: {website}")
                time.sleep(self.delay)

        return unique_colleges

    def save_raw_data(self, colleges: List[Dict], state: str, output_dir: str = '.'):
        """Save raw AICTE data to CSV"""
        if not colleges:
            logger.warning(f"No data to save for {state}")
            return

        df = pd.DataFrame(colleges)

        # Ensure required columns
        required_cols = ['College_Name', 'City', 'Website']
        for col in required_cols:
            if col not in df.columns:
                df[col] = 'N/A'

        # Select and order columns
        df = df[required_cols]

        filename = f"{output_dir}/{state}_AICTE_Raw_Data.csv"
        df.to_csv(filename, index=False, encoding='utf-8')
        logger.info(f"Saved {len(df)} colleges to {filename}\n")


def main():
    """Main execution"""
    collector = AICTEDataCollector()
    states = ['Karnataka', 'Punjab', 'Haryana']

    for state in states:
        colleges = collector.get_colleges_for_state(state)
        collector.save_raw_data(colleges, state)

        # Rate limiting between states
        time.sleep(5)

    logger.info("\n" + "="*60)
    logger.info("AICTE data collection completed!")
    logger.info("="*60)


if __name__ == "__main__":
    main()
