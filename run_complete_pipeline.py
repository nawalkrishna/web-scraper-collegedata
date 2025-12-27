"""
Complete Automated Pipeline for Engineering College Data Collection
1. Automatically collects AICTE-approved UG Engineering colleges (Karnataka, Punjab, Haryana)
2. Extracts official emails and phone numbers from college websites
3. Generates clean, deduplicated CSV outputs

NO SELENIUM - Uses HTTP requests and web scraping only
"""

import os
import sys
import argparse
import logging
from pathlib import Path

# Import modules
from aicte_data_collector import AICTEDataCollector
from scraper import AICTECollegeScraper

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CompletePipeline:
    """Complete automated pipeline for college data collection"""

    def __init__(self, output_dir: str = '.', states: list = None):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        self.states = states or ['Karnataka', 'Punjab', 'Haryana']
        self.aicte_collector = AICTEDataCollector()
        self.email_scraper = AICTECollegeScraper(verify_ssl=True)

    def run_full_pipeline(self):
        """Run complete end-to-end pipeline"""

        logger.info("=" * 70)
        logger.info("COMPLETE AUTOMATED PIPELINE - ENGINEERING COLLEGE DATA")
        logger.info("=" * 70)
        logger.info(f"States: {', '.join(self.states)}")
        logger.info(f"Output directory: {self.output_dir}")
        logger.info("=" * 70 + "\n")

        for state in self.states:
            logger.info(f"\n{'='*70}")
            logger.info(f"Processing: {state}")
            logger.info(f"{'='*70}\n")

            # STEP 1: Collect AICTE college list
            logger.info("STEP 1: Collecting AICTE-approved engineering colleges...")
            try:
                colleges = self.aicte_collector.get_colleges_for_state(state)

                if not colleges:
                    logger.error(f"No colleges found for {state} - skipping")
                    continue

                # Save raw AICTE data
                self.aicte_collector.save_raw_data(colleges, state, str(self.output_dir))

                logger.info(f"✓ Collected {len(colleges)} colleges from AICTE sources\n")

            except Exception as e:
                logger.error(f"AICTE data collection failed for {state}: {e}")
                continue

            # STEP 2: Extract emails and phone numbers
            logger.info("STEP 2: Extracting emails and phone numbers from college websites...")
            try:
                df = self.email_scraper.process_state(state, colleges)

                if df.empty:
                    logger.warning(f"No contact data extracted for {state}")
                    continue

                # STEP 3: Clean and deduplicate
                logger.info("\nSTEP 3: Cleaning and deduplicating data...")
                df = self.email_scraper.clean_and_deduplicate(df)

                # STEP 4: Save final output
                logger.info("STEP 4: Saving final CSV...")
                self.email_scraper.save_to_csv(df, state, str(self.output_dir))

                logger.info(f"\n✓ Completed {state}: {len(df)} colleges with valid contact data\n")

            except Exception as e:
                logger.error(f"Email/phone extraction failed for {state}: {e}")
                continue

        logger.info("\n" + "=" * 70)
        logger.info("PIPELINE COMPLETED!")
        logger.info("=" * 70)

        # Summary
        self.print_summary()

    def run_email_extraction_only(self):
        """Run email/phone extraction only (assumes AICTE data already collected)"""

        logger.info("=" * 70)
        logger.info("EMAIL & PHONE EXTRACTION MODE")
        logger.info("Using existing AICTE raw data files")
        logger.info("=" * 70 + "\n")

        from aicte_scraper import ManualAICTEDataCollector
        collector = ManualAICTEDataCollector()

        for state in self.states:
            logger.info(f"\n{'='*70}")
            logger.info(f"Processing: {state}")
            logger.info(f"{'='*70}\n")

            # Load existing AICTE data
            raw_file = self.output_dir / f"{state}_AICTE_Raw_Data.csv"

            if not raw_file.exists():
                logger.error(f"Raw data file not found: {raw_file}")
                logger.info("Run with --mode full to collect AICTE data first")
                continue

            colleges = collector.load_manual_data(state, str(raw_file))

            if not colleges:
                logger.error(f"Failed to load data for {state}")
                continue

            # Extract emails and phones
            logger.info(f"Extracting contact data from {len(colleges)} college websites...")
            df = self.email_scraper.process_state(state, colleges)

            # Clean and save
            df = self.email_scraper.clean_and_deduplicate(df)
            self.email_scraper.save_to_csv(df, state, str(self.output_dir))

            logger.info(f"\n✓ Completed {state}: {len(df)} colleges with valid contact data\n")

        logger.info("\n" + "=" * 70)
        logger.info("EXTRACTION COMPLETED!")
        logger.info("=" * 70)

        self.print_summary()

    def print_summary(self):
        """Print final summary of results"""
        logger.info("\nFINAL SUMMARY")
        logger.info("=" * 70)

        for state in self.states:
            output_file = self.output_dir / f"{state}_Engineering_Colleges.csv"

            if output_file.exists():
                import pandas as pd
                df = pd.read_csv(output_file)
                logger.info(f"✓ {state}: {len(df)} colleges")
                logger.info(f"  File: {output_file}")
                logger.info(f"  Emails: {df['Email'].notna().sum()}")
                if 'Phone' in df.columns:
                    phones_found = (df['Phone'].notna() & (df['Phone'] != '')).sum()
                    logger.info(f"  Phones: {phones_found}")
            else:
                logger.info(f"✗ {state}: No output file generated")

            logger.info("")


def main():
    """Main entry point"""

    parser = argparse.ArgumentParser(
        description='Complete Automated Pipeline for Engineering College Data Collection',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  # Run complete pipeline (AICTE data + email/phone extraction)
  python run_complete_pipeline.py --mode full

  # Run email/phone extraction only (requires existing AICTE data)
  python run_complete_pipeline.py --mode extract

  # Process specific state only
  python run_complete_pipeline.py --mode full --state Karnataka

  # Custom output directory
  python run_complete_pipeline.py --mode full --output-dir ./output
        '''
    )

    parser.add_argument(
        '--mode',
        choices=['full', 'extract'],
        default='full',
        help='Pipeline mode: full (AICTE + extraction) or extract (email/phone only)'
    )

    parser.add_argument(
        '--state',
        choices=['Karnataka', 'Punjab', 'Haryana', 'all'],
        default='all',
        help='Process specific state or all states (default: all)'
    )

    parser.add_argument(
        '--output-dir',
        default='.',
        help='Output directory for CSV files (default: current directory)'
    )

    args = parser.parse_args()

    # Determine states to process
    states = ['Karnataka', 'Punjab', 'Haryana'] if args.state == 'all' else [args.state]

    # Create pipeline
    pipeline = CompletePipeline(output_dir=args.output_dir, states=states)

    # Run pipeline based on mode
    try:
        if args.mode == 'full':
            pipeline.run_full_pipeline()
        elif args.mode == 'extract':
            pipeline.run_email_extraction_only()

    except KeyboardInterrupt:
        logger.info("\n\nPipeline interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Pipeline failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
