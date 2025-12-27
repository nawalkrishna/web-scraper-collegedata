"""
Integrated Runner for Engineering College Web Scraper
Combines AICTE data collection and email extraction
"""

import os
import sys
import argparse
import logging
from pathlib import Path

# Import scraper modules
from scraper import AICTECollegeScraper
from aicte_scraper import AICTEDashboardScraper, ManualAICTEDataCollector

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class IntegratedScraper:
    """Integrated scraper combining AICTE data collection and email extraction"""

    def __init__(self, output_dir: str = '.'):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        self.states = ['Karnataka', 'Punjab', 'Haryana']
        self.aicte_scraper = None
        self.email_scraper = AICTECollegeScraper()

    def run_automated(self, use_selenium: bool = True):
        """Run fully automated scraping pipeline"""

        logger.info("=" * 70)
        logger.info("AUTOMATED SCRAPING MODE")
        logger.info("=" * 70)

        if use_selenium:
            logger.info("Initializing Selenium WebDriver...")
            self.aicte_scraper = AICTEDashboardScraper(headless=True)

        for state in self.states:
            logger.info(f"\n{'=' * 70}")
            logger.info(f"Processing: {state}")
            logger.info(f"{'=' * 70}\n")

            # Step 1: Get AICTE college list
            colleges = []

            if use_selenium and self.aicte_scraper:
                logger.info("Step 1: Fetching AICTE college list with Selenium...")
                colleges = self.aicte_scraper.scrape_aicte_colleges(state)

                if colleges:
                    # Save raw data
                    self.aicte_scraper.save_raw_data(
                        colleges, state, str(self.output_dir)
                    )
            else:
                logger.warning("Selenium not available - checking for manual data...")
                manual_file = self.output_dir / f"{state}_AICTE_Raw_Data.csv"

                if manual_file.exists():
                    collector = ManualAICTEDataCollector()
                    colleges = collector.load_manual_data(state, str(manual_file))
                else:
                    logger.error(f"No data source available for {state}")
                    logger.info(f"Create manual data file: {manual_file}")
                    continue

            if not colleges:
                logger.error(f"No colleges found for {state}")
                continue

            # Step 2: Extract emails from college websites
            logger.info(f"\nStep 2: Extracting emails from {len(colleges)} college websites...")
            df = self.email_scraper.process_state(state, colleges)

            # Step 3: Clean and deduplicate
            logger.info("Step 3: Cleaning and deduplicating data...")
            df = self.email_scraper.clean_and_deduplicate(df)

            # Step 4: Save final output
            logger.info("Step 4: Saving final CSV...")
            self.email_scraper.save_to_csv(df, state, str(self.output_dir))

            logger.info(f"\n✓ Completed {state}: {len(df)} colleges with valid emails\n")

        if self.aicte_scraper:
            self.aicte_scraper.close_driver()

        logger.info("\n" + "=" * 70)
        logger.info("SCRAPING COMPLETED!")
        logger.info("=" * 70)

    def run_manual_mode(self):
        """Run with manual AICTE data collection"""

        logger.info("=" * 70)
        logger.info("MANUAL DATA COLLECTION MODE")
        logger.info("=" * 70)

        collector = ManualAICTEDataCollector()

        for state in self.states:
            manual_file = self.output_dir / f"{state}_AICTE_Raw_Data.csv"

            if not manual_file.exists():
                logger.warning(f"\nManual data file not found for {state}")
                print(collector.generate_instructions(state))
                logger.info(f"After collecting data, save to: {manual_file}")
                continue

            logger.info(f"\n{'=' * 70}")
            logger.info(f"Processing: {state}")
            logger.info(f"{'=' * 70}\n")

            # Load manual data
            colleges = collector.load_manual_data(state, str(manual_file))

            if not colleges:
                logger.error(f"Failed to load data for {state}")
                continue

            # Extract emails
            logger.info(f"Extracting emails from {len(colleges)} college websites...")
            df = self.email_scraper.process_state(state, colleges)

            # Clean and save
            df = self.email_scraper.clean_and_deduplicate(df)
            self.email_scraper.save_to_csv(df, state, str(self.output_dir))

            logger.info(f"\n✓ Completed {state}: {len(df)} colleges with valid emails\n")

        logger.info("\n" + "=" * 70)
        logger.info("SCRAPING COMPLETED!")
        logger.info("=" * 70)

    def generate_manual_instructions(self):
        """Generate manual data collection instructions for all states"""

        logger.info("=" * 70)
        logger.info("MANUAL DATA COLLECTION INSTRUCTIONS")
        logger.info("=" * 70)

        collector = ManualAICTEDataCollector()

        for state in self.states:
            print(collector.generate_instructions(state))
            print("\n")


def main():
    """Main entry point"""

    parser = argparse.ArgumentParser(
        description='Engineering College Web Scraper - AICTE Approved Institutions'
    )

    parser.add_argument(
        '--mode',
        choices=['auto', 'manual', 'instructions'],
        default='auto',
        help='Scraping mode: auto (Selenium), manual (pre-collected data), instructions (show collection steps)'
    )

    parser.add_argument(
        '--no-selenium',
        action='store_true',
        help='Disable Selenium automation (requires manual data files)'
    )

    parser.add_argument(
        '--output-dir',
        default='.',
        help='Output directory for CSV files (default: current directory)'
    )

    parser.add_argument(
        '--state',
        choices=['Karnataka', 'Punjab', 'Haryana', 'all'],
        default='all',
        help='Process specific state or all states (default: all)'
    )

    args = parser.parse_args()

    # Create scraper instance
    scraper = IntegratedScraper(output_dir=args.output_dir)

    # Filter states if specific state selected
    if args.state != 'all':
        scraper.states = [args.state]

    # Run based on mode
    if args.mode == 'instructions':
        scraper.generate_manual_instructions()

    elif args.mode == 'manual':
        scraper.run_manual_mode()

    elif args.mode == 'auto':
        use_selenium = not args.no_selenium
        scraper.run_automated(use_selenium=use_selenium)

    else:
        parser.print_help()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("\n\nScraping interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)
